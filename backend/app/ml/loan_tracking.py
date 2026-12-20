"""Fixed-EMI schedules and repayment projections. Amounts are settled in paise."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from dateutil.relativedelta import relativedelta

from app.agents.loan_based_recommendation_agent.loan_affordability import unrounded_emi
from app.services.dashboard_service import to_decimal

IST = timezone(timedelta(hours=5, minutes=30))


def day(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(value[:10])


def paise(value) -> int:
    return int(to_decimal(value) * 100)


def generate_amortization_schedule(
    principal, annual_rate, tenure_months: int, start_date: datetime, emi_amount=None,
) -> list[dict]:
    """Amortise from the original calendar anchor and settle rounding in the last EMI."""
    principal = to_decimal(principal)
    rate = Decimal(str(annual_rate))
    regular = paise(emi_amount if emi_amount is not None else
                    unrounded_emi(principal, rate, tenure_months))
    balance = paise(principal)
    schedule = []
    for month in range(1, tenure_months + 1):
        # Balance is already in paise. Round monthly interest once, half up.
        interest = paise(Decimal(balance).scaleb(-2) * rate / 1200)
        principal_due = balance if month == tenure_months else regular - interest
        if principal_due <= 0 or (month < tenure_months and principal_due >= balance):
            raise ValueError("The EMI must reduce principal and leave a positive final instalment.")
        balance -= principal_due
        schedule.append({
            "payment_id": str(uuid4()),
            "month_number": month,
            "due_date": start_date + relativedelta(months=month),
            "emi_amount": (principal_due + interest) / 100,
            "principal_component": principal_due / 100,
            "interest_component": interest / 100,
            "remaining_balance_after": balance / 100,
            "allocations": [],
            "paid": False,
            "paid_date": None,
            "matched_transaction_id": None,
            "payment_source": None,
        })
    return schedule


def allocations(payment: dict) -> list[dict]:
    """Project old paid flags as a stable, reversible entry until the first write."""
    if "allocations" in payment:
        return payment["allocations"]
    if not payment.get("paid"):
        return []
    txn = payment.get("matched_transaction_id")
    return [{
        "allocation_id": "legacy-" + str(payment["payment_id"]),
        "kind": "payment", "amount_paise": paise(payment["emi_amount"]),
        "source": payment.get("payment_source") or "manual",
        "transaction_id": str(txn) if txn is not None else None,
        "paid_date": payment.get("paid_date"), "recorded_at": None,
    }]


def active_amounts(entries: list[dict]) -> dict[str, int]:
    amounts = {}
    for entry in entries:
        if entry["kind"] == "reversal":
            amounts[entry["reverses"]] -= entry["amount_paise"]
        elif entry["kind"] == "restore":
            amounts[entry["restores"]] += entry["amount_paise"]
        else:
            amounts[entry["allocation_id"]] = entry["amount_paise"]
    return {key: value for key, value in amounts.items() if value > 0}


def settlement(payment: dict) -> dict:
    entries = allocations(payment)
    amounts = active_amounts(entries)
    paid = sum(amounts.values())
    remaining = paise(payment["emi_amount"]) - paid
    active = [e for e in entries if e["allocation_id"] in amounts]
    dates = [day(e["paid_date"]) for e in active if e.get("paid_date")]
    return {
        "paid": remaining == 0,
        "paid_date": max(dates).isoformat() if remaining == 0 and dates else None,
        "last_payment_date": max(dates).isoformat() if dates else None,
        "payment_source": active[-1]["source"] if active else None,
        "matched_transaction_id": next((e["transaction_id"] for e in reversed(active)
                                        if e.get("transaction_id")), None),
        "payment_status": "paid" if remaining == 0 else "partially_paid" if paid else "unpaid",
        "paid_amount": paid / 100, "remaining_amount": remaining / 100,
    }


def payment_view(payment: dict, periods: list[tuple[date | None, date]], today: date) -> dict:
    due = day(payment["due_date"])
    view = {k: v for k, v in payment.items() if k not in
            ("_id", "active_transaction_ids", "revision", "allocations")}
    view.update(settlement(payment))
    view["allocations"] = [
        {**e, "amount": e["amount_paise"] / 100} for e in allocations(payment)
    ]
    view["is_overdue"] = not view["paid"] and due < today
    view["paid_late"] = day(view["paid_date"]) > due if view["paid_date"] else None
    view["statement_coverage_end"] = max((end.isoformat() for _, end in periods), default=None)
    covered = max((end for start, end in periods if (not start or start <= due) and due <= end),
                  default=None)
    message = None
    if not view["paid"]:
        if not covered:
            message = "Awaiting statement update"
        elif view["payment_status"] == "unpaid":
            message = f"No payment found through {covered.isoformat()}"
        else:
            message = f"Partial payment recorded through {covered.isoformat()}"
    view["statement_message"] = message
    return view


def progress_summary(schedule: list[dict], loan: dict | None = None) -> dict:
    # Apply confirmed money interest-first within its own instalment. A later
    # payment never implies that earlier principal has been repaid.
    principal_paid = interest_paid = principal_left = total_left = 0
    reliable = bool(schedule) and (not loan or len(schedule) == loan.get("tenure_months"))
    for row in schedule:
        paid = paise(row["paid_amount"])
        scheduled_interest = paise(row.get("interest_component"))
        principal = paise(row.get("principal_component"))
        reliable = (reliable and principal > 0 and scheduled_interest >= 0
                    and row.get("interest_component") is not None
                    and principal + scheduled_interest == paise(row["emi_amount"])
                    and 0 <= paid <= paise(row["emi_amount"]))
        interest = min(paid, scheduled_interest)
        interest_paid += interest
        principal_paid += paid - interest
        principal_left += principal - (paid - interest)
        total_left += paise(row["remaining_amount"])
    unpaid = [p for p in schedule if not p["paid"]]
    if loan:
        reliable = reliable and principal_left + principal_paid == paise(loan.get("principal_amount"))
    outstanding = principal_left / 100 if reliable else None
    return {
        "months_paid": len(schedule) - len(unpaid),
        "months_remaining": len(unpaid),
        "total_principal_paid": principal_paid / 100,
        "total_interest_paid": interest_paid / 100,
        "remaining_principal": outstanding,
        "outstanding_balance": outstanding,
        "remaining_emi_total": total_left / 100,
        "next_due_date": unpaid[0]["due_date"] if unpaid else None,
        "next_unpaid_instalment": unpaid[0] if unpaid else None,
        "is_overdue": any(p["is_overdue"] for p in unpaid),
        "statement_coverage_end": schedule[0]["statement_coverage_end"] if schedule else None,
    }


async def get_loan_progress_summary(loan_id: str, user_id: str) -> dict:
    """Keep the original lookup available to existing non-HTTP callers."""
    from app.services.loan_repayments import find_loan, read_schedule

    loan = await find_loan(user_id, loan_id)
    return progress_summary(await read_schedule(loan), loan)

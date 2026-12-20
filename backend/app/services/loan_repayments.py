"""Owner-scoped MongoDB operations for fixed-EMI tracking."""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from bson import ObjectId
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from app.db.mongo import get_database
from app.ml.loan_tracking import (
    IST, active_amounts, allocations, day, generate_amortization_schedule,
    paise, payment_view, settlement,
)

Money = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class LoanCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    bank_name: str = Field(min_length=1)
    nickname: str | None = Field(default=None, min_length=1, max_length=80)
    loan_type: str = Field(min_length=1)
    principal_amount: Money
    interest_rate: Decimal = Field(ge=0, max_digits=10, decimal_places=6)
    tenure_months: int = Field(gt=0, le=480)
    start_date: datetime
    emi_amount: Money | None = None
    repayment_account_id: str = Field(default="", max_length=128)
    loan_reference: str | None = Field(default=None, min_length=3, max_length=128)
    linked_recommendation_id: str | None = None


def scope(loan: dict) -> dict:
    return {"user_id": loan["user_id"], "loan_id": loan["loan_id"]}


async def create_tracked_loan(user_id: str, data: LoanCreate) -> dict:
    db = get_database()
    start = datetime.combine(data.start_date.date(), datetime.min.time())
    try:
        rows = generate_amortization_schedule(
            data.principal_amount, data.interest_rate, data.tenure_months, start, data.emi_amount
        )
    except (ValueError, OverflowError) as exc:
        raise HTTPException(422, str(exc)) from exc

    now = datetime.now(timezone.utc)
    loan = {
        **data.model_dump(), "loan_id": str(uuid4()), "user_id": user_id,
        "principal_amount": float(data.principal_amount), "interest_rate": float(data.interest_rate),
        "start_date": start, "emi_amount": rows[0]["emi_amount"],
        "status": "active", "created_at": now, "updated_at": now,
    }
    for row in rows:
        row.update(scope(loan))
    periods = await statement_periods(loan)
    # Publish the parent only once its complete schedule is available.
    try:
        await db.loan_payments.insert_many(rows)
        await db.user_loans.insert_one(loan.copy())
    except Exception:
        if not await db.user_loans.find_one(scope(loan), {"_id": 1}):
            await db.loan_payments.delete_many(scope(loan))
        raise
    today = datetime.now(IST).date()
    return {"loan": loan, "schedule_preview": [payment_view(p, periods, today) for p in rows[:3]]}


async def find_loan(user_id: str, loan_id: str) -> dict:
    loan = await get_database().user_loans.find_one(
        {"user_id": user_id, "loan_id": loan_id}, {"_id": 0}
    )
    if not loan:
        raise HTTPException(404, "Loan not found")
    return loan


def account_filter(loan: dict) -> dict:
    alias = loan.get("repayment_account_id") or ""
    return {
        "user_id": ObjectId(loan["user_id"]),
        "account_id": alias if alias else {"$in": ["", None]},
    }


async def statement_periods(loan: dict) -> list[tuple[date | None, date]]:
    """Use completed statement periods only. Older jobs lack an account alias."""
    db = get_database()
    uid = loan["user_id"]
    alias = loan.get("repayment_account_id") or ""
    jobs = db.statements.find(
        {"user_id": {"$in": [uid, ObjectId(uid)]}, "status": "done",
         "$or": [{"account_id": alias}, {"account_id": {"$exists": False}}]},
        {"account_id": 1, "date_range": 1, "statement_period_end": 1},
    )
    linked = None
    periods = []
    async for job in jobs:
        if "account_id" not in job:
            if linked is None:
                ids = await db.transactions.distinct("source_statement_ids", account_filter(loan))
                linked = {str(value) for value in ids}
            if str(job["_id"]) not in linked:
                continue
        span = job.get("date_range") or {}
        end = job.get("statement_period_end") or span.get("end")
        try:
            if end:
                periods.append((day(span["start"]) if span.get("start") else None, day(end)))
        except (TypeError, ValueError):
            continue
    return periods


async def read_schedule(loan: dict) -> list[dict]:
    periods = await statement_periods(loan)
    today = datetime.now(IST).date()
    rows = get_database().loan_payments.find(scope(loan)).sort("month_number", 1)
    return [payment_view(p, periods, today) async for p in rows]


async def get_payment(loan: dict, payment_id: str) -> dict:
    row = await get_database().loan_payments.find_one({**scope(loan), "payment_id": payment_id})
    if not row:
        raise HTTPException(404, "Instalment not found")
    return row


def bank_returns(entries: list[dict]) -> list[dict]:
    undone = {e["undo_return"] for e in entries if e.get("undo_return")}
    return [e for e in entries if e.get("credit_transaction_id") and e["allocation_id"] not in undone]


async def save_allocations(row: dict, entries: list[dict]) -> None:
    """Commit the ledger and its legacy projections together, with optimistic locking."""
    row["allocations"] = entries
    active = active_amounts(entries)
    ids = [e["transaction_id"] for e in entries
           if e["allocation_id"] in active and e.get("transaction_id")]
    for returned in bank_returns(entries):
        # Neither side of a bank return can fund another instalment.
        ids.extend([returned["credit_transaction_id"], returned["debit_transaction_id"]])
    changes = {"allocations": entries, **settlement(row)}
    update = {"$set": changes, "$inc": {"revision": 1}}
    if ids:
        changes["active_transaction_ids"] = ids
    else:
        update["$unset"] = {"active_transaction_ids": ""}
    try:
        result = await get_database().loan_payments.update_one(
            {**scope(row), "payment_id": row["payment_id"], "revision": row.get("revision")},
            update,
        )
    except DuplicateKeyError as exc:
        raise HTTPException(409, "Debit already allocated") from exc
    if not result.matched_count:
        raise HTTPException(409, "Instalment changed, reload and try again")
    row["revision"] = row.get("revision", 0) + 1
    row.update(changes)
    if not ids:
        row.pop("active_transaction_ids", None)


async def confirm_payment(
    loan: dict, row: dict, amount: int, paid_date: date | None = None,
    transaction_id: str | None = None, *, automatic: bool = False, reason: str | None = None,
) -> None:
    db = get_database()
    remaining = paise(settlement(row)["remaining_amount"])
    if not 0 < amount <= remaining:
        raise HTTPException(409, "Amount exceeds the unpaid balance")
    source = "manual"
    if transaction_id is not None:
        txn = await db.transactions.find_one({
            **account_filter(loan), "_id": transaction_id, "is_expense": True,
        })
        if not txn:
            raise HTTPException(404, "Repayment account debit not found")
        if amount > paise(txn["amount"]):
            raise HTTPException(422, "Amount exceeds the debit")
        used = await db.loan_payments.find_one({
            "user_id": loan["user_id"],
            "$or": [{"active_transaction_ids": transaction_id},
                    {"matched_transaction_id": transaction_id, "paid": True}],
        })
        if used:
            raise HTTPException(409, "Debit already allocated")
        try:
            paid_date = day(txn["date"])
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(422, "Debit has no valid payment date") from exc
        source = "auto_matched" if automatic else "transaction"
    now = datetime.now(timezone.utc)
    today = now.astimezone(IST).date()
    if paid_date and paid_date > today:
        raise HTTPException(422, "A future payment cannot be confirmed")
    entry = {
        "allocation_id": str(uuid4()), "kind": "payment", "amount_paise": amount,
        "source": source, "transaction_id": transaction_id,
        "reason": reason or "Payment confirmed by owner",
        "paid_date": (paid_date or today).isoformat(), "recorded_at": now,
    }
    await save_allocations(row, [*allocations(row), entry])


async def reverse_payment(row: dict, allocation_id: str | None = None, amount: int | None = None,
                          *, reason: str = "Reversed by owner", credit_id: str | None = None):
    entries = list(allocations(row))
    active = active_amounts(entries)
    if allocation_id is not None:
        if not any(e["allocation_id"] == allocation_id for e in entries):
            raise HTTPException(404, "Allocation not found")
        if allocation_id not in active or (amount is not None and amount > active[allocation_id]):
            raise HTTPException(409, "Reversal exceeds the confirmed amount")
        active = {allocation_id: amount if amount is not None else active[allocation_id]}
    for target, value in active.items():
        payment = next(e for e in entries if e["allocation_id"] == target)
        entries.append({
            "allocation_id": str(uuid4()), "kind": "reversal", "reverses": target,
            "reason": reason, "credit_transaction_id": credit_id,
            "debit_transaction_id": payment.get("transaction_id"),
            "amount_paise": value, "recorded_at": datetime.now(timezone.utc),
        })
    if active:
        await save_allocations(row, entries)

"""Read-only assessment of the authenticated owner's deduplicated transaction ledger."""
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from statistics import median
from typing import get_args

from app.ml.parser.amount_normalizer import parse_date
from app.services.individual_tax import Receipt, StatementScope, TaxRequest, TAX_LINES, estimate, income_defaults


def _receipt(t, text):
    category = t.get("category")
    if t.get("is_internal_transfer") or category == "Own Account Transfer":
        return "Own transfer"
    if category in {"Refund", "Reimbursement", "Shared Expense Settlement", "UPI Reversal"}:
        return "Refund"
    if category in {"Business Income", "Freelance Income"}:
        return "Business receipts"
    if category in {"Personal Transfer", "Family Support", "Cash Deposit"}:
        return "Review"
    if re.search(r"\b(?:reversal|reversed|refund|cashback|loan|gift|stipend|failed|maturity|redemption)\b", text):
        return "Review"
    if category == "Salary/Income" or re.match(r"^(?:salary|payroll)\b", text):
        return "Salary"
    if re.search(r"\b(?:interest|int(?:t)?\.? *cr|sb *int|(?:fd|td|rd) *int|int *on *(?:fd|td|rd))\b", text):
        if re.search(r"\b(?:fd|td|rd|fixed deposit|term deposit|(?:fd|td|rd)int)\b", text):
            return "Deposit interest"
        if category == "Interest & Cashback" or re.match(r"^(?:sb *int|interest credit|int\.? *cr|bank interest)\b", text):
            return "Bank interest"
    if category == "Investment Income" and re.search(r"dividend|\bdiv\b|div\d", text):
        return "Other income"
    return "Review"


def _method(t, text):
    if t.get("category") in {"Cash Deposit", "ATM & Cash Withdrawal"} or re.match(
            r"^(?:cash (?:dep|with)|atm (?:wdl|cash)|cdm\b)", text):
        return "Cash"
    if t.get("payment_method"):
        return t["payment_method"]
    match = re.match(r"^(upi|neft|imps|rtgs|pos|ach|ecs|ecom|card|netbanking)", text)
    return match[1].upper() if match else "Other"


def _day(raw):
    text = str(raw or "")
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return date.fromisoformat(parse_date(text))


def _year_entries(p: StatementScope, rows: list[dict]):
    """Share year boundaries, validation and receipt classifications with the preview."""
    start = date(p.year, 4, 1)
    end = date(p.year + 1, 4, 1)
    unmatched = set(p.overrides)
    for t in rows:
        try:
            day = _day(t.get("date"))
            if not start <= day < end:
                continue
            value = Decimal(str(t["amount"])).copy_abs().quantize(Decimal(".01"))
            if not value.is_finite() or not isinstance(t.get("is_expense"), bool):
                raise ValueError
        except (ValueError, KeyError, InvalidOperation):
            yield None  # Count skipped rows in the full report.
            continue
        text = str(t.get("description") or "").lower().replace("_", " ").strip()
        kind = None
        if not t["is_expense"]:
            key = str(t["transaction_id"])
            unmatched.discard(key)
            kind = p.overrides.get(key) or _receipt(t, text)
        yield t, day, value, text, kind
    if unmatched:
        raise ValueError("A selected receipt is unavailable for this year. Reload the report.")


def _preview(receipts, months):
    return dict(months=months, **income_defaults(receipts), bank_interest=receipts["Bank interest"],
                deposit_interest=receipts["Deposit interest"], business_receipts=receipts["Business receipts"])


def statement_income(p: StatementScope, rows: list[dict]):
    """Return only editable defaults, without building the transaction report."""
    receipts = dict.fromkeys(get_args(Receipt), Decimal(0))
    months = set()
    for entry in _year_entries(p, rows):
        if entry is not None:
            _, day, value, _, kind = entry
            months.add(day.month)
            if kind is not None:
                receipts[kind] += value
    return _preview(receipts, len(months))


def analyse(p: TaxRequest, rows: list[dict]):
    months = {f"{p.year + i // 12}-{i % 12 + 1:02}": dict(count=0, credits=0, debits=0,
              income=0, spending=0, business=0) for i in range(3, 15)}
    receipts = dict.fromkeys(get_args(Receipt), Decimal(0))
    methods = defaultdict(lambda: dict(count=0, credits=0, debits=0))
    groups = defaultdict(set)
    amounts = defaultdict(list)
    transactions = []
    accounts = set()
    invalid = 0
    for entry in _year_entries(p, rows):
        if entry is None:
            invalid += 1
            continue
        t, day, value, text, kind = entry
        debit = t["is_expense"]
        account = t.get("account_id") or ""
        accounts.add(account)
        month = day.isoformat()[:7]
        description = str(t.get("description") or "")
        key = str(t["transaction_id"])
        category = t.get("category") or "Uncategorized"
        method = _method(t, text)
        direction = "debits" if debit else "credits"
        m = months[month]
        for bucket in [m, methods[method]]:
            bucket["count"] += 1
            bucket[direction] += value
        reasons = []
        if debit:
            if t.get("is_internal_transfer") or category == "Own Account Transfer":
                kind = "Own transfer"
            elif category in {"Credit Card Repayment", "Investments", "Investment Settlement",
                              "Transfer", "Uncategorized", "ATM & Cash Withdrawal"} or method == "Cash":
                kind = "Other outflow"
            else:
                kind = "Spending"
                m["spending"] += value
        else:
            receipts[kind] += value
            if kind in {"Salary", "Bank interest", "Deposit interest", "Other income"}:
                m["income"] += value
            elif kind == "Business receipts":
                m["business"] += value
            elif kind == "Review":
                if method == "Cash":
                    reasons.append("Cash deposit • document source")
                elif re.search(r"\bloan\b", text):
                    reasons.append("Possible loan • verify sanction and principal")
                elif category == "Family Support" or re.search(r"\bgift\b", text):
                    reasons.append("Check gift eligibility and donor records")
                elif re.search(r"\b(?:maturity|redemption|sale proceeds)\b", text):
                    reasons.append("Check cost basis and any taxable gain")
                else:
                    reasons.append("Clarify receipt")
        name = str(t.get("payee_name") or t.get("merchant_name") or t.get("payee_id") or "")
        identity = None if t.get("payee_address_partial") else t.get("payee_id") or name
        group = (account, debit, str(identity).casefold(), value)
        if identity:
            groups[group].add(month)
        if kind != "Own transfer":
            amounts[debit].append(value)
        transactions.append(dict(id=key, date=day.isoformat(), name=name, description=description,
                                 adjusted=key in p.overrides,
                                 amount=value, debit=debit, category=category, method=method, kind=kind,
                                 reasons=reasons, group=group, recurring=t.get("expense_pattern") == "recurring"))
    thresholds = {d: max(25000, median(a) * 5) for d, a in amounts.items() if len(a) >= 5}
    unusual = 0
    for t in transactions:
        t["recurring"] |= len(groups.get(t.pop("group"), ())) >= 3
        if (t["kind"] != "Own transfer" and t["debit"] in thresholds and
                t["amount"] >= thresholds[t["debit"]] and not t["recurring"]):
            unusual += 1
            t["reasons"].append("Unusually large • check supporting records")
    transactions.sort(key=lambda t: (bool(t["reasons"]), t["amount"], t["date"]), reverse=True)
    totals = {k: sum(m[k] for m in months.values()) for k in next(iter(months.values()))}
    totals.update(months=sum(m["count"] > 0 for m in months.values()), accounts=len(accounts),
                  flagged=sum(bool(t["reasons"]) for t in transactions),
                  recurring=sum(t["recurring"] for t in transactions),
                  excluded=sum(receipts[k] for k in ("Own transfer", "Refund", "Exempt gift", "Loan principal")))
    tax = estimate(p, receipts)
    notes = []
    if totals["months"] < 12:
        notes.append(f"Activity in {totals['months']} of 12 months. No annualisation. Add missing accounts or annual totals.")
    if invalid:
        notes.append(f"{invalid} ledger rows with invalid dates, amounts or directions were skipped.")
    if receipts["Review"]:
        notes.append("Unresolved credits are excluded. Check cash sources, loan agreements, gift eligibility and transfers.")
    if any(t["adjusted"] for t in transactions):
        notes.append("Adjusted credit classifications apply only to this report. Annual figures take priority.")
    if unusual:
        notes.append("Large means at least INR 25,000 and five times the median for that direction. This is a review heuristic.")
    if receipts["Salary"] and p.salary is None:
        notes.append("Salary credits may be take-home pay. Replace them with annual gross pay from Form 16.")
    if receipts["Salary"] and p.salary is not None and receipts["Salary"] != p.salary:
        notes.append("Declared salary differs from salary credits. Reconcile payroll deductions and statement coverage.")
    if receipts["Business receipts"] or p.occupation in {"Business", "Both"}:
        notes.append("Check invoices, accounts and restrictions on switching regimes for business income.")
    if receipts["Refund"] or receipts["Exempt gift"] or receipts["Loan principal"]:
        notes.append("Keep refund, reimbursement, gift and loan records. Verify every exclusion.")
    notes.extend([
        "Check gross interest, dividends and TDS against certificates, AIS and Form 26AS. Include income outside the ledger.",
        "Review eligible old-regime housing, savings and health insurance claims. Check eligible employer NPS contributions separately.",
        "No debit is automatically deducted. Special rates, losses, fees and late or advance-tax interest are outside this estimate.",
        "Preliminary estimate only. Have a Chartered Accountant verify the return before filing.",
    ])
    return dict(year=p.year, occupation=p.occupation, age=p.age, rebate_section="156" if p.year == 2026 else "87A",
                totals=totals, monthly=months, methods=methods, receipts=receipts, transactions=transactions,
                statement_income=_preview(receipts, totals["months"]), notes=notes, tax_lines=TAX_LINES, **tax)

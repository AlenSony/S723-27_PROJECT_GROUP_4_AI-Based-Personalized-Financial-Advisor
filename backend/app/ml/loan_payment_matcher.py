"""Deterministic evidence and candidate selection across an entire repayment account."""
from collections import Counter
from datetime import datetime
import os
import re

from app.ml.loan_tracking import IST, active_amounts, allocations, day, paise, settlement
from app.ml.normalize import normalize_merchant

_EMI = re.compile(r"\b(?:emi|nach|ecs|ach|loan|mandate|instalment|installment)\b", re.I)
_RETURN = re.compile(r"\b(?:rev|reversed|reversal|return(?:ed)?|bounce[d]?|refund)\b", re.I)
_LOAN_ID = re.compile(
    r"\b(?:loan(?:\s+(?:account|a/c|ref(?:erence)?|no|id))?|lan)\s*[:#./-]?\s*"
    r"([a-z0-9]+(?:[-/][a-z0-9]+)*)\b", re.I,
)


def narration(txn):
    return " ".join(str(txn.get(key) or "") for key in
                    ("raw_narration", "description", "normalized_text", "bank_reference"))


def contains(text, code):
    return bool(code and re.search(r"(?<![a-z0-9])" + re.escape(code) + r"(?![a-z0-9])", text, re.I))


def lender_name(value):
    name = normalize_merchant(value)
    return re.sub(r"\s+(?:bank|ltd|limited)(?:\s+(?:ltd|limited))?$", "", name)


def candidate(row, loan):
    entries = allocations(row)
    active = active_amounts(entries)
    manual = [e for e in entries if e["allocation_id"] in active and not e.get("transaction_id")]
    return {
        "loan_id": loan["loan_id"], "bank_name": loan["bank_name"],
        "payment_id": row["payment_id"], "due_date": day(row["due_date"]).isoformat(),
        "remaining_amount": settlement(row)["remaining_amount"],
        "manual_allocations": [{"allocation_id": e["allocation_id"],
                                "amount": active[e["allocation_id"]] / 100} for e in manual],
    }


def loan_evidence(txn, loans):
    text = narration(txn)
    names = normalize_merchant(text)
    lenders = {key for key, loan in loans.items()
               if contains(names, lender_name(loan["bank_name"]))}
    # A reference can itself be "LOAN-1234". Do not interpret the numeric
    # suffix of a recognised reference as a second, conflicting identifier.
    raw = txn.get("raw_narration") or txn.get("description", "")
    unmatched = raw
    refs = set()
    for key, loan in loans.items():
        ref = loan.get("loan_reference") or ""
        masked = re.fullmatch(r"[*•xX]{2,}\s*(\d{4})", ref)
        if masked:
            # Require an explicit loan token, never match arbitrary trailing digits.
            ref = "LN" + masked[1]
        if contains(text, ref) or (masked and ref.casefold() == str(txn.get("loan_reference")).casefold()):
            refs.add(key)
            unmatched = re.sub(r"(?<![a-z0-9])" + re.escape(ref) + r"(?![a-z0-9])",
                               " ", unmatched, flags=re.I)
    explicit = {v.casefold() for v in _LOAN_ID.findall(unmatched) if any(c.isdigit() for c in v)}
    if txn.get("loan_reference"):
        explicit.add(txn["loan_reference"].casefold())
        refs.update(key for key, loan in loans.items()
                    if (loan.get("loan_reference") or "").casefold() in explicit)
    identified = {(loans[key].get("loan_reference") or "").casefold() for key in refs}
    identified.update("ln" + r[-4:] for r in list(identified) if re.fullmatch(r"[*•x]{2,}\s*\d{4}", r))
    conflict = (len(refs) > 1 or bool(explicit - identified) or
                bool(refs and lenders and not refs.intersection(lenders)))
    return refs, lenders, conflict


def classify_debit(txn, loans, options, before, after):
    refs, lenders, conflict = loan_evidence(txn, loans)
    text = narration(txn)
    category = txn.get("manual_category") or txn.get("category")
    signal = category == "Loan/EMI" or _EMI.search(text) or txn.get("loan_reference")
    if not (signal or refs or lenders) or txn.get("matched_transfer_id"):
        return None
    value = paise(txn["amount"])
    when = day(txn["date"])
    eligible = refs or lenders or set(loans)
    if conflict:
        eligible = refs | lenders or set(loans)
    relevant = [p for p in options if p["loan_id"] in eligible]
    within = [p for p in relevant if -before <= (when - day(p["due_date"])).days <= after]
    exact = [p for p in within if paise(p["remaining_amount"]) == value]
    manual = [p for p in within if any(paise(m["amount"]) == value for m in p["manual_allocations"])]
    choices = within
    if not signal and not refs and not (exact or manual):
        return None
    if conflict:
        reason = "Conflicting or unrecognised loan references. Verify the loan and lender."
    elif manual:
        reason = "A manual payment already exists. Link this debit without adding another payment."
    elif len(exact) > 1:
        reason = "Multiple instalments have the same amount and compatible dates."
        if not (refs or lenders):
            reason += " Generic mandate without lender or loan reference."
    elif not within:
        reason = f"Outside the matching window ({before} days before to {after} days after)."
    elif not exact:
        reason = ("Partial payment. Confirm the amount and instalment."
                  if any(value < paise(p["remaining_amount"]) for p in within)
                  else "Debit exceeds the remaining instalment. Review the allocation.")
    elif not (refs or lenders):
        reason = "Generic debit or NACH/ECS mandate without a unique lender or loan reference."
    elif _RETURN.search(text):
        reason = "Possible return or fee. Verify the debit before allocating it."
    else:
        evidence = "loan reference" if refs else "lender"
        return {"auto": True, "reason": f"Unique {evidence}, exact unpaid amount and date in window.",
                "candidates": exact}
    if not choices:
        choices = sorted(relevant, key=lambda p: abs((when - day(p["due_date"])).days))
        # Keep the closest scheduled date for every possible loan, including ties.
        nearest = {}
        for p in choices:
            nearest.setdefault(p["loan_id"], abs((when - day(p["due_date"])).days))
        choices = [p for p in choices if abs((when - day(p["due_date"])).days) == nearest[p["loan_id"]]]
    return {"auto": False, "reason": reason, "candidates": choices}


def classify_return(txn, debits, applied, loans):
    text = narration(txn)
    original = txn.get("reversal_of")
    if not original and not _RETURN.search(text):
        return None
    refs, lenders, conflict = loan_evidence(txn, loans)
    possible = []
    for debit_id, option in applied.items():
        debit = debits.get(debit_id)
        if not debit or day(debit["date"]) > day(txn["date"]):
            continue
        bank_id = debit.get("bank_transaction_id")
        by_id = bool(original and original in (debit_id, bank_id))
        by_narration = bool(bank_id and (contains(text, bank_id) or bank_id == txn.get("bank_transaction_id")))
        if original and by_narration and not by_id:
            conflict = True
        identified = by_id or by_narration
        if identified or paise(debit["amount"]) == paise(txn["amount"]):
            possible.append({**option, "debit_transaction_id": debit_id, "identified": identified})
    known = [p for p in possible if p["identified"]]
    if len(known) == 1 and not conflict:
        target = known[0]
        debit = debits[target["debit_transaction_id"]]
        if (not (refs or lenders) or target["loan_id"] in (refs or lenders)) and (
            paise(txn["amount"]) == paise(debit["amount"]) == paise(target["amount"])
        ):
            return {"auto": True, "reason": "Return identifies the original debit and its full amount.",
                    "candidates": known}
    if not (known or original or _EMI.search(text) or possible):
        return None
    return {"auto": False, "reason": "Uncertain return. Verify the original debit and credit amount.",
            "candidates": known or possible}


def avoid_competing_matches(plans):
    """Never use statement order to break a tie between two source rows."""
    counts = Counter(plan["candidates"][0]["payment_id"] for _, plan in plans if plan["auto"])
    for _, plan in plans:
        if plan["auto"] and counts[plan["candidates"][0]["payment_id"]] > 1:
            plan.update(auto=False, reason="Multiple transactions could settle the same instalment.")


def matching_window():
    return (max(0, int(os.getenv("EMI_MATCH_DAYS_BEFORE", "3"))),
            max(0, int(os.getenv("EMI_MATCH_DAYS_AFTER", "7"))))


def valid_transaction(txn):
    try:
        return day(txn["date"]) <= datetime.now(IST).date() and paise(txn["amount"]) > 0
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


async def match_transactions_to_loan_payments(user_id: str, loan_id: str) -> dict:
    """Recheck one loan while considering competing loans on its account."""
    from app.services.loan_match_service import owner_write, reconcile
    from app.services.loan_repayments import find_loan

    loan = await find_loan(user_id, loan_id)
    async with owner_write(user_id):
        return await reconcile(user_id, loan.get("repayment_account_id") or "", loan_id=loan_id)

"""Evaluate payment patterns within one owner's deduplicated ledger."""

from collections import defaultdict
from datetime import date
from math import isfinite
from statistics import median

from .category_suggestions import expense_identity
from .financial_events import SETTLEMENT, is_clearing_debit, is_reversed_payment
from .upi_review import extract_upi_debit_memo, upi_memo_categories


def _sample(row):
    try:
        amount = float(row["amount"])
        day = date.fromisoformat(row["date"][:10])
    except (ValueError, KeyError, TypeError):
        return None
    if amount > 0 and isfinite(amount):
        return day, amount
    return None


def _cadence(days):
    if len(days) < 3:
        return None
    ordered = sorted(days)
    gaps = [(b - a).days for a, b in zip(ordered, ordered[1:])]
    if all(25 <= gap <= 35 for gap in gaps) and all(
        _month_distance(day.day, ordered[0].day) <= 4 for day in ordered
    ):
        return "monthly_recurring"
    if all(6 <= gap <= 8 for gap in gaps):
        return "weekly_recurring"
    if all(1 <= gap <= 2 for gap in gaps):
        return "daily_routine"
    return None


def _month_distance(left, right):
    gap = abs(left - right)
    return min(gap, 31 - gap)


def _stable(amounts):
    centre = median(amounts)
    return all(abs(value - centre) <= centre * 0.15 for value in amounts)


def payment_context(rows, rules, pairs):
    """Return category, pattern or review evidence indexed by transaction ID.

    Only manual examples train personal ranges. Inferred results are rebuilt
    from raw evidence on every reconciliation, including overlapping imports.
    """
    confirmed = defaultdict(list)
    candidates = defaultdict(list)
    evidence = {}
    for row in rows:
        if row.get("is_expense") is not True or row["_id"] in pairs:
            continue
        sample = _sample(row)
        if not sample:
            continue
        if row.get("manual_category"):
            identity = expense_identity(row)
            if identity and rules[identity].mode == "learned":
                confirmed[identity].append(sample)
            continue
        if row.get("category") not in {"Transfer", "Uncategorized"}:
            continue
        txid = row["_id"]
        day, amount = sample
        description = row.get("description") or ""
        account = row.get("account_id") or ""
        if is_reversed_payment(description):
            evidence[txid] = {"note": "Check this possible refund, reversal or failed payment."}
            continue
        if is_clearing_debit(description):
            # Different mandates often share the clearing house. Keep their
            # payment amounts separate, even when charged on adjacent days.
            key = (account, "clearing", round(amount, 2), SETTLEMENT)
            candidates[key].append((txid, day, amount))
            evidence[txid] = {"note": "Clearing debit. Confirm whether this was an investment."}
            continue
        identity = expense_identity(row)
        if not identity:
            continue
        rule = rules.get(identity)
        if rule and rule.mode in {"always", "conflict", "paused"}:
            continue
        if rule and rule.mode == "learned":
            candidates[(account, "personal", identity, rule.category)].append((txid, day, amount))
            continue
        memo = extract_upi_debit_memo(description)
        labels = upi_memo_categories(memo) if memo else []
        if len(labels) == 1 and (not rule or rule.category == labels[0]):
            candidates[(account, "memo", identity, labels[0])].append((txid, day, amount))

    for (_, kind, identity, category), payments in candidates.items():
        if kind == "personal":
            history = confirmed[identity]
            if len(history) < 3:
                continue
            dates, amounts = zip(*history)
            cadence = _cadence(dates)
            stable = _stable(amounts)
            typical = median(amounts)
            for txid, day, amount in payments:
                if stable and abs(amount - typical) > typical * 0.5:
                    evidence[txid] = {"note": "Amount differs from your usual payments to this payee."}
                elif cadence == "monthly_recurring" and all(
                    _month_distance(day.day, d.day) > 7 for d in dates
                ):
                    evidence[txid] = {"note": "Payment falls outside your usual monthly dates."}
                elif cadence:
                    evidence[txid] = {"pattern": cadence}
            continue

        # Look for supported runs. A later gap or an isolated outlier should
        # not erase an earlier run, or inherit its classification.
        payments.sort(key=lambda payment: payment[1])
        for start in range(len(payments) - 2):
            window = payments[start:start + 3]
            cadence = _cadence([day for _, day, _ in window])
            if not cadence or not _stable([amount for _, _, amount in window]):
                continue
            if kind == "clearing" and cadence != "monthly_recurring":
                continue
            for txid, _, _ in window:
                evidence[txid] = {"category": category, "pattern": cadence}
    return evidence

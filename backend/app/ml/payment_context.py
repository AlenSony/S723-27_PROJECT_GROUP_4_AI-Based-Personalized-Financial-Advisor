"""Evaluate payment patterns within one owner's deduplicated ledger."""

from bisect import bisect_left
from collections import defaultdict
from datetime import date
from math import isfinite
from statistics import median

from .category_suggestions import AUTO_THRESHOLD, payee_identity
from .financial_events import SETTLEMENT, is_clearing_debit, is_reversed_payment
from .upi_review import credit_memo_category, extract_upi_debit_memo, upi_memo_categories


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
        debit = row.get("is_expense")
        if not isinstance(debit, bool) or row["_id"] in pairs:
            continue
        sample = _sample(row)
        identity = payee_identity(row)
        rule = rules.get(identity)
        if row.get("manual_category"):
            if sample and rule and rule.mode in {"learned", "mixed"}:
                confirmed[(identity, row["manual_category"])].append(sample)
            continue
        if row.get("category") not in {"Transfer", "Uncategorized"}:
            continue
        txid = row["_id"]
        if not sample:
            if rule:
                evidence[txid] = {"note": "Check the payment date and amount.", "block_suggestion": True}
            continue
        day, amount = sample
        description = row.get("description") or ""
        account = row.get("account_id") or ""
        if not debit and (purpose := credit_memo_category(description)):
            # Explicit non-income evidence wins over a sender's default.
            evidence[txid] = {"category": purpose}
            continue
        if is_reversed_payment(description):
            evidence[txid] = {"note": "Check this possible refund, reversal or failed payment.",
                              "block_suggestion": True}
            continue
        if debit and is_clearing_debit(description):
            # Different mandates often share the clearing house. Keep their
            # payment amounts separate, even when charged on adjacent days.
            key = (account, "clearing", round(amount, 2), SETTLEMENT)
            candidates[key].append((txid, day, amount))
            evidence[txid] = {"note": "Clearing debit. Confirm whether this was an investment."}
            continue
        if not identity:
            continue
        memo = extract_upi_debit_memo(description) if debit else None
        labels = upi_memo_categories(memo) if memo else []
        if rule and rule.mode in {"conflict", "paused"}:
            continue
        if rule and labels and labels != [rule.match(row)]:
            evidence[txid] = {"note": "Payment details differ from your saved category.",
                              "block_suggestion": True}
            continue
        if rule and rule.mode == "always":
            continue
        if identity[1].partition("@")[0] in {"cred.club", "gokiwitech.bdpg"}:
            if rule:
                evidence[txid] = {"note": "This payment service can handle several merchants."}
            continue
        if rule and rule.automatic:
            label = rule.match(row)
            if label:
                candidates[(account, "personal", identity, label)].append((txid, day, amount))
            else:
                evidence[txid] = {"note": "Amount falls outside your confirmed categories."}
            continue
        if len(labels) == 1 and (not rule or rule.category == labels[0]):
            candidates[(account, "memo", identity, labels[0])].append((txid, day, amount))

    for (_, kind, identity, category), payments in candidates.items():
        if kind == "personal":
            history = confirmed[(identity, category)]
            if len(history) < AUTO_THRESHOLD:
                for txid, _, _ in payments:
                    evidence[txid] = {"note": "Not enough valid payment examples."}
                continue
            dates, amounts = zip(*history)
            cadence = _cadence(dates)
            stable = _stable(amounts)
            typical = median(amounts)
            ordered = sorted(amounts)
            for txid, day, amount in payments:
                # For variable histories, require a nearby example. Two widely
                # separated amounts do not justify every value in between.
                if stable:
                    similar = abs(amount - typical) <= typical * 0.5
                else:
                    i = bisect_left(ordered, amount / 1.25)
                    similar = i < len(ordered) and ordered[i] * 0.75 <= amount
                if not similar:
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

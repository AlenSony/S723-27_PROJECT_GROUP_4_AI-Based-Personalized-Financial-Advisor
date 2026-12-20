"""
Monthly financial bucket classification layer.

Sits on top of the existing categorization pipeline (rules → ML → LLM).
Consumes already-categorized transactions and maps them into a smaller set
of financial-planning buckets (Income, Savings, Essential, Discretionary,
and Transfer sub-buckets), then computes per-calendar-month summaries with
savings rates.

Design constraints:
  - Does NOT modify rules.py, categorizer.py, transfer_resolution.py, or
    any other upstream module.
  - The "Transfer" category is handled separately from BUCKET_MAP because
    it requires payee-level analysis (occurrence count, average amount,
    credit ratio) rather than a simple per-category static mapping.
  - Partial months (first and last in a statement) are flagged, not
    excluded, so the caller can decide how to present them.
"""

import logging
from collections import defaultdict

from .rules import VARIABLE_INCOME, get_financial_role

logger = logging.getLogger(__name__)

LOAN_SUMMARY_FIELDS = (
    "loan_reliable_income", "loan_fixed_obligations", "loan_essential_expense",
    "loan_existing_emi", "recorded_credits", "recorded_debits",
    "own_transfer_debits", "own_transfer_credits", "spending_debits",
)


def is_loan_income(txn: dict) -> bool:
    return (not txn.get("is_expense", True)
            and txn.get("category") in {"Salary/Income", "Recurring Income"}
            and (txn.get("manual_category") == txn["category"]
                 or txn.get("source") in {"rule", "user_correction"}))

# BUCKET_MAP removed in favor of single-source-of-truth get_financial_role() in rules.py


# ── Transfer payee classification ────────────────────────────────────────────

def classify_transfer_payees(
    transactions: list[dict],
    min_occurrences: int = 3,
    min_avg_amount: float = 1000.0,
    credit_ratio_income: float = 0.7,
    credit_ratio_obligation: float = 0.3,
) -> dict[str, str]:
    """Classify Transfer-category payees into sub-buckets.

    Parameters
    ----------
    transactions : list[dict]
        Only rows with ``category == "Transfer"``.  Each dict must have at
        least ``payee_id`` (str), ``amount`` (float), and ``is_expense``
        (bool — True for debit, False for credit).
    min_occurrences : int
        Minimum transactions with this payee before pattern analysis kicks in.
    min_avg_amount : float
        Minimum average transaction amount (absolute) for Recurring Income /
        Recurring Obligation classification.
    credit_ratio_income : float
        Minimum credit ratio (credits / total) for Recurring Income.
    credit_ratio_obligation : float
        Maximum credit ratio for Recurring Obligation (i.e. mostly debits).

    Returns
    -------
    dict[str, str]
        ``{payee_id: label}`` where label is one of
        ``"Recurring Income (Transfer)"``,
        ``"Recurring Obligation (Transfer)"``, or
        ``"Social/Discretionary (Transfer)"``.
        Rows with no payee_id are excluded from grouping — they get the
        Social/Discretionary default at application time, not here.
    """
    # Group by payee_id, skipping rows with no payee_id.
    payee_groups: dict[str, list[dict]] = defaultdict(list)
    for txn in transactions:
        pid = txn.get("payee_id", "")
        if pid:  # skip empty / missing payee_id
            payee_groups[pid].append(txn)

    labels: dict[str, str] = {}

    for pid, txns in payee_groups.items():
        count = len(txns)

        if count < min_occurrences:
            labels[pid] = "Social/Discretionary (Transfer)"
            continue

        total_amount = sum(abs(t.get("amount", 0)) for t in txns)
        avg_amount = total_amount / count if count > 0 else 0.0

        credit_count = sum(1 for t in txns if not t.get("is_expense", True))
        credit_ratio = credit_count / count if count > 0 else 0.0

        if avg_amount >= min_avg_amount and credit_ratio >= credit_ratio_income:
            labels[pid] = "Recurring Income (Transfer)"
        elif avg_amount >= min_avg_amount and credit_ratio <= credit_ratio_obligation:
            labels[pid] = "Recurring Obligation (Transfer)"
        else:
            labels[pid] = "Social/Discretionary (Transfer)"

    return labels


# ── Per-transaction bucket resolution ────────────────────────────────────────

def bucket_for_transaction(
    transaction: dict,
    transfer_payee_labels: dict[str, str],
) -> str:
    """Return the final financial-planning bucket for one transaction.

    If ``category == "Transfer"``: looks up ``payee_id`` in
    *transfer_payee_labels*; if the payee_id is missing or not found,
    defaults to ``"Social/Discretionary (Transfer)"``.

    Otherwise: uses ``BUCKET_MAP``, falling back to ``"Unclassified"`` for
    any category not in the map (with a logged warning so unmapped
    categories are never silently lost).
    """
    category = transaction.get("category", "")
    if transaction.get('is_internal_transfer') or category == 'Own Account Transfer':
        return 'Internal Transfer'
    if transaction.get('needs_review'):
        return 'Unclassified' if transaction.get('is_expense') else 'Unverified Credit'

    raw_role = get_financial_role(category)
    if raw_role == "Ambiguous Transfer":
        pid = transaction.get("payee_id", "")
        if pid and pid in transfer_payee_labels:
            return transfer_payee_labels[pid]
        return "Social/Discretionary (Transfer)"

    return raw_role


# ── Monthly summary computation ─────────────────────────────────────────────

def compute_monthly_summary(
    transactions: list[dict],
    transfer_payee_labels: dict[str, str] | None = None,
) -> list[dict]:
    """Compute per-calendar-month financial summaries.

    Parameters
    ----------
    transactions : list[dict]
        Full categorized transaction list for a statement.  Each dict must
        have at least: ``date`` (ISO str, e.g. ``"2026-05-15"``),
        ``category`` (str), ``amount`` (float, always positive),
        ``is_expense`` (bool — True for debit, False for credit),
        ``payee_id`` (str).
    transfer_payee_labels : dict[str, str] | None
        Pre-computed transfer payee classifications (output of
        ``classify_transfer_payees``).  When provided, this is used
        directly instead of re-classifying from *transactions* alone.
        Callers that only pass a single month's transactions (e.g.
        ``recompute_monthly_summaries``) should pre-compute labels
        from the full transaction history to avoid under-counting
        cross-month recurring payees.

    Returns
    -------
    list[dict]
        Per-month summaries sorted chronologically, each containing:
        ``month`` (YYYY-MM), ``is_partial_month`` (bool), and bucket
        totals / savings rate.
    """
    # Classify transfer payees — use pre-computed labels when available.
    if transfer_payee_labels is None:
        transfer_txns = [t for t in transactions if t.get("category") == "Transfer"]
        transfer_labels = classify_transfer_payees(transfer_txns)
    else:
        transfer_labels = transfer_payee_labels

    # Group transactions by calendar month.
    months: dict[str, list[dict]] = defaultdict(list)
    for txn in transactions:
        date_str = txn.get("date", "")
        if len(date_str) >= 7:
            month_key = date_str[:7]  # YYYY-MM
        else:
            month_key = "unknown"
        months[month_key].append(txn)

    sorted_months = sorted(months.keys())

    # First and last months are partial (statement may start/end mid-month).
    partial_months = set()
    if len(sorted_months) >= 1:
        partial_months.add(sorted_months[0])
    if len(sorted_months) >= 2:
        partial_months.add(sorted_months[-1])

    result = []
    for month_key in sorted_months:
        month_txns = months[month_key]

        # Initialize bucket totals.
        total_income = 0.0
        total_savings_debit = 0.0   # new investments (money out)
        total_savings_credit = 0.0  # redemptions (money back)
        total_essential = 0.0
        total_discretionary = 0.0
        total_recurring_obligation = 0.0
        total_social_transfer = 0.0
        total_unclassified_cash = 0.0
        total_unclassified = 0.0
        card_repayments = 0.0
        variable_income = 0.0
        loan_reliable_income = 0.0
        existing_emi = 0.0
        recorded_credits = recorded_debits = 0.0
        own_transfer_credits = own_transfer_debits = 0.0
        essential_excluding_emi = 0.0

        for txn in month_txns:
            bucket = bucket_for_transaction(txn, transfer_labels)
            amount = abs(txn.get("amount", 0))
            is_expense = txn.get("is_expense", True)
            if is_expense:
                recorded_debits += amount
                if bucket == "Internal Transfer":
                    own_transfer_debits += amount
            else:
                recorded_credits += amount
                if bucket == "Internal Transfer":
                    own_transfer_credits += amount

            if bucket == "Income":
                # Only count credit-side for income.
                if not is_expense:
                    total_income += amount
                    if txn.get("category") in VARIABLE_INCOME:
                        variable_income += amount
                    if is_loan_income(txn):
                        loan_reliable_income += amount
            elif bucket == "Recurring Income (Transfer)":
                # Transfer-based income: credit-side only.
                if not is_expense:
                    total_income += amount
                else:
                    # Debit to a "recurring income" payee is unusual;
                    # treat as social transfer.
                    total_social_transfer += amount
            elif bucket == "Card Repayment":
                if is_expense:
                    card_repayments += amount
            elif bucket == "Savings":
                # Debits = new investments; credits = redemptions/returns.
                if is_expense:
                    total_savings_debit += amount
                else:
                    total_savings_credit += amount
            elif bucket == "Essential":
                # Debits = spending; credits = refunds/reversals.
                if txn.get("category") == "Loan/EMI":
                    if is_expense:
                        existing_emi += amount
                else:
                    essential_excluding_emi += amount if is_expense else -amount
                if is_expense:
                    total_essential += amount
                else:
                    total_essential -= amount
            elif bucket == "Discretionary":
                if is_expense:
                    total_discretionary += amount
                else:
                    total_discretionary -= amount
            elif bucket == "Recurring Obligation (Transfer)":
                # Debits = payments to obligation payee;
                # credits = refunds/returns from that payee.
                if is_expense:
                    total_recurring_obligation += amount
                else:
                    total_recurring_obligation -= amount
            elif bucket == "Social/Discretionary (Transfer)":
                if is_expense:
                    total_social_transfer += amount
                else:
                    total_social_transfer -= amount
            elif bucket == "Unclassified Cash":
                if is_expense:
                    total_unclassified_cash += amount
                else:
                    total_unclassified_cash -= amount
            elif bucket == "Unclassified":
                if is_expense:
                    total_unclassified += amount
                else:
                    total_unclassified -= amount

        # Floor buckets at 0 — a negative total means credits exceeded
        # debits (e.g. net refund month), which shouldn't reduce other
        # buckets or produce negative expense totals.
        total_essential = max(total_essential, 0.0)
        total_discretionary = max(total_discretionary, 0.0)
        total_recurring_obligation = max(total_recurring_obligation, 0.0)
        total_social_transfer = max(total_social_transfer, 0.0)
        total_unclassified_cash = max(total_unclassified_cash, 0.0)
        total_unclassified = max(total_unclassified, 0.0)

        # Net savings = new investments minus redemptions, floored at 0.
        total_savings = max(total_savings_debit - total_savings_credit, 0.0)

        # Net expense = everything that isn't Income or Savings.
        net_expense = (
            total_essential
            + total_discretionary
            + total_recurring_obligation
            + total_social_transfer
            + total_unclassified_cash
            + total_unclassified
        )

        # Savings rate — None if no income, to avoid division-by-zero
        # or nonsensical percentages.
        if total_income > 0:
            savings_rate = round((total_savings / total_income) * 100, 1)
        else:
            savings_rate = None

        result.append({
            "month": month_key,
            "is_partial_month": month_key in partial_months,
            "total_income": round(total_income, 2),
            **({"variable_income": round(variable_income, 2)} if variable_income else {}),
            "loan_reliable_income": round(loan_reliable_income, 2),
            "loan_existing_emi": round(existing_emi, 2),
            "recorded_credits": round(recorded_credits, 2),
            "recorded_debits": round(recorded_debits, 2),
            "own_transfer_credits": round(own_transfer_credits, 2),
            "own_transfer_debits": round(own_transfer_debits, 2),
            "spending_debits": round(recorded_debits - own_transfer_debits - total_savings_debit, 2),
            "loan_fixed_obligations": round(existing_emi + total_recurring_obligation, 2),
            "loan_essential_expense": round(max(essential_excluding_emi, 0.0), 2),
            "total_savings": round(total_savings, 2),
            "total_essential": round(total_essential, 2),
            "total_discretionary": round(total_discretionary, 2),
            "total_recurring_obligation": round(total_recurring_obligation, 2),
            "total_social_transfer": round(total_social_transfer, 2),
            "total_unclassified_cash": round(total_unclassified_cash, 2),
            "total_unclassified": round(total_unclassified, 2),
            **({"card_repayments": round(card_repayments, 2)} if card_repayments else {}),
            "net_expense": round(net_expense, 2),
            "savings_rate": savings_rate,
        })

    return result


# ── Top-level orchestration ──────────────────────────────────────────────────

def build_financial_summary(transactions: list[dict]) -> dict:
    """Run the full financial planning pipeline.

    1. Classify Transfer-category payees into sub-buckets.
    2. Compute per-month summaries using those labels.

    Parameters
    ----------
    transactions : list[dict]
        Full categorized transaction list (all categories, not just
        Transfer).

    Returns
    -------
    dict
        ``{"monthly": [...], "transfer_payee_labels": {...}}`` so callers
        can surface which payees were classified which way, for
        transparency and debugging.
    """
    transfer_txns = [t for t in transactions if t.get("category") == "Transfer"]
    transfer_labels = classify_transfer_payees(transfer_txns)
    monthly = compute_monthly_summary(transactions, transfer_payee_labels=transfer_labels)

    return {
        "monthly": [
            {key: value for key, value in row.items() if key not in LOAN_SUMMARY_FIELDS}
            for row in monthly
        ],
        "transfer_payee_labels": transfer_labels,
    }

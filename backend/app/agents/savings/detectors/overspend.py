"""
Category Overspend Detector.

Compares the current month's per-category spend to the user's own trailing
3-month average.  Flags if ≥1.25× the average.  Also computes a secondary
50/30/20 split signal.

Reuses the existing ``spending_analyzer`` module's aggregation and baseline
functions for consistency.

Pure function — no DB or LLM calls.
"""

from __future__ import annotations

from app.utils.currency import format_inr

import logging
from typing import Any

from app.agents.savings.config import SavingsConfig, DEFAULT_CONFIG
from app.agents.savings.models import Opportunity
from app.ml.spending_analyzer import aggregate_monthly, compute_baseline

logger = logging.getLogger(__name__)

# Categories that represent income, not spend — always excluded.
_INCOME_CATEGORIES = frozenset({
    "Salary/Income",
    "Interest & Cashback",
})

# Categories that are structural, not actionable overspend.
_EXCLUDED_CATEGORIES = frozenset({
    "Transfer",
    "ATM & Cash Withdrawal",
    "Investments",
    "Loan/EMI",
    "Insurance",
})


def detect_overspend(
    transactions: list[dict[str, Any]],
    target_month: str,
    monthly_history: list[dict[str, Any]] | None = None,
    total_income: float | None = None,
    config: SavingsConfig | None = None,
) -> list[Opportunity]:
    """Detect categories where the user is overspending.

    Parameters
    ----------
    transactions
        All categorized transactions for the user.
    target_month
        ``"YYYY-MM"`` month to analyse.
    monthly_history
        Pre-computed monthly aggregations for previous months (output of
        ``aggregate_monthly`` per past month).  If ``None``, they are
        computed from *transactions*.
    total_income
        User's total income for the target month.  Used for the 50/30/20
        secondary signal.  If ``None``, the signal is skipped.
    config
        Tunable thresholds.

    Returns
    -------
    list[Opportunity]
    """
    if config is None:
        config = DEFAULT_CONFIG
    cfg = config.overspend

    if not transactions:
        return []

    # ── 1. Build monthly history if not provided ──────────────────────────
    if monthly_history is None:
        months: set[str] = set()
        for txn in transactions:
            d = str(txn.get("date", ""))
            if len(d) >= 7:
                months.add(d[:7])
        monthly_history = []
        for m in sorted(months):
            if m >= target_month:
                continue
            monthly_history.append(aggregate_monthly(transactions, m))

    # ── 2. Aggregate the target month ─────────────────────────────────────
    current_agg = aggregate_monthly(transactions, target_month)
    categories = current_agg.get("categories", {})

    if not categories:
        return []

    opportunities: list[Opportunity] = []

    for category, cat_data in categories.items():
        if category in _INCOME_CATEGORIES or category in _EXCLUDED_CATEGORIES:
            continue

        current_spend = cat_data.get(
            "effective_spent", cat_data.get("total_spent", 0.0),
        )
        if current_spend <= 0:
            continue

        # ── Baseline comparison ───────────────────────────────────────────
        baseline = compute_baseline(
            monthly_history, category, target_month,
            trailing_n=cfg.trailing_months,
        )

        baseline_mean = baseline.get("mean", 0.0)
        months_used = baseline.get("months_used", 0)

        # Graceful skip when insufficient history
        if months_used < 1 or baseline_mean <= 0:
            continue

        ratio = current_spend / baseline_mean
        if ratio < cfg.overspend_ratio:
            continue

        excess = current_spend - baseline_mean
        # Cap the estimated saving sensibly
        monthly_saving = round(
            min(excess, current_spend * cfg.max_saving_cap_ratio), 2,
        )

        # Lower confidence with fewer months
        confidence = 0.7 if months_used >= cfg.trailing_months else 0.5

        # Collect evidence — transaction IDs in this category this month
        evidence_ids: list[str] = []
        for txn in transactions:
            d = str(txn.get("date", ""))
            if (
                len(d) >= 7
                and d[:7] == target_month
                and txn.get("category") == category
                and txn.get("is_expense", True)
                and txn.get("transaction_id")
            ):
                evidence_ids.append(str(txn["transaction_id"]))

        pct_over = round((ratio - 1) * 100, 1)
        opp = Opportunity(
            type="overspend",
            category=category,
            title=f"{category} spending is {pct_over}% above your average",
            monthly_saving=monthly_saving,
            confidence=confidence,
            ease=0.4,  # behaviour change is harder than cancelling a sub
            evidence=evidence_ids,
            action=f"Reduce {category} spending to your {months_used}-month average of {format_inr(baseline_mean, include_decimals=False)}",
            meta={
                "current_spend": round(current_spend, 2),
                "baseline_mean": round(baseline_mean, 2),
                "ratio": round(ratio, 2),
                "pct_over": pct_over,
                "months_used": months_used,
            },
        )
        opportunities.append(opp)

    # ── 3. Secondary signal: 50/30/20 rule ────────────────────────────────
    # This is informational; we do NOT duplicate opportunities already
    # flagged above.  We just annotate meta if the overall wants ratio
    # exceeds 30 %.
    if total_income and total_income > 0:
        total_wants = sum(
            v.get("effective_spent", v.get("total_spent", 0.0))
            for k, v in categories.items()
            if k not in _INCOME_CATEGORIES
            and k not in _EXCLUDED_CATEGORIES
            and k not in {"Rent", "Utilities", "Healthcare", "Education", "Groceries"}
        )
        wants_pct = total_wants / total_income
        for opp in opportunities:
            opp.meta["wants_pct_of_income"] = round(wants_pct * 100, 1)
            opp.meta["wants_budget_pct"] = round(cfg.wants_ratio * 100, 1)

    return opportunities

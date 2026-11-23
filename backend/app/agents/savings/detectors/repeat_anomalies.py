"""
Repeat Anomaly Detector.

Reuses the spending-analyzer's overspend detection.  Only flags categories
that are flagged as overspent in ≥2 of the trailing months.  One-off spikes
are **not** flagged — this detector targets persistent patterns.

Pure function — no DB or LLM calls.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

from app.agents.savings.config import SavingsConfig, DEFAULT_CONFIG
from app.agents.savings.models import Opportunity
from app.ml.spending_analyzer import (
    aggregate_monthly,
    compute_baseline,
    detect_overspending,
)

logger = logging.getLogger(__name__)

# Same exclusion sets as the overspend detector.
_INCOME_CATEGORIES = frozenset({
    "Salary/Income",
    "Interest & Cashback",
})
_EXCLUDED_CATEGORIES = frozenset({
    "Transfer",
    "ATM & Cash Withdrawal",
    "Investments",
    "Loan/EMI",
    "Insurance",
})


def detect_repeat_anomalies(
    transactions: list[dict[str, Any]],
    target_month: str,
    config: SavingsConfig | None = None,
) -> list[Opportunity]:
    """Detect categories with recurring overspend across multiple months.

    Parameters
    ----------
    transactions
        All categorized transactions for the user.
    target_month
        ``"YYYY-MM"`` month to analyse.
    config
        Tunable thresholds.

    Returns
    -------
    list[Opportunity]
    """
    if config is None:
        config = DEFAULT_CONFIG
    cfg = config.repeat_anomaly

    if not transactions:
        return []

    # ── 1. Collect all distinct months up to and including target ─────────
    all_months: set[str] = set()
    for txn in transactions:
        d = str(txn.get("date", ""))
        if len(d) >= 7:
            all_months.add(d[:7])

    months_sorted = sorted(m for m in all_months if m <= target_month)
    if len(months_sorted) < cfg.min_months_flagged:
        return []

    # We'll check the most recent N months where N = min_months_flagged + 2
    # (a window big enough to detect recurrence).
    window_size = cfg.min_months_flagged + 2
    check_months = months_sorted[-window_size:]

    # ── 2. For each month, compute aggregation and baselines ──────────────
    # Build full monthly history (all months before each check month)
    monthly_aggs: dict[str, dict[str, Any]] = {}
    for m in months_sorted:
        monthly_aggs[m] = aggregate_monthly(transactions, m)

    # Track which categories are flagged per month
    flagged_months: dict[str, list[str]] = defaultdict(list)  # cat → [months]

    for month in check_months:
        agg = monthly_aggs[month]
        # History = all months strictly before this one
        history = [monthly_aggs[m] for m in months_sorted if m < month]

        for category, cat_data in agg.get("categories", {}).items():
            if category in _INCOME_CATEGORIES or category in _EXCLUDED_CATEGORIES:
                continue

            effective_spend = cat_data.get(
                "effective_spent", cat_data.get("total_spent", 0.0),
            )
            if effective_spend <= 0:
                continue

            baseline = compute_baseline(history, category, month, trailing_n=3)
            flag = detect_overspending(effective_spend, baseline)

            if flag.get("flagged", False):
                flagged_months[category].append(month)

    # ── 3. Only keep categories flagged in ≥ min_months_flagged months ────
    opportunities: list[Opportunity] = []

    for category, months_list in flagged_months.items():
        if len(months_list) < cfg.min_months_flagged:
            continue

        # Use the most recent month's data for the saving estimate
        latest_month = max(months_list)
        latest_agg = monthly_aggs[latest_month]
        cat_data = latest_agg.get("categories", {}).get(category, {})
        current_spend = cat_data.get(
            "effective_spent", cat_data.get("total_spent", 0.0),
        )

        # Compute baseline from months outside the flagged window
        non_flagged_months = [
            m for m in months_sorted if m not in months_list and m < latest_month
        ]
        history_for_baseline = [monthly_aggs[m] for m in non_flagged_months]
        baseline = compute_baseline(
            history_for_baseline, category, latest_month, trailing_n=3,
        )
        baseline_mean = baseline.get("mean", 0.0)

        excess = current_spend - baseline_mean if baseline_mean > 0 else 0
        monthly_saving = round(max(excess, 0), 2)

        if monthly_saving <= 0:
            continue

        evidence_ids: list[str] = []
        for txn in transactions:
            d = str(txn.get("date", ""))
            if (
                len(d) >= 7
                and d[:7] in months_list
                and txn.get("category") == category
                and txn.get("is_expense", True)
                and txn.get("transaction_id")
            ):
                evidence_ids.append(str(txn["transaction_id"]))

        months_str = ", ".join(sorted(months_list))
        opp = Opportunity(
            type="repeat_anomaly",
            category=category,
            title=f"{category} has been consistently high ({len(months_list)} months)",
            monthly_saving=monthly_saving,
            confidence=0.80,
            ease=0.35,
            evidence=evidence_ids,
            action=f"Your {category} spending has been elevated in {months_str}. Review and set a budget.",
            meta={
                "flagged_months": sorted(months_list),
                "current_spend": round(current_spend, 2),
                "baseline_mean": round(baseline_mean, 2),
            },
        )
        opportunities.append(opp)

    return opportunities

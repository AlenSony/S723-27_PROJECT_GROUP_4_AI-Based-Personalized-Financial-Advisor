"""
Monthly Spending Analyzer — deterministic analysis pipeline.

Sits downstream of the existing Expense Categorizer.  Groups categorized
transactions by (user_id, category, month), computes rolling baselines from
the user's own history, and flags overspending with severity levels.

Design constraints:
  - Pure functions — no DB access, no LLM calls, no I/O.
  - Each function is independently testable.
  - Consistent with the project's "deterministic computation → LLM synthesis"
    architecture: this module does the math; an LLM agent downstream turns
    flagged categories into natural-language explanations.

Functions:
  - ``aggregate_monthly()``       — group transactions by category for a month
  - ``compute_baseline()``        — rolling trailing-N-month stats per category
  - ``detect_overspending()``     — flag + severity for one category-month
  - ``generate_summary_payload()`` — assemble final structured JSON
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from collections import defaultdict
from statistics import mean, pstdev
from typing import Any, Optional

from app.utils.currency import format_inr
from .financial_events import DIVIDEND, excluded_from_spending
from .rules import CREDIT_CATEGORIES

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass
class SpendingAnalyzerConfig:
    """Tunable parameters for the spending analysis pipeline.

    All thresholds are expressed as fractions (0.30 = 30%).
    """

    trailing_months: int = 3
    """Number of trailing complete months to use for baseline calculation."""

    std_dev_multiplier: float = 1.5
    """Flag when spend exceeds ``mean + std_dev_multiplier × σ``."""

    percentage_threshold: float = 0.30
    """Fallback: flag when spend exceeds ``mean × (1 + percentage_threshold)``."""

    low_sample_cutoff: int = 3
    """Use the percentage rule instead of σ when fewer than this many months."""

    severity_mild: float = 0.20
    """Percent over baseline for 'mild' severity (≥20%)."""

    severity_moderate: float = 0.50
    """Percent over baseline for 'moderate' severity (≥50%)."""

    severity_severe: float = 1.00
    """Percent over baseline for 'severe' severity (≥100%)."""

    exclude_patterns: list[str] = field(
        default_factory=lambda: ["annual"],
    )
    """Transaction expense_pattern values to exclude from overspending detection."""


DEFAULT_CONFIG = SpendingAnalyzerConfig()


# ---------------------------------------------------------------------------
# 1. Monthly aggregation
# ---------------------------------------------------------------------------

def group_transactions_by_month(transactions: list[dict]) -> dict[str, list[dict]]:
    """Partition once so history calculations avoid scanning all rows per month."""
    months = defaultdict(list)
    for txn in transactions:
        value = txn.get("date", "")
        if isinstance(value, str) and len(value) >= 7:
            months[value[:7]].append(txn)
    return dict(months)


def aggregate_monthly(
    transactions: list[dict[str, Any]],
    target_month: str,
) -> dict[str, Any]:
    """Group transactions for *target_month* by category.

    Parameters
    ----------
    transactions
        Already-categorized transaction dicts.  Expected keys:
        ``date`` (ISO str, e.g. ``"2026-08-15"``), ``category`` (str),
        ``amount`` (float, always positive), ``is_expense`` (bool),
        ``expense_pattern`` (str, optional).
    target_month
        ``"YYYY-MM"`` string identifying the month to aggregate.

    Returns
    -------
    dict
        ``{"month", "is_partial", "categories": {category: {stats}}}``
        where each category dict contains ``total_spent``,
        ``transaction_count``, ``avg_transaction_size``,
        ``excluded_amount`` (from annual/one-off patterns), and
        ``effective_spent`` (total minus excluded).
    """
    # Determine if the target month is the current in-progress month.
    today = date.today()
    current_month_str = today.strftime("%Y-%m")
    is_partial = (target_month == current_month_str)

    # Filter transactions belonging to target_month.
    month_txns: list[dict[str, Any]] = []
    for txn in transactions:
        date_str = txn.get("date", "")
        if isinstance(date_str, str) and len(date_str) >= 7 and date_str[:7] == target_month:
            month_txns.append(txn)

    # Group by category, netting refunds/reversals.
    categories: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "total_spent": 0.0,
            "transaction_count": 0,
            "excluded_amount": 0.0,
            "excluded_transactions": [],
        },
    )

    for txn in month_txns:
        if excluded_from_spending(txn) or txn.get('category') == DIVIDEND or txn.get('category') in CREDIT_CATEGORIES:
            continue
        if txn.get('needs_review') and txn.get('is_expense') is False:
            continue
        category = txn.get("category", "Uncategorized")
        amount = abs(float(txn.get("amount", 0.0)))
        is_expense = txn.get("is_expense", True)
        pattern = txn.get("expense_pattern", "")

        entry = categories[category]
        entry["transaction_count"] += 1

        # Net refunds/reversals: credits (is_expense=False) subtract.
        if is_expense:
            entry["total_spent"] += amount
        else:
            entry["total_spent"] -= amount

        # Track excluded patterns (annual, one-off) for overspending logic.
        if pattern in DEFAULT_CONFIG.exclude_patterns:
            if is_expense:
                entry["excluded_amount"] += amount
            entry["excluded_transactions"].append({
                "amount": amount,
                "pattern": pattern,
                "is_expense": is_expense,
            })

    # Compute derived fields.
    result_categories: dict[str, dict[str, Any]] = {}
    for cat, data in categories.items():
        total = round(data["total_spent"], 2)
        count = data["transaction_count"]
        excluded = round(data["excluded_amount"], 2)
        effective = round(max(total - excluded, 0.0), 2)
        avg_size = round(total / count, 2) if count > 0 else 0.0

        result_categories[cat] = {
            "total_spent": total,
            "transaction_count": count,
            "avg_transaction_size": avg_size,
            "excluded_amount": excluded,
            "effective_spent": effective,
        }

    return {
        "month": target_month,
        "is_partial": is_partial,
        "categories": result_categories,
    }


# ---------------------------------------------------------------------------
# 2. Baseline calculation
# ---------------------------------------------------------------------------

def compute_baseline(
    monthly_history: list[dict[str, Any]],
    category: str,
    target_month: str,
    trailing_n: int = 3,
) -> dict[str, Any]:
    """Compute a rolling baseline for *category* from the user's history.

    Parameters
    ----------
    monthly_history
        List of past monthly aggregation dicts (output of
        ``aggregate_monthly``), each having ``"month"``, ``"is_partial"``,
        and ``"categories"`` keys.
    category
        Category name to compute baseline for.
    target_month
        The month being analyzed — excluded from baseline to prevent
        self-comparison bias.
    trailing_n
        Number of trailing *complete* months to include (default 3).

    Returns
    -------
    dict
        ``{"mean", "std", "months_used", "sufficient", "low_sample"}``
    """
    # Collect completed months that precede target_month and contain data
    # for the requested category.
    eligible: list[float] = []
    for entry in monthly_history:
        m = entry.get("month", "")
        if m >= target_month:
            continue  # skip target month and anything after
        if entry.get("is_partial", False):
            continue  # skip partial months

        cat_data = entry.get("categories", {}).get(category)
        if cat_data is None:
            continue  # category not present in this month

        eligible.append(cat_data.get("effective_spent", cat_data.get("total_spent", 0.0)))

    # Sort descending by month (most recent first) and take trailing_n.
    # monthly_history entries don't need sorting here because we just
    # collected values — but we want the *most recent* trailing_n, so
    # rebuild with month keys for ordering.
    eligible_with_month: list[tuple[str, float]] = []
    for entry in monthly_history:
        m = entry.get("month", "")
        if m >= target_month or entry.get("is_partial", False):
            continue
        cat_data = entry.get("categories", {}).get(category)
        if cat_data is None:
            continue
        eligible_with_month.append(
            (m, cat_data.get("effective_spent", cat_data.get("total_spent", 0.0)))
        )

    eligible_with_month.sort(key=lambda x: x[0], reverse=True)
    selected = [v for _, v in eligible_with_month[:trailing_n]]

    if len(selected) < 2:
        return {
            "mean": selected[0] if selected else 0.0,
            "std": 0.0,
            "months_used": len(selected),
            "sufficient": False,
            "low_sample": True,
        }

    avg = mean(selected)
    std = pstdev(selected)

    return {
        "mean": round(avg, 2),
        "std": round(std, 2),
        "months_used": len(selected),
        "sufficient": True,
        "low_sample": len(selected) < trailing_n,
    }


# ---------------------------------------------------------------------------
# 3. Overspending detection
# ---------------------------------------------------------------------------

def detect_overspending(
    current_spend: float,
    baseline: dict[str, Any],
    config: SpendingAnalyzerConfig | None = None,
    budget_cap: float | None = None,
) -> dict[str, Any]:
    """Determine whether *current_spend* qualifies as overspending.

    Parameters
    ----------
    current_spend
        Effective spend for the category in the target month (after netting
        refunds and excluding annual patterns).
    baseline
        Output of ``compute_baseline()`` for this category.
    config
        Analysis configuration; uses ``DEFAULT_CONFIG`` if omitted.
    budget_cap
        Optional user-defined budget cap for this category (in currency
        units).  If set and spend exceeds it, flags regardless of historical
        pattern.

    Returns
    -------
    dict
        ``{"flagged", "severity", "percent_change", "reason", "rule_used"}``
    """
    if config is None:
        config = DEFAULT_CONFIG

    base_mean = baseline.get("mean", 0.0)
    base_std = baseline.get("std", 0.0)
    sufficient = baseline.get("sufficient", False)
    months_used = baseline.get("months_used", 0)

    # Percent change relative to baseline mean.
    if base_mean > 0:
        percent_change = round(((current_spend - base_mean) / base_mean) * 100, 1)
    else:
        # No baseline mean — can't compute meaningful percent change.
        percent_change = 0.0

    # --- Priority 1: User-defined budget cap ---
    if budget_cap is not None and budget_cap > 0 and current_spend > budget_cap:
        over_cap_pct = ((current_spend - budget_cap) / budget_cap) if budget_cap > 0 else 0
        severity = _classify_severity(over_cap_pct, config)
        return {
            "flagged": True,
            "severity": severity,
            "percent_change": percent_change,
            "reason": (
                f"Spent {format_inr(current_spend)} which exceeds your budget cap "
                f"of {format_inr(budget_cap)} by {over_cap_pct * 100:.1f}%"
            ),
            "rule_used": "budget_cap",
        }

    # If baseline is insufficient, skip statistical flagging.
    if not sufficient:
        return {
            "flagged": False,
            "severity": None,
            "percent_change": percent_change,
            "reason": "Insufficient history for comparison",
            "rule_used": "none",
        }

    # --- Priority 2: Standard deviation rule (stable σ) ---
    if months_used >= config.low_sample_cutoff and base_std > 0:
        threshold = base_mean + (config.std_dev_multiplier * base_std)
        if current_spend > threshold:
            severity = _classify_severity(
                (current_spend - base_mean) / base_mean if base_mean > 0 else 0,
                config,
            )
            return {
                "flagged": True,
                "severity": severity,
                "percent_change": percent_change,
                "reason": (
                    f"Spent {percent_change}% above your "
                    f"{months_used}-month average in this category"
                ),
                "rule_used": "std_dev",
            }

    # --- Priority 3: Percentage fallback rule (low sample / σ=0) ---
    pct_threshold_amount = base_mean * (1 + config.percentage_threshold)
    if current_spend > pct_threshold_amount and base_mean > 0:
        severity = _classify_severity(
            (current_spend - base_mean) / base_mean,
            config,
        )
        return {
            "flagged": True,
            "severity": severity,
            "percent_change": percent_change,
            "reason": (
                f"Spent {percent_change}% above your "
                f"{months_used}-month average in this category"
            ),
            "rule_used": "percentage",
        }

    # Not flagged.
    return {
        "flagged": False,
        "severity": None,
        "percent_change": percent_change,
        "reason": "Within normal range",
        "rule_used": "none",
    }


def _classify_severity(
    fraction_over: float,
    config: SpendingAnalyzerConfig,
) -> str:
    """Map fraction-over-baseline to a severity label."""
    if fraction_over >= config.severity_severe:
        return "severe"
    if fraction_over >= config.severity_moderate:
        return "moderate"
    if fraction_over >= config.severity_mild:
        return "mild"
    # Below mild threshold but still flagged (e.g., budget cap just barely exceeded).
    return "mild"


# ---------------------------------------------------------------------------
# 4. Summary payload generation
# ---------------------------------------------------------------------------

def generate_summary_payload(
    user_id: str,
    target_month: str,
    aggregation: dict[str, Any],
    baselines: dict[str, dict[str, Any]],
    flags: dict[str, dict[str, Any]],
    budget_caps: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Assemble the final structured JSON for one user-month.

    Parameters
    ----------
    user_id
        String user identifier.
    target_month
        ``"YYYY-MM"`` month being analyzed.
    aggregation
        Output of ``aggregate_monthly()``.
    baselines
        ``{category: compute_baseline_result}`` for each category.
    flags
        ``{category: detect_overspending_result}`` for each category.
    budget_caps
        Optional ``{category: cap_amount}`` for display in output.

    Returns
    -------
    dict
        The final payload matching the spec JSON structure.
    """
    if budget_caps is None:
        budget_caps = {}

    categories_out: list[dict[str, Any]] = []
    flagged_categories: list[str] = []

    agg_categories = aggregation.get("categories", {})

    for category in sorted(agg_categories.keys()):
        cat_agg = agg_categories[category]
        cat_baseline = baselines.get(category, {})
        cat_flag = flags.get(category, {})

        entry: dict[str, Any] = {
            "category": category,
            "total_spent": cat_agg["total_spent"],
            "transaction_count": cat_agg["transaction_count"],
            "avg_transaction_size": cat_agg["avg_transaction_size"],
            "baseline_avg": round(cat_baseline.get("mean", 0.0), 2),
            "baseline_std": round(cat_baseline.get("std", 0.0), 2),
            "baseline_months_used": cat_baseline.get("months_used", 0),
            "percent_change": cat_flag.get("percent_change", 0.0),
            "flagged": cat_flag.get("flagged", False),
            "severity": cat_flag.get("severity"),
            "reason": cat_flag.get("reason", ""),
            "rule_used": cat_flag.get("rule_used", "none"),
        }

        if category in budget_caps:
            entry["budget_cap"] = budget_caps[category]

        if cat_agg.get("excluded_amount", 0) > 0:
            entry["excluded_amount"] = cat_agg["excluded_amount"]
            entry["effective_spent"] = cat_agg["effective_spent"]

        categories_out.append(entry)

        if cat_flag.get("flagged", False):
            flagged_categories.append(category)

    # Build deterministic summary string.
    if flagged_categories:
        parts = []
        for cat in flagged_categories:
            cat_flag = flags[cat]
            pct = cat_flag.get("percent_change", 0)
            parts.append(f"{cat} (+{pct}%)")
        summary = f"You overspent in {', '.join(parts)} this month."
    else:
        summary = "Your spending is within normal range across all categories this month."

    return {
        "user_id": user_id,
        "month": target_month,
        "is_partial": aggregation.get("is_partial", False),
        "categories": categories_out,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Top-level orchestrator (convenience)
# ---------------------------------------------------------------------------

def analyze_spending(
    user_id: str,
    transactions: list[dict[str, Any]],
    monthly_history: list[dict[str, Any]],
    target_month: str,
    budget_caps: dict[str, float] | None = None,
    config: SpendingAnalyzerConfig | None = None,
) -> dict[str, Any]:
    """Run the full spending analysis pipeline for one user-month.

    This is a convenience orchestrator that calls aggregate → baseline →
    detect → payload in sequence.  Each sub-function remains independently
    callable for unit testing and integration flexibility.

    Parameters
    ----------
    user_id
        String user identifier.
    transactions
        All categorized transactions for the user (the function filters
        internally by target_month).
    monthly_history
        Pre-computed monthly aggregations for previous months.
    target_month
        ``"YYYY-MM"`` month to analyze.
    budget_caps
        Optional ``{category: cap_amount}`` for the user.
    config
        Analysis config; defaults to ``DEFAULT_CONFIG``.

    Returns
    -------
    dict
        The final structured summary payload.
    """
    if config is None:
        config = DEFAULT_CONFIG
    if budget_caps is None:
        budget_caps = {}

    # 1. Aggregate the target month.
    aggregation = aggregate_monthly(transactions, target_month)

    # 2. Compute baselines and detect overspending per category.
    baselines: dict[str, dict[str, Any]] = {}
    flags_map: dict[str, dict[str, Any]] = {}

    for category, cat_data in aggregation["categories"].items():
        baseline = compute_baseline(
            monthly_history, category, target_month,
            trailing_n=config.trailing_months,
        )
        baselines[category] = baseline

        # Use effective_spent (excluding annual patterns) for detection.
        effective_spend = cat_data.get("effective_spent", cat_data["total_spent"])

        flag = detect_overspending(
            current_spend=effective_spend,
            baseline=baseline,
            config=config,
            budget_cap=budget_caps.get(category),
        )
        flags_map[category] = flag

    # 3. Assemble payload.
    return generate_summary_payload(
        user_id=user_id,
        target_month=target_month,
        aggregation=aggregation,
        baselines=baselines,
        flags=flags_map,
        budget_caps=budget_caps,
    )

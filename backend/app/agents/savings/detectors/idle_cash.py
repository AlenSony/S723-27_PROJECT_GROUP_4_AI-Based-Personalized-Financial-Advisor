"""
Idle Cash Detector.

Estimates the user's average monthly balance from cumulative income and
expenses in monthly summaries.  If the estimated balance exceeds 3× the
average monthly expenses, suggests moving the excess to an FD / liquid
fund / sweep-in account.

The assumed rate is **configurable** and labelled as illustrative — it is
never presented as a guaranteed return.

Pure function — no DB or LLM calls.
"""

from __future__ import annotations

from app.utils.currency import format_inr

import logging
from typing import Any

from app.agents.savings.config import SavingsConfig, DEFAULT_CONFIG
from app.agents.savings.models import Opportunity

logger = logging.getLogger(__name__)


def detect_idle_cash(
    monthly_summaries: list[dict[str, Any]],
    config: SavingsConfig | None = None,
) -> list[Opportunity]:
    """Detect idle cash that could earn returns elsewhere.

    Parameters
    ----------
    monthly_summaries
        User's monthly summary documents (from ``monthly_summaries``
        collection).  Each should contain ``total_income``,
        ``total_essential``, ``total_discretionary``, ``total_savings``,
        ``total_recurring_obligation``, ``total_social_transfer``,
        ``total_unclassified``, ``total_unclassified_cash``, ``net``,
        ``month``, and ``is_partial_month``.
    config
        Tunable thresholds.

    Returns
    -------
    list[Opportunity]
        At most one opportunity (idle cash is a user-level signal, not
        per-category).
    """
    if config is None:
        config = DEFAULT_CONFIG
    cfg = config.idle_cash

    if not monthly_summaries:
        return []

    # ── 1. Use only complete months ───────────────────────────────────────
    complete = [
        s for s in monthly_summaries
        if not s.get("is_partial_month", False)
    ]
    if len(complete) < 2:
        return []

    # ── 2. Compute average monthly expenses and income ────────────────────
    def _total_expenses(s: dict) -> float:
        return (
            float(s.get("total_essential", 0))
            + float(s.get("total_discretionary", 0))
            + float(s.get("total_recurring_obligation", 0))
            + float(s.get("total_social_transfer", 0))
            + float(s.get("total_unclassified_cash", 0))
            + float(s.get("total_unclassified", 0))
        )

    monthly_expenses = [_total_expenses(s) for s in complete]
    monthly_incomes = [float(s.get("total_income", 0)) for s in complete]

    avg_expense = sum(monthly_expenses) / len(monthly_expenses)
    if avg_expense <= 0:
        return []

    # ── 3. Estimate cumulative balance ────────────────────────────────────
    # Approximate: running sum of (income − expenses) across all complete
    # months gives an estimated ending balance trajectory.
    # The "average balance" is the mean of the monthly net surpluses
    # accumulated over time.
    cumulative = 0.0
    cumulative_values: list[float] = []
    for inc, exp in zip(monthly_incomes, monthly_expenses):
        cumulative += inc - exp
        cumulative_values.append(cumulative)

    if not cumulative_values:
        return []

    avg_balance = sum(cumulative_values) / len(cumulative_values)

    # ── 4. Check threshold ────────────────────────────────────────────────
    if avg_balance < cfg.balance_multiple * avg_expense:
        return []

    excess = avg_balance - avg_expense  # keep 1× expenses as buffer
    if excess <= 0:
        return []

    annual_gain = excess * (cfg.assumed_fd_rate_annual_pct / 100.0)
    monthly_gain = round(annual_gain / 12.0, 2)

    opp = Opportunity(
        type="idle_cash",
        category="Cash Management",
        title=f"~{format_inr(excess, include_decimals=False)} sitting idle could earn {format_inr(monthly_gain, include_decimals=False)}/mo",
        monthly_saving=monthly_gain,
        confidence=0.60,
        ease=0.6,
        evidence=[],  # no single transaction
        action=(
            f"Move ≈{format_inr(excess, include_decimals=False)} excess to an FD, liquid fund, or sweep-in "
            f"account ({cfg.rate_label}: {cfg.assumed_fd_rate_annual_pct}% p.a.)"
        ),
        meta={
            "estimated_avg_balance": round(avg_balance, 2),
            "avg_monthly_expense": round(avg_expense, 2),
            "excess": round(excess, 2),
            "assumed_rate_pct": cfg.assumed_fd_rate_annual_pct,
            "rate_label": cfg.rate_label,
            "months_analysed": len(complete),
        },
    )

    return [opp]

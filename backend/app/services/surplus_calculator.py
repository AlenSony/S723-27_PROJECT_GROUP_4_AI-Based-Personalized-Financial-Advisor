"""
Investable Surplus Calculator — deterministic, pure-function module.

Computes the maximum monthly investable surplus from a user's
financial profile, applying safety constraints:

  1. Emergency Reserve Rule: If accumulated savings < EMERGENCY_FUND_THRESHOLD_MONTHS
     months of essential expenses, investable surplus is zero (build the
     emergency fund first).
  2. Discretionary Floor: A minimum discretionary spending allowance
     is preserved (configurable, default 10% of income).
  3. Existing Savings Deduction: Already-committed monthly savings
     (detected from the Savings bucket) are not double-counted.

Inputs come exclusively from the monthly_summaries collection.
This module never accesses external APIs or the LLM.

Design constraints:
  - All computations are deterministic and independently testable.
  - Returns structured evidence so callers can explain results.
  - Never assumes unavailable data — returns ``sufficient_data=False``
    when the minimum data threshold is not met.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.agents.loan_based_recommendation_agent.loan_affordability import (
    MIN_COMPLETE_MONTHS,
)

logger = logging.getLogger(__name__)

# ── Named threshold constants ────────────────────────────────────────────────

EMERGENCY_FUND_THRESHOLD_MONTHS: float = 3.0
"""Minimum number of months of essential expenses that must be covered by
accumulated savings before any surplus is allocated to investing.

Rationale: Standard financial planning recommends 3–6 months.  We use the
lower bound (3) so that users aren't blocked longer than necessary, while
still enforcing a meaningful safety net."""

DISCRETIONARY_FLOOR_RATIO: float = 0.10
"""Fraction of reliable monthly income reserved for discretionary spending.
The surplus calculator will not recommend investing this portion.

Rationale: A zero-discretionary budget is unsustainable and would lead to
plan abandonment.  10% provides a reasonable minimum lifestyle buffer."""


# ── Internal helpers ─────────────────────────────────────────────────────────

def _average_complete_months(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Filter to non-partial months and average each financial bucket.

    Parameters
    ----------
    summaries : list[dict]
        Monthly summary documents from MongoDB.  Each must have at least
        ``is_partial_month``, ``total_income``, ``total_essential``,
        ``total_discretionary``, ``total_recurring_obligation``,
        ``total_savings``, ``total_social_transfer``.

    Returns
    -------
    dict
        ``{"n_months": int, "avg_income": float, "avg_essential": float,
        "avg_discretionary": float, "avg_obligation": float,
        "avg_savings": float, "avg_social_transfer": float,
        "total_savings_cumulative": float}``
    """
    complete = [s for s in summaries if not s.get("is_partial_month", False)]
    n = len(complete)

    if n == 0:
        return {
            "n_months": 0,
            "avg_income": 0.0,
            "avg_essential": 0.0,
            "avg_discretionary": 0.0,
            "avg_obligation": 0.0,
            "avg_savings": 0.0,
            "avg_social_transfer": 0.0,
            "total_savings_cumulative": 0.0,
        }

    avg_income = sum(float(s.get("total_income", 0.0)) - float(s.get("variable_income") or 0)
                     for s in complete) / n
    avg_essential = sum(float(s.get("total_essential", 0.0)) for s in complete) / n
    avg_discretionary = sum(float(s.get("total_discretionary", 0.0)) for s in complete) / n
    avg_obligation = sum(float(s.get("total_recurring_obligation", 0.0)) for s in complete) / n
    avg_savings = sum(float(s.get("total_savings", 0.0)) for s in complete) / n
    avg_social_transfer = sum(float(s.get("total_social_transfer", 0.0)) for s in complete) / n

    # Cumulative savings across all complete months (proxy for emergency fund)
    total_savings_cumulative = sum(float(s.get("total_savings", 0.0)) for s in complete)

    return {
        "n_months": n,
        "avg_income": round(avg_income, 2),
        "avg_essential": round(avg_essential, 2),
        "avg_discretionary": round(avg_discretionary, 2),
        "avg_obligation": round(avg_obligation, 2),
        "avg_savings": round(avg_savings, 2),
        "avg_social_transfer": round(avg_social_transfer, 2),
        "total_savings_cumulative": round(total_savings_cumulative, 2),
    }


def _compute_emergency_coverage(
    total_savings: float,
    avg_essential: float,
) -> Optional[float]:
    """Return months of essential expenses covered by accumulated savings.

    Returns None when ``avg_essential`` is zero or negative (cannot compute).
    """
    if avg_essential <= 0:
        return None
    return round(total_savings / avg_essential, 2)


# ── Public API ───────────────────────────────────────────────────────────────

def compute_investable_surplus(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute the maximum monthly investable surplus.

    Pipeline:
      1. Average each financial bucket across complete (non-partial) months.
      2. Check data sufficiency (≥ MIN_COMPLETE_MONTHS complete months).
      3. Compute emergency fund coverage.
      4. If emergency fund < EMERGENCY_FUND_THRESHOLD_MONTHS → surplus = 0.
      5. Otherwise: surplus = income − essential − obligation − discretionary_floor − existing_savings.
      6. Clamp surplus at zero (never negative).

    Parameters
    ----------
    summaries : list[dict]
        Monthly summary documents from MongoDB.

    Returns
    -------
    dict
        {
            "monthly_surplus": float,
            "emergency_fund_status": str,
            "emergency_months_covered": float | None,
            "constraints_applied": list[str],
            "sufficient_data": bool,
            "evidence": dict,
        }

    ``emergency_fund_status`` is one of:
      - ``"adequate"`` — ≥ threshold months covered
      - ``"inadequate"`` — < threshold months covered (surplus zeroed)
      - ``"unknown"`` — cannot compute (no essential expense data)
    """
    averages = _average_complete_months(summaries)
    n_months = averages["n_months"]

    constraints: List[str] = []
    evidence: Dict[str, Any] = dict(averages)

    # ── Data sufficiency check ───────────────────────────────────────────
    if n_months < MIN_COMPLETE_MONTHS:
        constraints.append(
            f"Insufficient data: only {n_months} complete month(s) available "
            f"(minimum {MIN_COMPLETE_MONTHS} required)."
        )
        return {
            "monthly_surplus": 0.0,
            "emergency_fund_status": "unknown",
            "emergency_months_covered": None,
            "constraints_applied": constraints,
            "sufficient_data": False,
            "evidence": evidence,
        }

    avg_income = averages["avg_income"]
    avg_essential = averages["avg_essential"]
    avg_obligation = averages["avg_obligation"]
    avg_savings = averages["avg_savings"]
    total_savings_cumulative = averages["total_savings_cumulative"]

    # ── Zero-income guard ────────────────────────────────────────────────
    if avg_income <= 0:
        constraints.append("Average monthly income is zero or negative.")
        return {
            "monthly_surplus": 0.0,
            "emergency_fund_status": "unknown",
            "emergency_months_covered": None,
            "constraints_applied": constraints,
            "sufficient_data": True,
            "evidence": evidence,
        }

    # ── Emergency fund check ─────────────────────────────────────────────
    emergency_months = _compute_emergency_coverage(
        total_savings_cumulative, avg_essential
    )
    evidence["emergency_months_covered"] = emergency_months

    if emergency_months is None:
        emergency_status = "unknown"
        constraints.append(
            "Emergency fund coverage cannot be estimated "
            "(no essential expense data available)."
        )
    elif emergency_months < EMERGENCY_FUND_THRESHOLD_MONTHS:
        emergency_status = "inadequate"
        constraints.append(
            f"Emergency fund covers only {emergency_months:.1f} month(s) of "
            f"essential expenses (minimum {EMERGENCY_FUND_THRESHOLD_MONTHS:.0f} "
            f"months required). Priority: build emergency reserves before investing."
        )
    else:
        emergency_status = "adequate"

    # ── Surplus computation ──────────────────────────────────────────────
    if emergency_status == "inadequate":
        # Do not recommend investing until emergency fund is adequate
        return {
            "monthly_surplus": 0.0,
            "emergency_fund_status": emergency_status,
            "emergency_months_covered": emergency_months,
            "constraints_applied": constraints,
            "sufficient_data": True,
            "evidence": evidence,
        }

    # Discretionary floor: protect minimum lifestyle spending
    discretionary_floor = round(avg_income * DISCRETIONARY_FLOOR_RATIO, 2)
    evidence["discretionary_floor"] = discretionary_floor

    # Raw surplus = income − committed expenses − discretionary floor
    raw_surplus = (
        avg_income
        - avg_essential
        - avg_obligation
        - discretionary_floor
    )
    evidence["raw_surplus_before_savings_deduction"] = round(raw_surplus, 2)

    # Deduct existing savings outflows (already being invested/saved)
    net_surplus = raw_surplus - avg_savings
    evidence["existing_monthly_savings"] = avg_savings

    if net_surplus < 0:
        constraints.append(
            "Current committed expenses, discretionary floor, and existing "
            "savings outflows exceed income. No additional surplus available."
        )
        net_surplus = 0.0

    monthly_surplus = round(max(net_surplus, 0.0), 2)

    if monthly_surplus > 0:
        constraints.append(
            f"Discretionary floor of {DISCRETIONARY_FLOOR_RATIO * 100:.0f}% "
            f"of income (₹{discretionary_floor:,.0f}) preserved."
        )

    return {
        "monthly_surplus": monthly_surplus,
        "emergency_fund_status": emergency_status,
        "emergency_months_covered": emergency_months,
        "constraints_applied": constraints,
        "sufficient_data": True,
        "evidence": evidence,
    }

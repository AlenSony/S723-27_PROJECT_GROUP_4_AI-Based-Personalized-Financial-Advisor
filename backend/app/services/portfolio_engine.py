"""
Portfolio Construction Engine — deterministic allocation calculator.

Produces a risk-and-regime-aware percentage allocation across asset-class
buckets, then maps those percentages to absolute monthly investment amounts
using the investable surplus.

Allocation pipeline:
  1. Look up base allocation weights from the user's risk category.
  2. Apply additive regime modifiers from the market regime classifier.
  3. Clamp each weight to [0, 100], then re-normalise so weights sum to 100%.
  4. Multiply each weight by the monthly surplus to get absolute amounts.

All allocation decisions are table-driven.  The LLM never participates in
allocation computations.

Design constraints:
  - Weights always sum to exactly 100.0% (within floating-point tolerance).
  - No weight can be negative after clamping and re-normalisation.
  - Unknown risk categories default to "Moderate".
  - Unknown regimes default to "Uncertain" (zero modifier).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from app.services.market_regime import get_regime_investment_modifier

logger = logging.getLogger(__name__)


# ── Base allocation table ────────────────────────────────────────────────────
# Maps risk_category → {asset_class: weight_%}
# Weights must sum to 100.0 for each category.

BASE_ALLOCATIONS: Dict[str, Dict[str, float]] = {
    "Conservative": {
        "Large-Cap Equity": 25.0,
        "Mid/Small-Cap Equity": 5.0,
        "Debt/Fixed Income": 60.0,
        "Gold/Commodity": 10.0,
    },
    "Moderate": {
        "Large-Cap Equity": 40.0,
        "Mid/Small-Cap Equity": 15.0,
        "Debt/Fixed Income": 35.0,
        "Gold/Commodity": 10.0,
    },
    "Aggressive": {
        "Large-Cap Equity": 50.0,
        "Mid/Small-Cap Equity": 25.0,
        "Debt/Fixed Income": 15.0,
        "Gold/Commodity": 10.0,
    },
}

# Asset class descriptions for user-facing output
ASSET_CLASS_DESCRIPTIONS: Dict[str, str] = {
    "Large-Cap Equity": (
        "Well-established companies with large market capitalisation. "
        "Generally lower volatility within equity, suitable for core holdings."
    ),
    "Mid/Small-Cap Equity": (
        "Growth-oriented companies with higher potential returns and higher "
        "volatility. Requires a longer investment horizon."
    ),
    "Debt/Fixed Income": (
        "Fixed-income instruments such as government bonds, corporate bonds, "
        "and fixed deposits. Provides capital preservation and steady income."
    ),
    "Gold/Commodity": (
        "Gold and commodity exposure for portfolio diversification and "
        "inflation hedging. Acts as a defensive allocation."
    ),
}


# ── Internal helpers ─────────────────────────────────────────────────────────

def _normalize_to_100(weights: Dict[str, float]) -> Dict[str, float]:
    """Re-normalise weights so they sum to exactly 100.0%.

    If all weights are zero (degenerate case), returns equal distribution.
    """
    total = sum(weights.values())
    if total <= 0:
        n = len(weights)
        if n == 0:
            return {}
        equal = round(100.0 / n, 2)
        result = {k: equal for k in weights}
        # Fix rounding to ensure exact 100.0
        diff = 100.0 - sum(result.values())
        if result:
            first_key = next(iter(result))
            result[first_key] = round(result[first_key] + diff, 2)
        return result

    result = {k: round(v / total * 100.0, 2) for k, v in weights.items()}
    # Fix rounding error on last item
    diff = 100.0 - sum(result.values())
    if result:
        last_key = list(result.keys())[-1]
        result[last_key] = round(result[last_key] + diff, 2)
    return result


def _apply_regime_modifier(
    base: Dict[str, float],
    regime: str,
    regime_confidence: Optional[str | float] = None,
) -> Dict[str, float]:
    """Apply additive regime shifts (optionally scaled by confidence),
    clamp to [0, 100], and re-normalise.
    """
    modifiers = get_regime_investment_modifier(regime, confidence=regime_confidence)

    adjusted: Dict[str, float] = {}
    for asset_class, weight in base.items():
        shift = modifiers.get(asset_class, 0.0)
        adjusted[asset_class] = max(0.0, weight + shift)

    return _normalize_to_100(adjusted)


# ── Public API ───────────────────────────────────────────────────────────────

def compute_allocation(
    risk_category: str,
    regime: str,
    monthly_surplus: float,
    emergency_fund_status: str,
    regime_confidence: Optional[str | float] = None,
) -> Dict[str, Any]:
    """Compute a risk-and-regime-aware portfolio allocation.

    Parameters
    ----------
    risk_category : str
        User's final risk category: "Conservative", "Moderate", or "Aggressive".
        Unknown values default to "Moderate".
    regime : str
        Current market regime from the regime classifier.
        Unknown values default to "Uncertain".
    monthly_surplus : float
        Investable monthly surplus from the surplus calculator.
    emergency_fund_status : str
        Emergency fund status: "adequate", "inadequate", or "unknown".

    Returns
    -------
    dict
        {
            "allocations": list[dict],    # Per-bucket breakdown
            "total_monthly": float,       # = monthly_surplus
            "regime_used": str,
            "risk_category_used": str,
            "constraints": list[str],     # Notes about adjustments applied
        }

    Each allocation dict:
        {
            "asset_class": str,
            "weight_pct": float,
            "monthly_amount": float,
            "rationale": str,
        }
    """
    constraints: List[str] = []

    # Resolve risk category
    if risk_category not in BASE_ALLOCATIONS:
        constraints.append(
            f"Risk category '{risk_category}' not recognised; "
            "defaulting to 'Moderate'."
        )
        risk_category = "Moderate"

    # Resolve regime
    if regime not in ("Bull", "Bear", "Sideways", "Volatile", "Uncertain"):
        constraints.append(
            f"Market regime '{regime}' not recognised; "
            "defaulting to 'Uncertain'."
        )
        regime = "Uncertain"

    # Emergency fund constraint
    if emergency_fund_status == "inadequate":
        constraints.append(
            "Emergency fund is below the minimum threshold. "
            "All surplus should be directed to building emergency reserves "
            "before investing."
        )
        # Still compute allocation for display, but amounts will be 0
        monthly_surplus = 0.0

    # Get base allocation and apply regime modifier (scaled by confidence when provided)
    base = dict(BASE_ALLOCATIONS[risk_category])
    adjusted = _apply_regime_modifier(base, regime, regime_confidence=regime_confidence)

    if regime != "Uncertain" and regime != "Sideways":
        constraints.append(
            f"Allocation adjusted for '{regime}' market regime."
        )

    # Build allocation list
    allocations: List[Dict[str, Any]] = []
    for asset_class in BASE_ALLOCATIONS[risk_category]:
        weight = adjusted.get(asset_class, 0.0)
        amount = round(monthly_surplus * weight / 100.0, 2)

        base_weight = BASE_ALLOCATIONS[risk_category][asset_class]
        shift = weight - base_weight

        if abs(shift) > 0.01:
            rationale = (
                f"Base allocation {base_weight:.0f}%, adjusted to {weight:.1f}% "
                f"due to {regime} market conditions "
                f"({'+' if shift > 0 else ''}{shift:.1f}pp shift)."
            )
        else:
            rationale = (
                f"Base allocation {weight:.1f}% for a {risk_category} "
                f"risk profile."
            )

        allocations.append({
            "asset_class": asset_class,
            "weight_pct": weight,
            "monthly_amount": amount,
            "rationale": rationale,
            "description": ASSET_CLASS_DESCRIPTIONS.get(asset_class, ""),
        })

    return {
        "allocations": allocations,
        "total_monthly": round(monthly_surplus, 2),
        "regime_used": regime,
        "risk_category_used": risk_category,
        "constraints": constraints,
    }

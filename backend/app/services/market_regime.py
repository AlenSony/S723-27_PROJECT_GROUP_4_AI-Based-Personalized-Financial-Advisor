"""
Market Regime Classifier — deterministic, rule-based.

Classifies the current market environment using the benchmark index's
technical indicators.  All rules are fixed, named, and auditable.

Regime definitions:
  - Bull:      Above SMA-200 AND RSI > 40 AND 3M return > 0
  - Bear:      Below SMA-200 AND RSI < 60 AND 3M return < 0
  - Sideways:  Within ±3% of SMA-200 AND volatility < 15%
  - Volatile:  30d annualised volatility ≥ 25% (overrides other conditions)
  - Uncertain: None of the above clearly met

This module re-uses the existing ``technical_analysis.py`` functions —
it does NOT duplicate any indicator computation.

Design constraints:
  - Purely deterministic: same price series always produces the same regime.
  - Never consults an LLM or ML model.
  - Returns structured evidence for transparency and testability.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.services.technical_analysis import compute_all_indicators

logger = logging.getLogger(__name__)

# ── Named threshold constants ────────────────────────────────────────────────

VOLATILITY_THRESHOLD_HIGH: float = 0.25
"""30d annualised volatility ≥ 25% triggers the 'Volatile' regime.
This overrides all other regime rules because elevated volatility
fundamentally changes how allocations should be positioned."""

VOLATILITY_THRESHOLD_SIDEWAYS: float = 0.15
"""30d annualised volatility < 15% is one condition for the 'Sideways' regime.
In combination with price near SMA-200, it indicates range-bound trading."""

SIDEWAYS_SMA_BAND_PCT: float = 0.03
"""±3% band around SMA-200 for 'Sideways' classification.
If the current price is within this band AND volatility is low,
the market is considered range-bound."""

RSI_BULL_FLOOR: float = 40.0
"""RSI must be above this level for a 'Bull' regime classification.
Below 40 with other bullish indicators suggests conflicting signals."""

RSI_BEAR_CEILING: float = 60.0
"""RSI must be below this level for a 'Bear' regime classification.
Above 60 with other bearish indicators suggests conflicting signals."""

REGIME_LABELS: List[str] = ["Bull", "Bear", "Sideways", "Volatile", "Uncertain"]
"""Complete set of regime labels.  No other values are valid."""


# ── Regime allocation modifiers ──────────────────────────────────────────────
# Additive percentage-point shifts applied to base allocation weights.
# Each dict maps asset-class bucket name → percentage-point shift.

REGIME_MODIFIERS: Dict[str, Dict[str, float]] = {
    "Bull": {
        "Large-Cap Equity": +5.0,
        "Mid/Small-Cap Equity": +5.0,
        "Debt/Fixed Income": -10.0,
        "Gold/Commodity": 0.0,
    },
    "Bear": {
        "Large-Cap Equity": -10.0,
        "Mid/Small-Cap Equity": -10.0,
        "Debt/Fixed Income": +15.0,
        "Gold/Commodity": +5.0,
    },
    "Volatile": {
        "Large-Cap Equity": -5.0,
        "Mid/Small-Cap Equity": -10.0,
        "Debt/Fixed Income": +10.0,
        "Gold/Commodity": +5.0,
    },
    "Sideways": {
        "Large-Cap Equity": 0.0,
        "Mid/Small-Cap Equity": 0.0,
        "Debt/Fixed Income": 0.0,
        "Gold/Commodity": 0.0,
    },
    "Uncertain": {
        "Large-Cap Equity": 0.0,
        "Mid/Small-Cap Equity": -5.0,
        "Debt/Fixed Income": +5.0,
        "Gold/Commodity": 0.0,
    },
}


# ── Public API ───────────────────────────────────────────────────────────────

def classify_market_regime(closes: List[float]) -> Dict[str, Any]:
    """Classify the current market regime from benchmark closing prices.

    Parameters
    ----------
    closes : list[float]
        Chronologically sorted closing prices for the benchmark index.
        Typically 1 year of daily closes (≈252 observations).

    Returns
    -------
    dict
        {
            "regime": str,          # One of REGIME_LABELS
            "confidence": str,      # "high" | "moderate" | "none"
            "indicators_used": {    # Raw indicator values for transparency
                "sma_200": float | None,
                "rsi_14": float | None,
                "price_change_3m_pct": float | None,
                "volatility_30d": float | None,
                "current_price": float | None,
                "sma_200_distance_pct": float | None,
            },
            "description": str,     # Deterministic human-readable explanation
        }
    """
    if not closes or len(closes) < 2:
        return {
            "regime": "Uncertain",
            "confidence": "none",
            "indicators_used": {
                "sma_200": None,
                "rsi_14": None,
                "price_change_3m_pct": None,
                "volatility_30d": None,
                "current_price": None,
                "sma_200_distance_pct": None,
            },
            "description": "Insufficient price data to classify market regime.",
        }

    # Compute indicators using the existing technical analysis module
    indicators = compute_all_indicators(closes)

    sma_200 = indicators.get("sma_200")
    rsi_14 = indicators.get("rsi_14")
    return_3m = indicators.get("price_change_3m_pct")
    volatility = indicators.get("volatility_30d_annualised")
    current_price = closes[-1] if closes else None

    # Distance from SMA-200 as a percentage
    sma_200_distance_pct: Optional[float] = None
    if sma_200 is not None and sma_200 > 0 and current_price is not None:
        sma_200_distance_pct = round(
            (current_price - sma_200) / sma_200, 4
        )

    indicators_used = {
        "sma_200": sma_200,
        "rsi_14": rsi_14,
        "price_change_3m_pct": return_3m,
        "volatility_30d": volatility,
        "current_price": current_price,
        "sma_200_distance_pct": sma_200_distance_pct,
    }

    # ── Rule evaluation (order matters: Volatile overrides) ──────────────

    # 1. Volatile check (highest priority override)
    if volatility is not None and volatility >= VOLATILITY_THRESHOLD_HIGH:
        return {
            "regime": "Volatile",
            "confidence": "high",
            "indicators_used": indicators_used,
            "description": (
                f"Market volatility is elevated at "
                f"{volatility * 100:.1f}% annualised "
                f"(threshold: {VOLATILITY_THRESHOLD_HIGH * 100:.0f}%). "
                "Defensive positioning recommended."
            ),
        }

    # 2. Sideways check
    if (
        sma_200_distance_pct is not None
        and abs(sma_200_distance_pct) <= SIDEWAYS_SMA_BAND_PCT
        and volatility is not None
        and volatility < VOLATILITY_THRESHOLD_SIDEWAYS
    ):
        return {
            "regime": "Sideways",
            "confidence": "moderate",
            "indicators_used": indicators_used,
            "description": (
                f"Price is within ±{SIDEWAYS_SMA_BAND_PCT * 100:.0f}% of "
                f"the 200-day average with low volatility "
                f"({volatility * 100:.1f}%). Market appears range-bound."
            ),
        }

    # 3. Bull check
    above_sma_200 = indicators.get("above_sma_200")
    if (
        above_sma_200 is True
        and rsi_14 is not None
        and rsi_14 > RSI_BULL_FLOOR
        and return_3m is not None
        and return_3m > 0
    ):
        return {
            "regime": "Bull",
            "confidence": "high" if return_3m > 5 else "moderate",
            "indicators_used": indicators_used,
            "description": (
                f"Price is above the 200-day average, RSI is {rsi_14:.1f} "
                f"(above {RSI_BULL_FLOOR:.0f}), and 3-month return is "
                f"+{return_3m:.1f}%. Conditions favour a bullish stance."
            ),
        }

    # 4. Bear check
    if (
        above_sma_200 is False
        and rsi_14 is not None
        and rsi_14 < RSI_BEAR_CEILING
        and return_3m is not None
        and return_3m < 0
    ):
        return {
            "regime": "Bear",
            "confidence": "high" if return_3m < -5 else "moderate",
            "indicators_used": indicators_used,
            "description": (
                f"Price is below the 200-day average, RSI is {rsi_14:.1f} "
                f"(below {RSI_BEAR_CEILING:.0f}), and 3-month return is "
                f"{return_3m:.1f}%. Conditions suggest a bearish stance."
            ),
        }

    # 5. Uncertain (fallback)
    return {
        "regime": "Uncertain",
        "confidence": "none",
        "indicators_used": indicators_used,
        "description": (
            "Market indicators are giving mixed signals. "
            "No clear bull, bear, sideways, or volatile regime detected."
        ),
    }


def get_regime_investment_modifier(regime: str) -> Dict[str, float]:
    """Return allocation modifiers for the given market regime.

    Parameters
    ----------
    regime : str
        One of ``REGIME_LABELS``.

    Returns
    -------
    dict[str, float]
        Asset-class bucket name → percentage-point shift.
        Unknown regimes are treated as "Uncertain".
    """
    return dict(REGIME_MODIFIERS.get(regime, REGIME_MODIFIERS["Uncertain"]))

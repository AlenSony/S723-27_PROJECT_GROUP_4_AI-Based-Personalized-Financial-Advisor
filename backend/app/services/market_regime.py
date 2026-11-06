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

VIX_VOLATILE_THRESHOLD: float = 22.0
"""India VIX >= 22 triggers or reinforces 'Volatile' regime."""

VIX_CALM_CEILING: float = 15.0
"""India VIX < 15 supports low-volatility 'Bull' or 'Sideways' conditions."""

DRAWDOWN_BEAR_THRESHOLD_PCT: float = -12.0
"""Drawdown from 52-week high worse than -12% reinforces bearish regime."""

BREADTH_BULL_THRESHOLD_PCT: float = 55.0
"""At least 55% of universe above 200-day SMA supports bullish breadth."""

BREADTH_BEAR_THRESHOLD_PCT: float = 40.0
"""Fewer than 40% of universe above 200-day SMA indicates weak breadth."""

HYSTERESIS_CONFIRMATIONS: int = 3
"""Number of consecutive evaluations required to switch regime unless margin is large."""

HYSTERESIS_SCORE_MARGIN: float = 0.65
"""Absolute regime_score threshold that overrides hysteresis immediately."""

REGIME_LABELS: List[str] = ["Bull", "Bear", "Sideways", "Volatile", "Uncertain"]
"""Complete set of regime labels.  No other values are valid."""

CONFIDENCE_SCALE: Dict[str, float] = {
    "high": 1.0,
    "moderate": 0.65,
    "none": 0.0,
}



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

def classify_market_regime(
    closes: List[float],
    india_vix: Optional[float] = None,
    breadth_above_sma200_pct: Optional[float] = None,
    previous_regime: Optional[str] = None,
    consecutive_eval_count: int = 0,
) -> Dict[str, Any]:
    """Classify the current market regime (v2) from benchmark closing prices
    plus optional India VIX, universe breadth, and hysteresis state.

    Backward compatible with v1 callers that pass only ``closes``.
    """
    if not closes or len(closes) < 2:
        return {
            "regime": "Uncertain",
            "confidence": "none",
            "confidence_score": 0.0,
            "regime_score": 0.0,
            "hysteresis_applied": False,
            "consecutive_eval_count": 0,
            "indicators_used": {
                "sma_50": None,
                "sma_200": None,
                "sma_50_above_sma_200": None,
                "rsi_14": None,
                "price_change_3m_pct": None,
                "volatility_30d": None,
                "current_price": None,
                "sma_200_distance_pct": None,
                "drawdown_52w_pct": None,
                "india_vix": india_vix,
                "breadth_above_sma200_pct": breadth_above_sma200_pct,
            },
            "description": "Insufficient price data to classify market regime.",
        }

    indicators = compute_all_indicators(closes)

    sma_50 = indicators.get("sma_50")
    sma_200 = indicators.get("sma_200")
    rsi_14 = indicators.get("rsi_14")
    return_3m = indicators.get("price_change_3m_pct")
    volatility = indicators.get("volatility_30d_annualised")
    drawdown_52w_pct = indicators.get("drawdown_52w_pct")
    current_price = closes[-1] if closes else None

    if drawdown_52w_pct is None and current_price is not None:
        window_52w = closes[-252:] if len(closes) >= 252 else closes
        high_52w = max(window_52w) if window_52w else None
        if high_52w and high_52w > 0:
            drawdown_52w_pct = round((current_price - high_52w) / high_52w * 100.0, 2)

    sma_200_distance_pct: Optional[float] = None
    if sma_200 is not None and sma_200 > 0 and current_price is not None:
        sma_200_distance_pct = round((current_price - sma_200) / sma_200, 4)

    sma_50_above_200: Optional[bool] = None
    if sma_50 is not None and sma_200 is not None:
        sma_50_above_200 = sma_50 > sma_200

    indicators_used = {
        "sma_50": sma_50,
        "sma_200": sma_200,
        "sma_50_above_sma_200": sma_50_above_200,
        "rsi_14": rsi_14,
        "price_change_3m_pct": return_3m,
        "volatility_30d": volatility,
        "current_price": current_price,
        "sma_200_distance_pct": sma_200_distance_pct,
        "drawdown_52w_pct": drawdown_52w_pct,
        "india_vix": india_vix,
        "breadth_above_sma200_pct": breadth_above_sma200_pct,
    }

    # Compute continuous directional regime_score in [-1.0, +1.0]
    score_terms: List[float] = []
    above_sma_200 = indicators.get("above_sma_200")
    if above_sma_200 is True:
        score_terms.append(0.35)
    elif above_sma_200 is False:
        score_terms.append(-0.35)

    if sma_50_above_200 is True:
        score_terms.append(0.15)
    elif sma_50_above_200 is False:
        score_terms.append(-0.15)

    if return_3m is not None:
        score_terms.append(max(-0.25, min(0.25, return_3m / 40.0)))

    if drawdown_52w_pct is not None:
        if drawdown_52w_pct <= DRAWDOWN_BEAR_THRESHOLD_PCT:
            score_terms.append(-0.15)
        elif drawdown_52w_pct >= -5.0:
            score_terms.append(0.10)

    if breadth_above_sma200_pct is not None:
        if breadth_above_sma200_pct >= BREADTH_BULL_THRESHOLD_PCT:
            score_terms.append(0.15)
        elif breadth_above_sma200_pct <= BREADTH_BEAR_THRESHOLD_PCT:
            score_terms.append(-0.15)

    regime_score = round(max(-1.0, min(1.0, sum(score_terms))), 3)

    # ── Candidate regime evaluation (Volatile overrides) ─────────────────
    candidate_regime = "Uncertain"
    confidence = "none"
    confidence_score = 0.0
    description = (
        "Market indicators are giving mixed signals. "
        "No clear bull, bear, sideways, or volatile regime detected."
    )

    vix_volatile = india_vix is not None and india_vix >= VIX_VOLATILE_THRESHOLD
    vol_volatile = volatility is not None and volatility >= VOLATILITY_THRESHOLD_HIGH

    if vol_volatile or vix_volatile:
        candidate_regime = "Volatile"
        confidence = "high"
        confidence_score = 0.90
        parts = []
        if vol_volatile and volatility is not None:
            parts.append(
                f"30D volatility is elevated at {volatility * 100:.1f}% annualised "
                f"(threshold: {VOLATILITY_THRESHOLD_HIGH * 100:.0f}%)"
            )
        if vix_volatile and india_vix is not None:
            parts.append(f"India VIX is elevated at {india_vix:.1f} (threshold: {VIX_VOLATILE_THRESHOLD:.0f})")
        description = f"Market volatility is elevated ({'; '.join(parts)}). Defensive positioning recommended."

    elif (
        sma_200_distance_pct is not None
        and abs(sma_200_distance_pct) <= SIDEWAYS_SMA_BAND_PCT
        and volatility is not None
        and volatility < VOLATILITY_THRESHOLD_SIDEWAYS
    ):
        candidate_regime = "Sideways"
        confidence = "moderate"
        confidence_score = 0.65
        description = (
            f"Price is within ±{SIDEWAYS_SMA_BAND_PCT * 100:.0f}% of "
            f"the 200-day average with low volatility "
            f"({volatility * 100:.1f}%). Market appears range-bound."
        )

    elif (
        above_sma_200 is True
        and rsi_14 is not None
        and rsi_14 > RSI_BULL_FLOOR
        and return_3m is not None
        and return_3m > 0
    ):
        candidate_regime = "Bull"
        strong_confirmations = (
            return_3m > 5
            and (sma_50_above_200 is not False)
            and (breadth_above_sma200_pct is None or breadth_above_sma200_pct >= 50.0)
        )
        confidence = "high" if strong_confirmations else "moderate"
        confidence_score = 0.90 if confidence == "high" else 0.65
        extra = []
        if sma_50_above_200 is True:
            extra.append("SMA-50 is above SMA-200")
        if breadth_above_sma200_pct is not None:
            extra.append(f"{breadth_above_sma200_pct:.0f}% of universe is above SMA-200")
        extra_str = f" ({', '.join(extra)})" if extra else ""
        description = (
            f"Price is above the 200-day average, RSI is {rsi_14:.1f} "
            f"(above {RSI_BULL_FLOOR:.0f}), and 3-month return is "
            f"+{return_3m:.1f}%{extra_str}. Conditions favour a bullish stance."
        )

    elif (
        above_sma_200 is False
        and rsi_14 is not None
        and rsi_14 < RSI_BEAR_CEILING
        and return_3m is not None
        and return_3m < 0
    ):
        candidate_regime = "Bear"
        strong_bear = (
            return_3m < -5
            and (sma_50_above_200 is not True)
            and (breadth_above_sma200_pct is None or breadth_above_sma200_pct <= 50.0)
        )
        confidence = "high" if strong_bear else "moderate"
        confidence_score = 0.90 if confidence == "high" else 0.65
        extra = []
        if drawdown_52w_pct is not None and drawdown_52w_pct <= -10.0:
            extra.append(f"52W drawdown {drawdown_52w_pct:.1f}%")
        if breadth_above_sma200_pct is not None:
            extra.append(f"only {breadth_above_sma200_pct:.0f}% of universe above SMA-200")
        extra_str = f" ({', '.join(extra)})" if extra else ""
        description = (
            f"Price is below the 200-day average, RSI is {rsi_14:.1f} "
            f"(below {RSI_BEAR_CEILING:.0f}), and 3-month return is "
            f"{return_3m:.1f}%{extra_str}. Conditions suggest a bearish stance."
        )

    # ── Hysteresis evaluation ────────────────────────────────────────────
    hysteresis_applied = False
    new_eval_count = consecutive_eval_count

    if (
        previous_regime in REGIME_LABELS
        and previous_regime != "Uncertain"
        and candidate_regime != previous_regime
    ):
        # Immediate switch allowed if extreme volatility or large score margin
        extreme_volatile = (
            candidate_regime == "Volatile"
            and ((volatility is not None and volatility >= 0.28) or (india_vix is not None and india_vix >= 24.0))
        )
        large_margin = abs(regime_score) >= HYSTERESIS_SCORE_MARGIN
        next_count = consecutive_eval_count + 1

        if not extreme_volatile and not large_margin and next_count < HYSTERESIS_CONFIRMATIONS:
            hysteresis_applied = True
            new_eval_count = next_count
            description = (
                f"Holding '{previous_regime}' regime via hysteresis "
                f"(candidate '{candidate_regime}' seen {next_count}/{HYSTERESIS_CONFIRMATIONS} evaluations). "
                + description
            )
            candidate_regime = previous_regime
            confidence = "moderate"
            confidence_score = 0.55
        else:
            new_eval_count = 1
    else:
        new_eval_count = consecutive_eval_count + 1 if candidate_regime == previous_regime else 1

    return {
        "regime": candidate_regime,
        "confidence": confidence,
        "confidence_score": round(confidence_score, 2),
        "regime_score": regime_score,
        "hysteresis_applied": hysteresis_applied,
        "consecutive_eval_count": new_eval_count,
        "indicators_used": indicators_used,
        "description": description,
    }


def get_regime_investment_modifier(
    regime: str,
    confidence: Optional[str | float] = None,
) -> Dict[str, float]:
    """Return allocation modifiers for the given market regime.

    When *confidence* is provided (either ``"high" | "moderate" | "none"`` or a
    float in ``[0.0, 1.0]``), scales the additive shifts by that confidence
    factor for smoother allocation transitions.  When *confidence* is None,
    returns the full unscaled shifts (preserving backward compatibility).
    """
    base_mod = dict(REGIME_MODIFIERS.get(regime, REGIME_MODIFIERS["Uncertain"]))
    if confidence is None:
        return base_mod

    if isinstance(confidence, (int, float)):
        scale = max(0.0, min(1.0, float(confidence)))
    else:
        scale = CONFIDENCE_SCALE.get(str(confidence).lower(), 1.0)

    return {k: round(v * scale, 2) for k, v in base_mod.items()}
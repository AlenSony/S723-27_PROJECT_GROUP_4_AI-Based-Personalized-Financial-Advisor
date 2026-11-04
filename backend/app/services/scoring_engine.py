"""
Opportunity Scoring Engine — deterministic, configurable scoring for stock candidates.

Scoring model: v1.0
-------------------
The score is a weighted combination of normalised signal components,
each on a 0–1 scale before weighting.  The final score is on a 0–100 scale.

IMPORTANT distinctions
----------------------
- Opportunity score: a model-based signal score using implemented indicators.
  It is NOT a probability of profit, NOT a buy recommendation.
- Suitability: assessed separately using the user's risk profile.
- Portfolio compatibility: not implemented in this version.

Components and weights (sum to 1.0)
------------------------------------
1. RSI momentum          0.20  — RSI between 40–60 neutral zone preferred
2. Price above SMA-50    0.20  — above 50-day MA is positive momentum signal
3. Price above SMA-200   0.15  — long-term trend direction
4. 3-month return        0.20  — medium-term momentum
5. PE ratio              0.15  — lower PE relative to sector median is better
6. Dividend yield        0.10  — higher yield contributes positively

Missing components reduce the denominator (weight-normalised), so a score is
still returned when some but not all inputs are available.  If fewer than 2
components have valid inputs, the score is returned as None (insufficient data).

All scoring is deterministic given the same inputs.
"""

import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

MODEL_VERSION = "v1.0"

# ── Scoring configuration ────────────────────────────────────────────────────

# Component weights (must sum to 1.0)
SCORE_WEIGHTS: Dict[str, float] = {
    "rsi_momentum": 0.20,
    "above_sma_50": 0.20,
    "above_sma_200": 0.15,
    "return_3m": 0.20,
    "pe_ratio": 0.15,
    "dividend_yield": 0.10,
}

assert abs(sum(SCORE_WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1.0"

# Reasonable PE range for normalisation (Nifty 50 context)
_PE_LOW = 10.0    # very cheap
_PE_HIGH = 50.0   # expensive

# 3-month return bounds for normalisation
_RETURN_LOW = -30.0   # %
_RETURN_HIGH = +50.0  # %

# Dividend yield bounds
_DIV_LOW = 0.0
_DIV_HIGH = 0.08  # 8% yield


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _normalise_rsi(rsi: float) -> Tuple[float, str]:
    """Normalise RSI to a 0–1 opportunity signal.

    Scoring rationale:
    - RSI 40–60: neutral/balanced — 0.5
    - RSI 30–40: mildly oversold — slight positive (0.6–0.8)
    - RSI < 30:  heavily oversold — positive contrarian (0.8–1.0)
    - RSI 60–70: mildly overbought — slight negative (0.3–0.5)
    - RSI > 70:  overbought — negative (0.1–0.3)

    This is a contrarian-tilt model appropriate for mean-reversion signals.
    It is NOT a buy signal guarantee.
    """
    if rsi < 30:
        score = 0.8 + (30 - rsi) / 30 * 0.2  # 0.8 – 1.0
        direction = "oversold (contrarian positive)"
    elif rsi < 40:
        score = 0.6 + (40 - rsi) / 10 * 0.2  # 0.6 – 0.8
        direction = "approaching oversold"
    elif rsi <= 60:
        score = 0.5
        direction = "neutral RSI zone"
    elif rsi <= 70:
        score = 0.5 - (rsi - 60) / 10 * 0.2  # 0.3 – 0.5
        direction = "approaching overbought"
    else:
        score = 0.3 - (rsi - 70) / 30 * 0.2  # 0.1 – 0.3
        direction = "overbought (contrarian negative)"
    return _clamp(score, 0.0, 1.0), direction


def _normalise_return(return_pct: float) -> float:
    """Map 3-month return from [_RETURN_LOW, _RETURN_HIGH] to [0, 1]."""
    normalised = (return_pct - _RETURN_LOW) / (_RETURN_HIGH - _RETURN_LOW)
    return _clamp(normalised, 0.0, 1.0)


def _normalise_pe(pe: float) -> float:
    """Map PE ratio to 0–1 where lower PE → higher score.

    Negative PE (loss-making) → 0.0 (poor fundamental).
    PE above _PE_HIGH → 0.0 (expensive).
    PE at _PE_LOW → 1.0 (cheap).
    """
    if pe <= 0:
        return 0.0
    if pe > _PE_HIGH:
        return 0.0
    normalised = (_PE_HIGH - pe) / (_PE_HIGH - _PE_LOW)
    return _clamp(normalised, 0.0, 1.0)


def _normalise_dividend_yield(yield_dec: float) -> float:
    """Map dividend yield (as decimal) from [0, _DIV_HIGH] to [0, 1]."""
    normalised = yield_dec / _DIV_HIGH
    return _clamp(normalised, 0.0, 1.0)


def compute_opportunity_score(
    rsi_14: Optional[float] = None,
    above_sma_50: Optional[bool] = None,
    above_sma_200: Optional[bool] = None,
    price_change_3m_pct: Optional[float] = None,
    pe_ratio: Optional[float] = None,
    dividend_yield: Optional[float] = None,
) -> Dict:
    """Compute weighted opportunity score from available indicator inputs.

    Returns a dict with:
      - total_score (float 0–100) or None
      - components (list of ScoreComponent dicts)
      - model_version
      - sufficient_data (bool)
      - missing_inputs (list of str)
      - computed_at (datetime)

    Score is None when fewer than 2 components have valid inputs.
    """
    components: List[Dict] = []
    missing: List[str] = []
    weighted_sum = 0.0
    total_weight = 0.0
    valid_count = 0

    # ── RSI momentum ──────────────────────────────────────────────────────
    w = SCORE_WEIGHTS["rsi_momentum"]
    if rsi_14 is not None and math.isfinite(rsi_14) and 0 <= rsi_14 <= 100:
        normalised, direction = _normalise_rsi(rsi_14)
        components.append({
            "name": "rsi_momentum",
            "value": round(normalised, 4),
            "raw_value": rsi_14,
            "weight": w,
            "direction": direction,
            "description": f"RSI(14) = {rsi_14:.1f} — {direction}. "
                           "RSI is a momentum oscillator; not a guaranteed signal.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        missing.append("rsi_14")
        components.append({
            "name": "rsi_momentum",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "RSI(14) not available — insufficient price history.",
        })

    # ── Above SMA-50 ──────────────────────────────────────────────────────
    w = SCORE_WEIGHTS["above_sma_50"]
    if above_sma_50 is not None:
        normalised = 1.0 if above_sma_50 else 0.0
        label = "above" if above_sma_50 else "below"
        components.append({
            "name": "above_sma_50",
            "value": normalised,
            "raw_value": 1.0 if above_sma_50 else 0.0,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"Price is {label} the 50-day SMA. "
                           "Being above SMA-50 is a medium-term momentum signal.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        missing.append("above_sma_50")
        components.append({
            "name": "above_sma_50",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "SMA-50 unavailable — fewer than 50 price observations.",
        })

    # ── Above SMA-200 ─────────────────────────────────────────────────────
    w = SCORE_WEIGHTS["above_sma_200"]
    if above_sma_200 is not None:
        normalised = 1.0 if above_sma_200 else 0.0
        label = "above" if above_sma_200 else "below"
        components.append({
            "name": "above_sma_200",
            "value": normalised,
            "raw_value": 1.0 if above_sma_200 else 0.0,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"Price is {label} the 200-day SMA — long-term trend indicator.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        missing.append("above_sma_200")
        components.append({
            "name": "above_sma_200",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "SMA-200 unavailable — fewer than 200 price observations.",
        })

    # ── 3-month return ────────────────────────────────────────────────────
    w = SCORE_WEIGHTS["return_3m"]
    if price_change_3m_pct is not None and math.isfinite(price_change_3m_pct):
        normalised = _normalise_return(price_change_3m_pct)
        sign = "+" if price_change_3m_pct >= 0 else ""
        components.append({
            "name": "return_3m",
            "value": round(normalised, 4),
            "raw_value": price_change_3m_pct,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"3-month price return: {sign}{price_change_3m_pct:.2f}%. "
                           "Historical returns are not predictive of future performance.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        missing.append("price_change_3m_pct")
        components.append({
            "name": "return_3m",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "3-month return unavailable — insufficient price history.",
        })

    # ── PE ratio ─────────────────────────────────────────────────────────
    w = SCORE_WEIGHTS["pe_ratio"]
    if pe_ratio is not None and math.isfinite(pe_ratio):
        normalised = _normalise_pe(pe_ratio)
        if pe_ratio <= 0:
            desc = f"P/E = {pe_ratio:.1f} — negative P/E indicates current losses; " \
                   "fundamental score component is zero."
        else:
            desc = f"P/E = {pe_ratio:.1f}. Lower P/E relative to the sector is a positive signal; " \
                   "valuation metrics alone are not sufficient for investment decisions."
        components.append({
            "name": "pe_ratio",
            "value": round(normalised, 4),
            "raw_value": pe_ratio,
            "weight": w,
            "direction": "lower_is_better",
            "description": desc,
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        missing.append("pe_ratio")
        components.append({
            "name": "pe_ratio",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "P/E ratio not available from provider.",
        })

    # ── Dividend yield ────────────────────────────────────────────────────
    w = SCORE_WEIGHTS["dividend_yield"]
    if dividend_yield is not None and math.isfinite(dividend_yield) and dividend_yield >= 0:
        normalised = _normalise_dividend_yield(dividend_yield)
        pct = dividend_yield * 100
        components.append({
            "name": "dividend_yield",
            "value": round(normalised, 4),
            "raw_value": dividend_yield,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"Dividend yield: {pct:.2f}%. "
                           "Higher yield contributes positively; verify sustainability.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        missing.append("dividend_yield")
        components.append({
            "name": "dividend_yield",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "Dividend yield not available from provider.",
        })

    # ── Final score ───────────────────────────────────────────────────────
    sufficient = valid_count >= 2

    if sufficient and total_weight > 0:
        # Normalise by available weight so missing components don't deflate score
        raw_score = (weighted_sum / total_weight) * 100
        total_score: Optional[float] = round(_clamp(raw_score, 0.0, 100.0), 2)
    else:
        total_score = None

    return {
        "total_score": total_score,
        "components": components,
        "model_version": MODEL_VERSION,
        "sufficient_data": sufficient,
        "missing_inputs": missing,
        "computed_at": datetime.now(tz=timezone.utc),
    }


def classify_risk_level(volatility_annualised: Optional[float]) -> str:
    """Classify risk based on annualised volatility.

    Thresholds (approximate Nifty 50 context):
      < 15%  → low
      15–25% → moderate
      25–40% → high
      > 40%  → very_high
      None   → unavailable
    """
    if volatility_annualised is None or not math.isfinite(volatility_annualised):
        return "unavailable"
    v = volatility_annualised * 100  # convert to percentage
    if v < 15:
        return "low"
    elif v < 25:
        return "moderate"
    elif v < 40:
        return "high"
    else:
        return "very_high"


def build_key_signals(
    score_components: List[Dict],
    technicals: Dict,
    fundamentals: Dict,
) -> List[str]:
    """Build a list of short human-readable signal descriptions for a candidate card."""
    signals: List[str] = []

    rsi = technicals.get("rsi_14")
    if rsi is not None:
        if rsi < 35:
            signals.append(f"RSI {rsi:.0f} — approaching oversold territory")
        elif rsi > 65:
            signals.append(f"RSI {rsi:.0f} — in overbought territory")

    if technicals.get("above_sma_200") is True:
        signals.append("Price above 200-day moving average (long-term uptrend)")
    elif technicals.get("above_sma_200") is False:
        signals.append("Price below 200-day moving average (long-term downtrend)")

    ret3m = technicals.get("price_change_3m_pct")
    if ret3m is not None:
        sign = "+" if ret3m >= 0 else ""
        signals.append(f"3M return: {sign}{ret3m:.1f}%")

    div = fundamentals.get("dividend_yield")
    if div is not None and div > 0.02:
        signals.append(f"Dividend yield: {div * 100:.1f}%")

    pe = fundamentals.get("pe_ratio")
    if pe is not None and 0 < pe < 20:
        signals.append(f"P/E ratio: {pe:.1f} (relatively low valuation)")

    return signals[:4]  # cap at 4 signals on the card

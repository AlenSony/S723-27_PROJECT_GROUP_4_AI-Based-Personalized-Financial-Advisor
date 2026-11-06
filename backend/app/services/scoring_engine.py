"""
Opportunity Scoring Engine — deterministic, configurable scoring for stock candidates.

Scoring model: v1.1
-------------------
The score is a weighted combination of normalised signal components,
each on a 0–1 scale before weighting.  The final score is on a 0–100 scale.

Components and weights (sum to 1.0)
------------------------------------
1. rsi_momentum          0.12  — Trend-gated RSI (penalizes overbought; oversold bonus only if not below SMA-200)
2. above_sma_50          0.12  — Medium-term trend signal
3. above_sma_200         0.13  — Long-term trend signal
4. return_3m             0.13  — Absolute 3-month momentum
5. relative_strength     0.10  — Excess return vs ^NSEI (3M / 6M blend)
6. drawdown_52w          0.08  — Distance from 52-week high (penalizes deep drawdowns)
7. pe_ratio              0.12  — Valuation vs sector median P/E (or fallback Nifty 50 range)
8. dividend_yield        0.06  — Cash yield signal
9. growth_composite      0.08  — YoY revenue & earnings growth
10. debt_to_equity       0.06  — Balance-sheet leverage (skipped for Financial Services)
"""

from datetime import datetime, timezone
import logging
import math
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

MODEL_VERSION = "v1.1"

SCORE_WEIGHTS: Dict[str, float] = {
    "rsi_momentum": 0.12,
    "above_sma_50": 0.12,
    "above_sma_200": 0.13,
    "return_3m": 0.13,
    "relative_strength": 0.10,
    "drawdown_52w": 0.08,
    "pe_ratio": 0.12,
    "dividend_yield": 0.06,
    "growth_composite": 0.08,
    "debt_to_equity": 0.06,
}

assert abs(sum(SCORE_WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1.0"

_PE_LOW = 10.0
_PE_HIGH = 50.0
_RETURN_LOW = -30.0
_RETURN_HIGH = +50.0
_DIV_LOW = 0.0
_DIV_HIGH = 0.08
_RS_LOW = -20.0
_RS_HIGH = +25.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _normalise_rsi(rsi: float, above_sma_200: Optional[bool] = None) -> Tuple[float, str]:
    """Normalise RSI to a 0–1 opportunity signal, resolving the trend/contrarian conflict.

    - Overbought (RSI > 70) is always penalised (0.1–0.3).
    - Oversold (RSI < 40) receives a contrarian bonus ONLY when price is not in a
      confirmed long-term downtrend (``above_sma_200 is not False``).
    - When ``above_sma_200 is False`` and RSI < 40, low RSI reflects downward momentum
      ("falling knife"), so it is scored conservatively at 0.35.
    """
    in_downtrend = above_sma_200 is False
    if rsi < 30:
        if in_downtrend:
            return 0.35, "oversold within long-term downtrend (caution)"
        score = 0.75 + (30 - rsi) / 30 * 0.25
        return _clamp(score, 0.0, 1.0), "oversold pullback in uptrend (positive)"
    if rsi < 40:
        if in_downtrend:
            return 0.40, "weak momentum below 200-day SMA"
        score = 0.60 + (40 - rsi) / 10 * 0.15
        return _clamp(score, 0.0, 1.0), "approaching oversold in uptrend"
    if rsi <= 60:
        return 0.55 if above_sma_200 is True else 0.50, "neutral RSI zone"
    if rsi <= 70:
        score = 0.50 - (rsi - 60) / 10 * 0.20
        return _clamp(score, 0.0, 1.0), "approaching overbought"
    score = 0.30 - (rsi - 70) / 30 * 0.20
    return _clamp(score, 0.0, 1.0), "overbought (stretched short-term momentum)"


def _normalise_return(return_pct: float) -> float:
    normalised = (return_pct - _RETURN_LOW) / (_RETURN_HIGH - _RETURN_LOW)
    return _clamp(normalised, 0.0, 1.0)


def _normalise_pe(pe: float, sector_median_pe: Optional[float] = None) -> Tuple[float, str]:
    """Judge P/E relative to sector median when available, else fallback to [10, 50]."""
    if pe <= 0:
        return 0.0, f"P/E = {pe:.1f} — negative P/E indicates current losses; score is zero."

    if sector_median_pe is not None and sector_median_pe > 0:
        ratio = pe / sector_median_pe
        # ratio = 0.5 -> 1.0, ratio = 1.0 -> 0.6, ratio >= 1.75 -> 0.0
        if ratio <= 0.5:
            val = 1.0
        elif ratio <= 1.0:
            val = 0.6 + (1.0 - ratio) / 0.5 * 0.4
        elif ratio <= 1.75:
            val = max(0.0, 0.6 * (1.75 - ratio) / 0.75)
        else:
            val = 0.0
        return (
            _clamp(val, 0.0, 1.0),
            f"P/E = {pe:.1f} vs sector median {sector_median_pe:.1f} ({ratio:.2f}x).",
        )

    if pe > _PE_HIGH:
        return 0.0, f"P/E = {pe:.1f} — above valuation ceiling ({_PE_HIGH:.0f})."
    normalised = (_PE_HIGH - pe) / (_PE_HIGH - _PE_LOW)
    return (
        _clamp(normalised, 0.0, 1.0),
        f"P/E = {pe:.1f}. Lower P/E relative to benchmark range is a positive signal.",
    )


def _normalise_dividend_yield(yield_dec: float) -> float:
    return _clamp(yield_dec / _DIV_HIGH, 0.0, 1.0)


def _normalise_relative_strength(rs_pct: float) -> float:
    normalised = (rs_pct - _RS_LOW) / (_RS_HIGH - _RS_LOW)
    return _clamp(normalised, 0.0, 1.0)


def _normalise_drawdown(drawdown_pct: float) -> float:
    """Map 52W drawdown (%) from [-40%, 0%] to [0, 1]. Near 52W high -> higher score."""
    if drawdown_pct >= -2.0:
        return 0.90
    if drawdown_pct <= -40.0:
        return 0.0
    return _clamp((drawdown_pct - (-40.0)) / 38.0 * 0.90, 0.0, 1.0)


def _normalise_growth(rev_growth: Optional[float], earn_growth: Optional[float]) -> Optional[Tuple[float, float, str]]:
    """Map YoY revenue and earnings growth (decimals, e.g. 0.15 = +15%) to [0, 1]."""
    vals: List[float] = []
    parts: List[str] = []
    if rev_growth is not None and math.isfinite(rev_growth):
        vals.append(rev_growth)
        parts.append(f"Rev YoY {rev_growth * 100:+.1f}%")
    if earn_growth is not None and math.isfinite(earn_growth):
        vals.append(earn_growth)
        parts.append(f"EPS YoY {earn_growth * 100:+.1f}%")
    if not vals:
        return None
    avg_g = sum(vals) / len(vals)
    # Map [-20%, +35%] -> [0, 1]
    norm = _clamp((avg_g - (-0.20)) / (0.35 - (-0.20)), 0.0, 1.0)
    return norm, round(avg_g * 100.0, 2), ", ".join(parts)


def _is_financial_sector(sector: Optional[str]) -> bool:
    if not sector:
        return False
    s = sector.lower()
    return any(k in s for k in ("financial", "bank", "insurance", "nbfc"))


def compute_opportunity_score(
    rsi_14: Optional[float] = None,
    above_sma_50: Optional[bool] = None,
    above_sma_200: Optional[bool] = None,
    price_change_3m_pct: Optional[float] = None,
    pe_ratio: Optional[float] = None,
    dividend_yield: Optional[float] = None,
    *,
    price_change_6m_pct: Optional[float] = None,
    benchmark_return_3m_pct: Optional[float] = None,
    benchmark_return_6m_pct: Optional[float] = None,
    drawdown_52w_pct: Optional[float] = None,
    revenue_growth_yoy: Optional[float] = None,
    earnings_growth_yoy: Optional[float] = None,
    debt_to_equity: Optional[float] = None,
    sector: Optional[str] = None,
    sector_median_pe: Optional[float] = None,
) -> Dict:
    """Compute weighted opportunity score (v1.1) from available indicator inputs."""
    components: List[Dict] = []
    missing: List[str] = []
    weighted_sum = 0.0
    total_weight = 0.0
    valid_count = 0

    # 1. RSI momentum (trend-gated)
    w = SCORE_WEIGHTS["rsi_momentum"]
    if rsi_14 is not None and math.isfinite(rsi_14) and 0 <= rsi_14 <= 100:
        normalised, direction = _normalise_rsi(rsi_14, above_sma_200=above_sma_200)
        components.append({
            "name": "rsi_momentum",
            "value": round(normalised, 4),
            "raw_value": rsi_14,
            "weight": w,
            "direction": direction,
            "description": f"RSI(14) = {rsi_14:.1f} — {direction}.",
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

    # 2. Above SMA-50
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
            "description": f"Price is {label} the 50-day SMA.",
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

    # 3. Above SMA-200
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

    # 4. 3-month return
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
            "description": f"3-month price return: {sign}{price_change_3m_pct:.2f}%.",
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

    # 5. Relative strength vs ^NSEI (3M / 6M blend)
    w = SCORE_WEIGHTS["relative_strength"]
    rs_terms: List[float] = []
    if price_change_3m_pct is not None and benchmark_return_3m_pct is not None:
        if math.isfinite(price_change_3m_pct) and math.isfinite(benchmark_return_3m_pct):
            rs_terms.append(price_change_3m_pct - benchmark_return_3m_pct)
    if price_change_6m_pct is not None and benchmark_return_6m_pct is not None:
        if math.isfinite(price_change_6m_pct) and math.isfinite(benchmark_return_6m_pct):
            rs_terms.append(price_change_6m_pct - benchmark_return_6m_pct)

    if rs_terms:
        rs_val = round(sum(rs_terms) / len(rs_terms), 2)
        normalised = _normalise_relative_strength(rs_val)
        components.append({
            "name": "relative_strength",
            "value": round(normalised, 4),
            "raw_value": rs_val,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"Relative strength vs NIFTY 50: {rs_val:+.2f}% excess return.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        components.append({
            "name": "relative_strength",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "Relative strength vs NIFTY 50 unavailable.",
        })

    # 6. 52-week high drawdown
    w = SCORE_WEIGHTS["drawdown_52w"]
    if drawdown_52w_pct is not None and math.isfinite(drawdown_52w_pct):
        normalised = _normalise_drawdown(drawdown_52w_pct)
        components.append({
            "name": "drawdown_52w",
            "value": round(normalised, 4),
            "raw_value": drawdown_52w_pct,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"Distance from 52-week high: {drawdown_52w_pct:.1f}%.",
        })
        weighted_sum += normalised * w
        total_weight += w
        valid_count += 1
    else:
        components.append({
            "name": "drawdown_52w",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "52-week drawdown unavailable.",
        })

    # 7. PE ratio (sector-relative when sector_median_pe is provided)
    w = SCORE_WEIGHTS["pe_ratio"]
    if pe_ratio is not None and math.isfinite(pe_ratio):
        normalised, desc = _normalise_pe(pe_ratio, sector_median_pe=sector_median_pe)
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

    # 8. Dividend yield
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
            "description": f"Dividend yield: {pct:.2f}%.",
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

    # 9. Growth composite (revenue & earnings YoY growth)
    w = SCORE_WEIGHTS["growth_composite"]
    growth_res = _normalise_growth(revenue_growth_yoy, earnings_growth_yoy)
    if growth_res is not None:
        norm_g, raw_g_pct, g_desc = growth_res
        components.append({
            "name": "growth_composite",
            "value": round(norm_g, 4),
            "raw_value": raw_g_pct,
            "weight": w,
            "direction": "higher_is_better",
            "description": f"Growth signals: {g_desc}.",
        })
        weighted_sum += norm_g * w
        total_weight += w
        valid_count += 1
    else:
        components.append({
            "name": "growth_composite",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "Revenue/earnings growth not available.",
        })

    # 10. Debt-to-Equity (skipped for Financial Services / banks)
    w = SCORE_WEIGHTS["debt_to_equity"]
    if _is_financial_sector(sector):
        components.append({
            "name": "debt_to_equity",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "not_applicable",
            "description": "Debt-to-equity is not applicable for Financial Services.",
        })
    elif debt_to_equity is not None and math.isfinite(debt_to_equity) and debt_to_equity >= 0:
        # D/E <= 0.3 -> 1.0, D/E >= 2.0 -> 0.0
        norm_de = _clamp((2.0 - debt_to_equity) / (2.0 - 0.1), 0.0, 1.0)
        components.append({
            "name": "debt_to_equity",
            "value": round(norm_de, 4),
            "raw_value": debt_to_equity,
            "weight": w,
            "direction": "lower_is_better",
            "description": f"Debt-to-Equity = {debt_to_equity:.2f}x.",
        })
        weighted_sum += norm_de * w
        total_weight += w
        valid_count += 1
    else:
        components.append({
            "name": "debt_to_equity",
            "value": None,
            "raw_value": None,
            "weight": w,
            "direction": "unavailable",
            "description": "Debt-to-equity not available.",
        })

    sufficient = valid_count >= 2
    if sufficient and total_weight > 0:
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
    """Classify risk based on annualised volatility."""
    if volatility_annualised is None or not math.isfinite(volatility_annualised):
        return "unavailable"
    v = volatility_annualised * 100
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

    if technicals.get("above_sma_200") is True:
        signals.append("Price above 200-day moving average (long-term uptrend)")
    elif technicals.get("above_sma_200") is False:
        signals.append("Price below 200-day moving average (long-term downtrend)")

    rs_comp = next((c for c in score_components if c.get("name") == "relative_strength"), None)
    if rs_comp and rs_comp.get("raw_value") is not None:
        rs_val = rs_comp["raw_value"]
        if abs(rs_val) >= 2.0:
            signals.append(f"Relative strength vs NIFTY 50: {rs_val:+.1f}%")

    ret3m = technicals.get("price_change_3m_pct")
    if ret3m is not None:
        sign = "+" if ret3m >= 0 else ""
        signals.append(f"3M return: {sign}{ret3m:.1f}%")

    rsi = technicals.get("rsi_14")
    if rsi is not None:
        if rsi < 35:
            signals.append(f"RSI {rsi:.0f} — approaching oversold territory")
        elif rsi > 65:
            signals.append(f"RSI {rsi:.0f} — in overbought territory")

    div = fundamentals.get("dividend_yield")
    if div is not None and div > 0.02:
        signals.append(f"Dividend yield: {div * 100:.1f}%")

    pe = fundamentals.get("pe_ratio")
    if pe is not None and 0 < pe < 20:
        signals.append(f"P/E ratio: {pe:.1f} (relatively low valuation)")

    return signals[:4]
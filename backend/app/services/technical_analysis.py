"""
Technical Analysis Service — deterministic indicator calculations.

All functions are pure (no side effects) and operate on sorted lists of
closing prices.  Edge cases and insufficient data are handled explicitly —
no indicator is silently computed over fewer observations than its minimum.

Formulas
--------
SMA(n)    : arithmetic mean of the last n close prices
RSI(14)   : Wilder's smoothed RSI using exponential smoothing (alpha = 1/n)
Volatility: annualised standard deviation of log daily returns * sqrt(252)
Return    : (close[-1] - close[-n]) / close[-n] * 100  for n trading days

All functions return None when the data is insufficient or invalid.
"""

import logging
import math
from datetime import datetime, timezone
from typing import List, Optional

logger = logging.getLogger(__name__)

# Minimum observations required for each indicator
_MIN_SMA_20 = 20
_MIN_SMA_50 = 50
_MIN_SMA_200 = 200
_MIN_RSI = 15       # 14-period RSI needs at least 15 bars
_MIN_VOLATILITY = 22  # ~1 month of trading days
_MIN_RETURN_1M = 22
_MIN_RETURN_3M = 63
_MIN_RETURN_6M = 126
_MIN_RETURN_1Y = 252


def _is_valid_price(price: Optional[float]) -> bool:
    """Return True when price is a finite positive float."""
    if price is None:
        return False
    return math.isfinite(price) and price > 0


def _validate_prices(prices: List[Optional[float]]) -> List[float]:
    """Return list of valid (finite, positive) prices, preserving order."""
    return [p for p in prices if _is_valid_price(p)]


def compute_sma(prices: List[float], period: int) -> Optional[float]:
    """Simple moving average of the last *period* prices.

    Returns None when fewer than *period* valid prices are available.
    """
    if len(prices) < period:
        return None
    window = prices[-period:]
    return round(sum(window) / period, 4)


def compute_rsi(prices: List[float], period: int = 14) -> Optional[float]:
    """Wilder's RSI using EMA smoothing.

    Formula
    -------
    Initial RS = avg_gain / avg_loss over first *period* bars.
    Subsequent: smoothed using Wilder's EMA (alpha = 1/period).
    RSI = 100 - (100 / (1 + RS))

    Returns None when insufficient data.  Returns 100 when avg_loss = 0.
    """
    if len(prices) < period + 1:
        return None

    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [max(c, 0.0) for c in changes]
    losses = [abs(min(c, 0.0)) for c in changes]

    # Seed with simple average over first period
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    # Wilder smoothing for remaining bars
    for g, l in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return round(rsi, 2)


def compute_annualised_volatility(prices: List[float], window: int = 30) -> Optional[float]:
    """Annualised historical volatility from log daily returns.

    Uses the most recent *window* closing prices.
    Annualisation: std_dev_log_returns * sqrt(252)

    Returns None when insufficient data or degenerate series.
    """
    if len(prices) < max(window + 1, _MIN_VOLATILITY + 1):
        return None

    recent = prices[-(window + 1):]
    log_returns = []
    for i in range(1, len(recent)):
        prev = recent[i - 1]
        curr = recent[i]
        if prev <= 0 or curr <= 0:
            return None
        log_returns.append(math.log(curr / prev))

    if len(log_returns) < 2:
        return None

    n = len(log_returns)
    mean = sum(log_returns) / n
    variance = sum((r - mean) ** 2 for r in log_returns) / (n - 1)
    std_dev = math.sqrt(variance)
    annualised = std_dev * math.sqrt(252)
    return round(annualised, 6)


def compute_period_return(prices: List[float], min_bars: int) -> Optional[float]:
    """Percentage price return over the last *min_bars* observations.

    Returns None when fewer than *min_bars* prices are available.
    Returns None when the start price is zero or non-positive.
    """
    if len(prices) < min_bars:
        return None
    start = prices[-min_bars]
    end = prices[-1]
    if start <= 0:
        return None
    return round((end - start) / start * 100, 4)


def compute_all_indicators(
    prices: List[Optional[float]],
) -> dict:
    """Compute all supported technical indicators from a price series.

    *prices* should be a chronologically ascending list of close prices;
    None entries are stripped before calculation.

    Returns a dict matching the fields of TechnicalIndicators.
    """
    valid = _validate_prices(prices)
    n = len(valid)

    result = {
        "sma_20": None,
        "sma_50": None,
        "sma_200": None,
        "rsi_14": None,
        "price_change_1m_pct": None,
        "price_change_3m_pct": None,
        "price_change_6m_pct": None,
        "price_change_1y_pct": None,
        "volatility_30d_annualised": None,
        "above_sma_20": None,
        "above_sma_50": None,
        "above_sma_200": None,
        "observations_used": n,
        "computed_at": datetime.now(tz=timezone.utc),
    }

    if n == 0:
        logger.warning("compute_all_indicators: no valid price observations")
        return result

    current_price = valid[-1]

    # SMAs
    sma20 = compute_sma(valid, 20) if n >= _MIN_SMA_20 else None
    sma50 = compute_sma(valid, 50) if n >= _MIN_SMA_50 else None
    sma200 = compute_sma(valid, 200) if n >= _MIN_SMA_200 else None
    result["sma_20"] = sma20
    result["sma_50"] = sma50
    result["sma_200"] = sma200
    result["above_sma_20"] = (current_price > sma20) if sma20 is not None else None
    result["above_sma_50"] = (current_price > sma50) if sma50 is not None else None
    result["above_sma_200"] = (current_price > sma200) if sma200 is not None else None

    # RSI
    if n >= _MIN_RSI:
        result["rsi_14"] = compute_rsi(valid)

    # Volatility
    if n >= _MIN_VOLATILITY + 1:
        result["volatility_30d_annualised"] = compute_annualised_volatility(valid, 30)

    # Period returns
    if n >= _MIN_RETURN_1M:
        result["price_change_1m_pct"] = compute_period_return(valid, _MIN_RETURN_1M)
    if n >= _MIN_RETURN_3M:
        result["price_change_3m_pct"] = compute_period_return(valid, _MIN_RETURN_3M)
    if n >= _MIN_RETURN_6M:
        result["price_change_6m_pct"] = compute_period_return(valid, _MIN_RETURN_6M)
    if n >= _MIN_RETURN_1Y:
        result["price_change_1y_pct"] = compute_period_return(valid, _MIN_RETURN_1Y)

    return result

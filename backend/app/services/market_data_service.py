"""
Market Data Service — provider abstraction and yfinance implementation.

Architecture
------------
MarketDataProvider (abstract interface)
  └── YFinanceProvider (yfinance implementation)
      └── fallback: DEMO_PROVIDER (fixture-based, opt-in via MARKET_DATA_DEMO_MODE=true)

Data flow
---------
1. Caller requests quote / history / fundamentals via MarketDataProvider.
2. Provider fetches from upstream source, validates, normalises.
3. Returns typed, validated objects.  Missing data → None fields, not zero.
4. Errors → raise MarketDataError (never pass through provider exceptions).

Configuration
-------------
- MARKET_DATA_DEMO_MODE=true  → use demo fixtures (no network calls)
- MARKET_DATA_CACHE_SECONDS   → in-memory quote cache TTL (default 300)
- No API key required for yfinance; Yahoo Finance may rate-limit or block.

Important limitations
---------------------
- yfinance is a third-party library wrapping Yahoo Finance.  Yahoo Finance
  does not guarantee a public API; responses may change without notice.
- Price data may be delayed by 15–20 minutes depending on exchange.
- NSE / BSE tickers require the exchange suffix, e.g. RELIANCE.NS.
- This service does NOT connect to a broker or execute trades.
"""

import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ── Exceptions ─────────────────────────────────────────────────────────────

class MarketDataError(Exception):
    """Raised when the market data provider cannot satisfy a request."""


class SymbolNotFoundError(MarketDataError):
    """Raised when the requested symbol is not supported or not found."""


class ProviderUnavailableError(MarketDataError):
    """Raised when the upstream data provider is unreachable or rate-limited."""


# ── Internal data structures (not the Pydantic API models) ─────────────────

class RawQuote:
    """Normalised current quote."""
    __slots__ = (
        "symbol", "name", "exchange", "currency",
        "price", "previous_close", "price_change_abs", "price_change_pct",
        "timestamp", "source",
    )

    def __init__(
        self,
        symbol: str,
        name: str,
        exchange: str,
        currency: str,
        price: Optional[float],
        previous_close: Optional[float],
        price_change_abs: Optional[float],
        price_change_pct: Optional[float],
        timestamp: Optional[datetime],
        source: str,
    ):
        self.symbol = symbol
        self.name = name
        self.exchange = exchange
        self.currency = currency
        self.price = price
        self.previous_close = previous_close
        self.price_change_abs = price_change_abs
        self.price_change_pct = price_change_pct
        self.timestamp = timestamp
        self.source = source


class RawHistoryBar:
    """A single OHLCV bar from history."""
    __slots__ = ("date", "open", "high", "low", "close", "volume", "adjusted_close")

    def __init__(
        self,
        date: str,
        open: Optional[float],
        high: Optional[float],
        low: Optional[float],
        close: float,
        volume: Optional[int],
        adjusted_close: Optional[float] = None,
    ):
        self.date = date
        self.open = open
        self.high = high
        self.low = low
        self.close = close
        self.volume = volume
        self.adjusted_close = adjusted_close


class RawFundamentals:
    """Normalised fundamental metrics."""
    def __init__(self, **kwargs):
        self.pe_ratio: Optional[float] = kwargs.get("pe_ratio")
        self.pb_ratio: Optional[float] = kwargs.get("pb_ratio")
        self.dividend_yield: Optional[float] = kwargs.get("dividend_yield")
        self.debt_to_equity: Optional[float] = kwargs.get("debt_to_equity")
        self.market_cap: Optional[float] = kwargs.get("market_cap")
        self.revenue_growth_yoy: Optional[float] = kwargs.get("revenue_growth_yoy")
        self.earnings_growth_yoy: Optional[float] = kwargs.get("earnings_growth_yoy")
        self.sector: Optional[str] = kwargs.get("sector")
        self.industry: Optional[str] = kwargs.get("industry")
        self.data_date: Optional[str] = kwargs.get("data_date")
        self.source: Optional[str] = kwargs.get("source")


# ── Abstract provider ───────────────────────────────────────────────────────

class MarketDataProvider(ABC):
    """Interface that every market data backend must implement."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable provider name, e.g. 'Yahoo Finance (yfinance)'."""

    @abstractmethod
    def get_quote(self, symbol: str) -> RawQuote:
        """Fetch latest available quote for *symbol*.

        Raises
        ------
        SymbolNotFoundError  — symbol not supported / not found.
        ProviderUnavailableError — provider temporarily unreachable.
        MarketDataError — all other provider errors.
        """

    @abstractmethod
    def get_history(
        self,
        symbol: str,
        period: str = "1y",
    ) -> Tuple[List[RawHistoryBar], str]:
        """Fetch historical OHLCV bars for *symbol*.

        Returns (bars, currency) where bars are sorted ascending by date.
        *period* is one of: '1mo', '3mo', '6mo', '1y', '5y'.

        Raises
        ------
        SymbolNotFoundError, ProviderUnavailableError, MarketDataError.
        """

    @abstractmethod
    def get_fundamentals(self, symbol: str) -> RawFundamentals:
        """Fetch fundamental metrics for *symbol*.

        Returns a ``RawFundamentals`` with all fields that are not available
        set to ``None`` — never zero.

        Raises
        ------
        SymbolNotFoundError, ProviderUnavailableError, MarketDataError.
        """


# ── Demo provider (fixture-based, never returns live data) ──────────────────

# Demo fixtures for 5 Nifty 50 symbols.  Data is clearly illustrative.
_DEMO_UNIVERSE: Dict[str, Dict] = {
    "RELIANCE.NS": {
        "name": "Reliance Industries Ltd",
        "exchange": "NSE",
        "currency": "INR",
        "price": 2850.40,
        "previous_close": 2820.10,
        "price_change_abs": 30.30,
        "price_change_pct": 1.07,
        "sector": "Energy",
        "pe_ratio": 24.5,
        "pb_ratio": 2.8,
        "dividend_yield": 0.0035,
        "market_cap": 1_930_000_000_000,
        "debt_to_equity": 0.35,
    },
    "TCS.NS": {
        "name": "Tata Consultancy Services Ltd",
        "exchange": "NSE",
        "currency": "INR",
        "price": 3920.15,
        "previous_close": 3905.00,
        "price_change_abs": 15.15,
        "price_change_pct": 0.39,
        "sector": "Information Technology",
        "pe_ratio": 29.8,
        "pb_ratio": 12.1,
        "dividend_yield": 0.018,
        "market_cap": 1_425_000_000_000,
        "debt_to_equity": 0.02,
    },
    "HDFCBANK.NS": {
        "name": "HDFC Bank Ltd",
        "exchange": "NSE",
        "currency": "INR",
        "price": 1680.25,
        "previous_close": 1695.50,
        "price_change_abs": -15.25,
        "price_change_pct": -0.90,
        "sector": "Financial Services",
        "pe_ratio": 17.2,
        "pb_ratio": 2.5,
        "dividend_yield": 0.011,
        "market_cap": 1_270_000_000_000,
        "debt_to_equity": None,   # N/A for banks
    },
    "INFY.NS": {
        "name": "Infosys Ltd",
        "exchange": "NSE",
        "currency": "INR",
        "price": 1845.60,
        "previous_close": 1830.00,
        "price_change_abs": 15.60,
        "price_change_pct": 0.85,
        "sector": "Information Technology",
        "pe_ratio": 26.3,
        "pb_ratio": 7.8,
        "dividend_yield": 0.022,
        "market_cap": 768_000_000_000,
        "debt_to_equity": 0.08,
    },
    "ICICIBANK.NS": {
        "name": "ICICI Bank Ltd",
        "exchange": "NSE",
        "currency": "INR",
        "price": 1245.80,
        "previous_close": 1252.40,
        "price_change_abs": -6.60,
        "price_change_pct": -0.53,
        "sector": "Financial Services",
        "pe_ratio": 18.9,
        "pb_ratio": 3.1,
        "dividend_yield": 0.009,
        "market_cap": 875_000_000_000,
        "debt_to_equity": None,   # N/A for banks
    },
}

# Synthetic price history — 252 bars simulated with a simple random-walk seed.
import math
import random as _random


def _synthetic_history(seed_price: float, n_bars: int = 252) -> List[RawHistoryBar]:
    """Generate deterministic synthetic price bars for demo mode.

    Uses a fixed seed so the same symbol always produces the same history.
    Bars are clearly simulated — caller must label them as demo.
    """
    rng = _random.Random(seed_price)  # deterministic seed from price
    bars: List[RawHistoryBar] = []
    price = seed_price * 0.80  # start 20% below current to show uptrend
    from datetime import date, timedelta
    start = date(2024, 1, 2)
    for i in range(n_bars):
        d = start + timedelta(days=i + int(i / 5) * 2)  # skip weekends approx.
        daily_return = rng.gauss(0.0003, 0.012)
        open_p = price
        close_p = max(1.0, price * (1 + daily_return))
        high_p = max(open_p, close_p) * (1 + abs(rng.gauss(0, 0.003)))
        low_p = min(open_p, close_p) * (1 - abs(rng.gauss(0, 0.003)))
        bars.append(RawHistoryBar(
            date=d.strftime("%Y-%m-%d"),
            open=round(open_p, 2),
            high=round(high_p, 2),
            low=round(low_p, 2),
            close=round(close_p, 2),
            volume=int(rng.uniform(500_000, 5_000_000)),
            adjusted_close=round(close_p, 2),
        ))
        price = close_p
    return bars


_DEMO_HISTORY_CACHE: Dict[str, List[RawHistoryBar]] = {}


def _get_demo_history(symbol: str, seed_price: float, period: str) -> List[RawHistoryBar]:
    if symbol not in _DEMO_HISTORY_CACHE:
        _DEMO_HISTORY_CACHE[symbol] = _synthetic_history(seed_price)
    all_bars = _DEMO_HISTORY_CACHE[symbol]
    period_map = {"1mo": 21, "3mo": 63, "6mo": 126, "1y": 252, "5y": 252}
    n = period_map.get(period, 252)
    return all_bars[-n:]


class DemoMarketDataProvider(MarketDataProvider):
    """Returns clearly-labelled illustrative fixture data.  Never real prices."""

    @property
    def source_name(self) -> str:
        return "Demo (Illustrative Data)"

    def get_quote(self, symbol: str) -> RawQuote:
        d = _DEMO_UNIVERSE.get(symbol)
        if d is None:
            raise SymbolNotFoundError(f"Symbol '{symbol}' is not in the demo universe.")
        return RawQuote(
            symbol=symbol,
            name=d["name"],
            exchange=d["exchange"],
            currency=d["currency"],
            price=d["price"],
            previous_close=d["previous_close"],
            price_change_abs=d["price_change_abs"],
            price_change_pct=d["price_change_pct"],
            timestamp=datetime.now(tz=timezone.utc),
            source="Demo (illustrative — not real market prices)",
        )

    def get_history(
        self, symbol: str, period: str = "1y"
    ) -> Tuple[List[RawHistoryBar], str]:
        d = _DEMO_UNIVERSE.get(symbol)
        if d is None:
            raise SymbolNotFoundError(f"Symbol '{symbol}' is not in the demo universe.")
        bars = _get_demo_history(symbol, d["price"], period)
        return bars, d["currency"]

    def get_fundamentals(self, symbol: str) -> RawFundamentals:
        d = _DEMO_UNIVERSE.get(symbol)
        if d is None:
            raise SymbolNotFoundError(f"Symbol '{symbol}' is not in the demo universe.")
        return RawFundamentals(
            pe_ratio=d.get("pe_ratio"),
            pb_ratio=d.get("pb_ratio"),
            dividend_yield=d.get("dividend_yield"),
            debt_to_equity=d.get("debt_to_equity"),
            market_cap=d.get("market_cap"),
            revenue_growth_yoy=None,
            earnings_growth_yoy=None,
            sector=d.get("sector"),
            industry=None,
            data_date=datetime.now(tz=timezone.utc).date().isoformat(),
            source="Demo (illustrative)",
        )


# ── yfinance provider ──────────────────────────────────────────────────────

_PERIOD_MAP = {
    "1mo": "1mo",
    "3mo": "3mo",
    "6mo": "6mo",
    "1y": "1y",
    "5y": "5y",
}


def _safe_float(value) -> Optional[float]:
    """Convert to float, returning None for NaN/inf/None/missing."""
    if value is None:
        return None
    try:
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _safe_int(value) -> Optional[int]:
    try:
        v = int(value)
        return v
    except (TypeError, ValueError):
        return None


class YFinanceProvider(MarketDataProvider):
    """yfinance-based market data provider.

    Wraps yfinance (Yahoo Finance).  Yahoo Finance is not a guaranteed
    public API — responses may be delayed, rate-limited, or blocked.
    Treats missing / NaN values as None, never zero.
    """

    @property
    def source_name(self) -> str:
        return "Yahoo Finance (yfinance)"

    def get_quote(self, symbol: str) -> RawQuote:
        try:
            import yfinance as yf  # type: ignore
        except ImportError:
            raise ProviderUnavailableError(
                "yfinance is not installed.  Run: pip install yfinance"
            )
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Failed to fetch quote for '{symbol}' from yfinance: {exc}"
            ) from exc

        if not info or not info.get("regularMarketPrice") and not info.get("currentPrice"):
            raise SymbolNotFoundError(
                f"Symbol '{symbol}' returned no price data from Yahoo Finance. "
                "Verify the ticker includes the exchange suffix (e.g. RELIANCE.NS for NSE)."
            )

        price = _safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
        prev_close = _safe_float(info.get("previousClose") or info.get("regularMarketPreviousClose"))
        change_abs = _safe_float(info.get("regularMarketChange"))
        change_pct = _safe_float(info.get("regularMarketChangePercent"))

        # Fallback: compute from price - prev_close
        if price is not None and prev_close is not None:
            if change_abs is None:
                change_abs = price - prev_close
            if change_pct is None and prev_close > 0:
                change_pct = ((price - prev_close) / prev_close) * 100

        ts_raw = info.get("regularMarketTime")
        ts: Optional[datetime] = None
        if ts_raw:
            try:
                ts = datetime.fromtimestamp(ts_raw, tz=timezone.utc)
            except Exception:
                pass

        exchange = info.get("exchange") or symbol.rsplit(".", 1)[-1] if "." in symbol else "UNKNOWN"
        currency = (info.get("currency") or "INR").upper()
        name = info.get("longName") or info.get("shortName") or symbol

        return RawQuote(
            symbol=symbol,
            name=name,
            exchange=exchange,
            currency=currency,
            price=price,
            previous_close=prev_close,
            price_change_abs=change_abs,
            price_change_pct=change_pct,
            timestamp=ts or datetime.now(tz=timezone.utc),
            source=self.source_name,
        )

    def get_history(
        self, symbol: str, period: str = "1y"
    ) -> Tuple[List[RawHistoryBar], str]:
        try:
            import yfinance as yf  # type: ignore
        except ImportError:
            raise ProviderUnavailableError("yfinance is not installed.")

        yf_period = _PERIOD_MAP.get(period, "1y")
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=yf_period, auto_adjust=False)
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Failed to fetch history for '{symbol}': {exc}"
            ) from exc

        if df is None or df.empty:
            raise SymbolNotFoundError(
                f"No historical data returned for '{symbol}' with period={period}."
            )

        bars: List[RawHistoryBar] = []
        for idx, row in df.iterrows():
            close_val = _safe_float(row.get("Close"))
            if close_val is None:
                continue  # skip rows with invalid close price
            adj_close = _safe_float(row.get("Adj Close"))
            bars.append(RawHistoryBar(
                date=str(idx)[:10],
                open=_safe_float(row.get("Open")),
                high=_safe_float(row.get("High")),
                low=_safe_float(row.get("Low")),
                close=close_val,
                volume=_safe_int(row.get("Volume")),
                adjusted_close=adj_close,
            ))

        # Ensure ascending date order
        bars.sort(key=lambda b: b.date)

        # Detect duplicates
        seen = set()
        deduped: List[RawHistoryBar] = []
        for b in bars:
            if b.date not in seen:
                seen.add(b.date)
                deduped.append(b)

        try:
            info = ticker.info
            currency = (info.get("currency") or "INR").upper()
        except Exception:
            currency = "INR"

        return deduped, currency

    def get_fundamentals(self, symbol: str) -> RawFundamentals:
        try:
            import yfinance as yf  # type: ignore
        except ImportError:
            raise ProviderUnavailableError("yfinance is not installed.")
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Failed to fetch fundamentals for '{symbol}': {exc}"
            ) from exc

        if not info:
            return RawFundamentals(source=self.source_name)

        # dividend_yield: yfinance returns as decimal (e.g. 0.018 = 1.8%)
        div_yield = _safe_float(info.get("dividendYield") or info.get("trailingAnnualDividendYield"))
        pe = _safe_float(info.get("trailingPE") or info.get("forwardPE"))
        pb = _safe_float(info.get("priceToBook"))
        de = _safe_float(info.get("debtToEquity"))
        if de is not None:
            de = de / 100.0  # yfinance returns 35.0 for 35%, normalise to 0.35
        mc = _safe_float(info.get("marketCap"))
        rev_growth = _safe_float(info.get("revenueGrowth"))
        earn_growth = _safe_float(info.get("earningsGrowth") or info.get("earningsQuarterlyGrowth"))

        return RawFundamentals(
            pe_ratio=pe,
            pb_ratio=pb,
            dividend_yield=div_yield,
            debt_to_equity=de,
            market_cap=mc,
            revenue_growth_yoy=rev_growth,
            earnings_growth_yoy=earn_growth,
            sector=info.get("sector"),
            industry=info.get("industry"),
            data_date=datetime.now(tz=timezone.utc).date().isoformat(),
            source=self.source_name,
        )


# ── Provider factory ────────────────────────────────────────────────────────

def _is_demo_mode() -> bool:
    return os.getenv("MARKET_DATA_DEMO_MODE", "false").strip().lower() in ("1", "true", "yes")


_provider_instance: Optional[MarketDataProvider] = None


def get_market_data_provider() -> MarketDataProvider:
    """Return the configured provider singleton.

    Demo mode is controlled by MARKET_DATA_DEMO_MODE environment variable.
    Demo mode is opt-in; production mode uses yfinance by default.
    """
    global _provider_instance  # noqa: PLW0603
    if _provider_instance is None:
        if _is_demo_mode():
            logger.info(
                "MARKET_DATA_DEMO_MODE=true — using illustrative fixture data. "
                "Demo prices are NOT real market prices."
            )
            _provider_instance = DemoMarketDataProvider()
        else:
            logger.info("Using YFinanceProvider (Yahoo Finance via yfinance).")
            _provider_instance = YFinanceProvider()
    return _provider_instance


def get_supported_demo_symbols() -> List[str]:
    """Return the list of symbols available in demo mode."""
    return list(_DEMO_UNIVERSE.keys())

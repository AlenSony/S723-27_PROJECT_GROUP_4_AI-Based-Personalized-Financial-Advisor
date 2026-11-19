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
- MARKET_DATA_DEMO_MODE=true            → use demo fixtures (no network calls)
- MARKET_QUOTE_CACHE_OPEN_SECONDS       → quote cache TTL during NSE hours (default 120)
- MARKET_QUOTE_CACHE_CLOSED_SECONDS     → quote cache TTL outside NSE hours (default 3600)
- MARKET_FUNDAMENTALS_CACHE_SECONDS     → fundamentals cache TTL (default 86400 = 24h)
- MARKET_HISTORY_CACHE_SECONDS          → optional fixed history cache TTL override
- NSE_HOLIDAYS                          → optional comma-separated YYYY-MM-DD holiday overrides
- No API key required for yfinance; Yahoo Finance may rate-limit or block.
"""

from abc import ABC, abstractmethod
from datetime import date, datetime, time as dt_time, timedelta, timezone
import hashlib
import logging
import math
import os
import random as _random
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
NSE_OPEN_TIME = dt_time(9, 15)
NSE_CLOSE_TIME = dt_time(15, 30)

# Default NSE market holidays (YYYY-MM-DD). Can be overridden or extended via
# NSE_HOLIDAYS env var (comma-separated YYYY-MM-DD strings).
_DEFAULT_NSE_HOLIDAYS: Set[str] = {
    "2026-01-26",  # Republic Day
    "2026-03-03",  # Holi
    "2026-03-26",  # Shri Ram Navami
    "2026-03-31",  # Shri Mahavir Jayanti
    "2026-04-03",  # Good Friday
    "2026-04-14",  # Dr. Baba Saheb Ambedkar Jayanti
    "2026-05-01",  # Maharashtra Day
    "2026-05-27",  # Bakri Id
    "2026-06-26",  # Muharram
    "2026-09-14",  # Ganesh Chaturthi
    "2026-10-02",  # Mahatma Gandhi Jayanti
    "2026-10-20",  # Dussehra
    "2026-11-10",  # Diwali-Balipratipada
    "2026-11-24",  # Gurunanak Jayanti
    "2026-12-25",  # Christmas
}


def get_nse_holidays() -> Set[str]:
    """Return the configured set of NSE holiday ISO date strings (YYYY-MM-DD)."""
    env_val = os.getenv("NSE_HOLIDAYS", "").strip()
    if not env_val:
        return set(_DEFAULT_NSE_HOLIDAYS)
    custom = {d.strip() for d in env_val.split(",") if d.strip()}
    return _DEFAULT_NSE_HOLIDAYS | custom


def is_nse_trading_day(d: date, holidays: Optional[Set[str]] = None) -> bool:
    """Return True if *d* is a weekday (Mon–Fri) and not an NSE holiday."""
    if d.weekday() >= 5:
        return False
    hol = holidays if holidays is not None else get_nse_holidays()
    return d.isoformat() not in hol


def is_nse_market_open(now: Optional[datetime] = None, holidays: Optional[Set[str]] = None) -> bool:
    """Return True if *now* falls within NSE regular session hours (Mon–Fri 09:15–15:30 IST)."""
    if now is None:
        now = datetime.now(tz=IST)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        now = now.astimezone(IST)

    if not is_nse_trading_day(now.date(), holidays=holidays):
        return False

    current_t = now.timetz().replace(tzinfo=None)
    return NSE_OPEN_TIME <= current_t <= NSE_CLOSE_TIME


def get_last_nse_close(now: Optional[datetime] = None, holidays: Optional[Set[str]] = None) -> datetime:
    """Return the most recent NSE session close timestamp (15:30 IST) relative to *now*."""
    if now is None:
        now = datetime.now(tz=IST)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        now = now.astimezone(IST)

    hol = holidays if holidays is not None else get_nse_holidays()
    candidate_date = now.date()

    if is_nse_trading_day(candidate_date, holidays=hol) and now.timetz().replace(tzinfo=None) >= NSE_CLOSE_TIME:
        return datetime.combine(candidate_date, NSE_CLOSE_TIME, tzinfo=IST)

    for _ in range(15):
        candidate_date -= timedelta(days=1)
        if is_nse_trading_day(candidate_date, holidays=hol):
            return datetime.combine(candidate_date, NSE_CLOSE_TIME, tzinfo=IST)

    return datetime.combine(candidate_date, NSE_CLOSE_TIME, tzinfo=IST)


def get_next_nse_close(now: Optional[datetime] = None, holidays: Optional[Set[str]] = None) -> datetime:
    """Return the next upcoming NSE session close timestamp (15:30 IST) relative to *now*."""
    if now is None:
        now = datetime.now(tz=IST)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        now = now.astimezone(IST)

    hol = holidays if holidays is not None else get_nse_holidays()
    candidate_date = now.date()

    if is_nse_trading_day(candidate_date, holidays=hol) and now.timetz().replace(tzinfo=None) < NSE_CLOSE_TIME:
        return datetime.combine(candidate_date, NSE_CLOSE_TIME, tzinfo=IST)

    for _ in range(15):
        candidate_date += timedelta(days=1)
        if is_nse_trading_day(candidate_date, holidays=hol):
            return datetime.combine(candidate_date, NSE_CLOSE_TIME, tzinfo=IST)

    return datetime.combine(candidate_date, NSE_CLOSE_TIME, tzinfo=IST)


def seconds_until_next_nse_close(now: Optional[datetime] = None, holidays: Optional[Set[str]] = None) -> float:
    """Return seconds from *now* until the next NSE session close (minimum 60s)."""
    if now is None:
        now = datetime.now(tz=IST)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        now = now.astimezone(IST)

    next_close = get_next_nse_close(now, holidays=holidays)
    return max(60.0, (next_close - now).total_seconds())


def is_data_stale(
    data_timestamp: Optional[datetime],
    now: Optional[datetime] = None,
    max_intraday_age_seconds: int = 1800,
    holidays: Optional[Set[str]] = None,
) -> bool:
    """Determine whether market data with *data_timestamp* is stale at time *now*."""
    if data_timestamp is None:
        return True

    if now is None:
        now = datetime.now(tz=IST)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        now = now.astimezone(IST)

    if data_timestamp.tzinfo is None:
        ts_ist = data_timestamp.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        ts_ist = data_timestamp.astimezone(IST)

    hol = holidays if holidays is not None else get_nse_holidays()

    if is_nse_market_open(now, holidays=hol):
        age_seconds = (now - ts_ist).total_seconds()
        return age_seconds > max_intraday_age_seconds

    last_close = get_last_nse_close(now, holidays=hol)
    effective_cutoff = last_close - timedelta(minutes=60)
    return ts_ist < effective_cutoff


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
        """Fetch latest available quote for *symbol*."""

    @abstractmethod
    def get_history(
        self,
        symbol: str,
        period: str = "1y",
    ) -> Tuple[List[RawHistoryBar], str]:
        """Fetch historical OHLCV bars for *symbol*."""

    @abstractmethod
    def get_fundamentals(self, symbol: str) -> RawFundamentals:
        """Fetch fundamental metrics for *symbol*."""

    def get_batch_history(
        self,
        symbols: List[str],
        period: str = "1y",
    ) -> Dict[str, Tuple[List[RawHistoryBar], str]]:
        """Fetch historical OHLCV bars for multiple *symbols* at once.

        Default implementation falls back to per-symbol ``get_history()``.
        Subclasses (such as ``YFinanceProvider``) override this with a single
        batch download.
        """
        results: Dict[str, Tuple[List[RawHistoryBar], str]] = {}
        for sym in symbols:
            try:
                results[sym] = self.get_history(sym, period=period)
            except Exception as e:
                logger.warning("Batch history fallback failed for %s: %s", sym, e)
        return results


# ── Demo provider (fixture-based, never returns live data) ──────────────────

_DEMO_EQUITY_UNIVERSE: Dict[str, Dict[str, Any]] = {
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
    "GOLDBEES.NS": {
        "name": "Nippon India ETF Gold BeES",
        "exchange": "NSE",
        "currency": "INR",
        "price": 64.80,
        "previous_close": 64.35,
        "price_change_abs": 0.45,
        "price_change_pct": 0.70,
        "sector": "Commodity ETF",
        "pe_ratio": None,
        "pb_ratio": None,
        "dividend_yield": 0.0,
        "market_cap": 120_000_000_000,
        "debt_to_equity": None,
    },
    "LIQUIDBEES.NS": {
        "name": "Nippon India ETF Liquid BeES",
        "exchange": "NSE",
        "currency": "INR",
        "price": 1000.00,
        "previous_close": 1000.00,
        "price_change_abs": 0.00,
        "price_change_pct": 0.01,
        "sector": "Debt ETF",
        "pe_ratio": None,
        "pb_ratio": None,
        "dividend_yield": 0.062,
        "market_cap": 95_000_000_000,
        "debt_to_equity": None,
    },
    "MID150BEES.NS": {
        "name": "Nippon India ETF Nifty Midcap 150 BeES",
        "exchange": "NSE",
        "currency": "INR",
        "price": 215.40,
        "previous_close": 213.10,
        "price_change_abs": 2.30,
        "price_change_pct": 1.08,
        "sector": "Midcap ETF",
        "pe_ratio": 31.0,
        "pb_ratio": 4.2,
        "dividend_yield": 0.006,
        "market_cap": 65_000_000_000,
        "debt_to_equity": None,
    },
}

_DEMO_INDEX_FIXTURES: Dict[str, Dict[str, Any]] = {
    "^NSEI": {
        "name": "NIFTY 50 (Demo Illustrative)",
        "exchange": "NSI",
        "currency": "INR",
        "price": 24350.75,
        "previous_close": 24210.50,
        "price_change_abs": 140.25,
        "price_change_pct": 0.58,
        "sector": None,
        "pe_ratio": None,
        "pb_ratio": None,
        "dividend_yield": None,
        "market_cap": None,
        "debt_to_equity": None,
    },
    "^INDIAVIX": {
        "name": "INDIA VIX (Demo Illustrative)",
        "exchange": "NSI",
        "currency": "INR",
        "price": 14.25,
        "previous_close": 14.60,
        "price_change_abs": -0.35,
        "price_change_pct": -2.40,
        "sector": None,
        "pe_ratio": None,
        "pb_ratio": None,
        "dividend_yield": None,
        "market_cap": None,
        "debt_to_equity": None,
    },
}

_DEMO_UNIVERSE: Dict[str, Dict[str, Any]] = {
    **_DEMO_EQUITY_UNIVERSE,
    **_DEMO_INDEX_FIXTURES,
}


def _recent_business_days(n_bars: int, end_date: Optional[date] = None) -> List[date]:
    """Return *n_bars* chronologically sorted trading days (Mon–Fri, non-holiday)
    ending on or before *end_date* (defaults to today in IST).
    """
    if end_date is None:
        end_date = datetime.now(tz=IST).date()
    holidays = get_nse_holidays()
    days: List[date] = []
    curr = end_date
    while len(days) < n_bars:
        if is_nse_trading_day(curr, holidays=holidays):
            days.append(curr)
        curr -= timedelta(days=1)
    days.reverse()
    return days


def _synthetic_history(
    seed_price: float,
    n_bars: int = 252,
    symbol: str = "",
    end_date: Optional[date] = None,
) -> List[RawHistoryBar]:
    """Generate deterministic synthetic price bars for demo mode."""
    if symbol:
        seed_int = int(hashlib.sha256(f"{symbol}:{seed_price}".encode("utf-8")).hexdigest()[:16], 16)
    else:
        seed_int = int(round(seed_price * 10000))
    rng = _random.Random(seed_int)

    trading_days = _recent_business_days(n_bars, end_date=end_date)

    raw_bars: List[Tuple[date, float, float, float, float, int]] = []
    price = seed_price * 0.80
    for d in trading_days:
        daily_return = rng.gauss(0.0009, 0.008)
        open_p = price
        close_p = max(1.0, price * (1.0 + daily_return))
        high_p = max(open_p, close_p) * (1.0 + abs(rng.gauss(0, 0.003)))
        low_p = min(open_p, close_p) * (1.0 - abs(rng.gauss(0, 0.003)))
        vol = int(rng.uniform(500_000, 5_000_000))
        raw_bars.append((d, open_p, high_p, low_p, close_p, vol))
        price = close_p

    last_close = raw_bars[-1][4] if raw_bars else seed_price
    scale = (seed_price / last_close) if last_close > 0 else 1.0

    bars: List[RawHistoryBar] = []
    for i, (d, open_p, high_p, low_p, close_p, vol) in enumerate(raw_bars):
        if i == len(raw_bars) - 1:
            s_close = round(seed_price, 2)
        else:
            s_close = round(close_p * scale, 2)
        s_open = round(open_p * scale, 2)
        s_high = round(max(s_open, s_close, high_p * scale), 2)
        s_low = round(min(s_open, s_close, low_p * scale), 2)
        bars.append(RawHistoryBar(
            date=d.strftime("%Y-%m-%d"),
            open=s_open,
            high=s_high,
            low=s_low,
            close=s_close,
            volume=vol,
            adjusted_close=s_close,
        ))
    return bars


_DEMO_HISTORY_CACHE: Dict[Tuple[str, str], List[RawHistoryBar]] = {}


def _get_demo_history(symbol: str, seed_price: float, period: str) -> List[RawHistoryBar]:
    today_iso = datetime.now(tz=IST).date().isoformat()
    cache_key = (symbol, today_iso)
    if cache_key not in _DEMO_HISTORY_CACHE:
        _DEMO_HISTORY_CACHE[cache_key] = _synthetic_history(
            seed_price=seed_price,
            n_bars=252,
            symbol=symbol,
        )
    all_bars = _DEMO_HISTORY_CACHE[cache_key]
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
        if value is None:
            return None
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return None
        return int(f)
    except (TypeError, ValueError):
        return None


def _resolve_exchange(info: Dict[str, Any], symbol: str) -> str:
    """Resolve exchange code from yfinance info or symbol suffix without operator-precedence bug."""
    ex = info.get("exchange")
    if ex:
        return str(ex)
    if "." in symbol:
        return symbol.rsplit(".", 1)[-1]
    return "UNKNOWN"


def _normalise_dividend_yield_unit(
    dividend_yield_raw: Optional[float],
    trailing_dividend_yield_raw: Optional[float] = None,
) -> Optional[float]:
    """Defensively normalise yfinance dividend yield to a decimal fraction (e.g. 0.018 for 1.8%)."""
    dy = _safe_float(dividend_yield_raw)
    tdy = _safe_float(trailing_dividend_yield_raw)

    candidate = dy if dy is not None else tdy
    if candidate is None or candidate < 0:
        return None
    if candidate > 0.5:
        if tdy is not None and 0 < tdy <= 0.5 and abs((candidate / 100.0) - tdy) < 0.02:
            return tdy
        return round(candidate / 100.0, 6)
    return candidate


def _extract_bars_from_df(df: Any) -> List[RawHistoryBar]:
    """Convert a single-symbol OHLCV DataFrame into sorted, deduplicated RawHistoryBar objects."""
    if df is None or getattr(df, "empty", True):
        return []

    bars: List[RawHistoryBar] = []
    for idx, row in df.iterrows():
        close_val = _safe_float(row.get("Close"))
        if close_val is None:
            continue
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

    bars.sort(key=lambda b: b.date)
    seen: Set[str] = set()
    deduped: List[RawHistoryBar] = []
    for b in bars:
        if b.date not in seen:
            seen.add(b.date)
            deduped.append(b)
    return deduped


class YFinanceProvider(MarketDataProvider):
    """yfinance-based market data provider with multi-tier TTL caching and batch downloads.

    Cache tiers (all env-configurable):
    - Fundamentals (`ticker.info`): ``MARKET_FUNDAMENTALS_CACHE_SECONDS`` (default 86400s = 24h)
    - History (`yf.download` / `ticker.history`): cached until next NSE close (`15:30 IST`),
      or ``MARKET_HISTORY_CACHE_SECONDS`` if explicitly set.
    - Quotes (`fast_info` / `info`): ``MARKET_QUOTE_CACHE_OPEN_SECONDS`` (default 120s in market hours)
      and ``MARKET_QUOTE_CACHE_CLOSED_SECONDS`` (default 3600s outside market hours).
    """

    def __init__(
        self,
        info_cache_ttl: Optional[int] = None,
        quote_open_ttl: Optional[int] = None,
        quote_closed_ttl: Optional[int] = None,
        history_ttl: Optional[int] = None,
    ):
        self._fundamentals_ttl = (
            info_cache_ttl
            if info_cache_ttl is not None
            else int(os.getenv("MARKET_FUNDAMENTALS_CACHE_SECONDS", os.getenv("MARKET_DATA_CACHE_SECONDS", "86400")))
        )
        self._quote_open_ttl = (
            quote_open_ttl
            if quote_open_ttl is not None
            else int(os.getenv("MARKET_QUOTE_CACHE_OPEN_SECONDS", os.getenv("MARKET_DATA_CACHE_SECONDS", "120")))
        )
        self._quote_closed_ttl = (
            quote_closed_ttl
            if quote_closed_ttl is not None
            else int(os.getenv("MARKET_QUOTE_CACHE_CLOSED_SECONDS", "3600"))
        )
        env_hist_ttl = os.getenv("MARKET_HISTORY_CACHE_SECONDS", "").strip()
        self._fixed_history_ttl: Optional[int] = (
            history_ttl if history_ttl is not None else (int(env_hist_ttl) if env_hist_ttl else None)
        )

        self._lock = threading.RLock()
        # symbol -> (expires_at_monotonic, info_dict)
        self._info_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        # symbol -> (expires_at_monotonic, RawQuote)
        self._quote_cache: Dict[str, Tuple[float, RawQuote]] = {}
        # (symbol, period) -> (expires_at_monotonic, (bars, currency))
        self._history_cache: Dict[Tuple[str, str], Tuple[float, Tuple[List[RawHistoryBar], str]]] = {}
        # symbol -> (expires_at_monotonic, RawFundamentals)
        self._fundamentals_cache: Dict[str, Tuple[float, RawFundamentals]] = {}

    @property
    def source_name(self) -> str:
        return "Yahoo Finance (yfinance)"

    def _current_quote_ttl(self, now: Optional[datetime] = None) -> float:
        return float(self._quote_open_ttl if is_nse_market_open(now) else self._quote_closed_ttl)

    def _current_history_ttl(self, now: Optional[datetime] = None) -> float:
        if self._fixed_history_ttl is not None:
            return float(self._fixed_history_ttl)
        return seconds_until_next_nse_close(now)

    def _get_ticker_and_info(self, symbol: str, require_info: bool = True) -> Tuple[Any, Dict[str, Any]]:
        """Return (yf.Ticker(symbol), info_dict), caching ticker.info per symbol for 24h."""
        try:
            import yfinance as yf  # type: ignore
        except ImportError as exc:
            raise ProviderUnavailableError(
                "yfinance is not installed.  Run: pip install yfinance"
            ) from exc

        try:
            ticker = yf.Ticker(symbol)
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Failed to initialise yfinance Ticker for '{symbol}': {exc}"
            ) from exc

        now = time.monotonic()
        with self._lock:
            cached_entry = self._info_cache.get(symbol)
            if cached_entry and now < cached_entry[0]:
                return ticker, cached_entry[1]

        if not require_info:
            return ticker, {}

        try:
            info = ticker.info or {}
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Failed to fetch info for '{symbol}' from yfinance: {exc}"
            ) from exc

        with self._lock:
            self._info_cache[symbol] = (now + self._fundamentals_ttl, info)
        return ticker, info

    def _try_fast_info_quote(self, ticker: Any, symbol: str, cached_info: Dict[str, Any]) -> Optional[RawQuote]:
        """Attempt to build a quote using yfinance's lightweight ``fast_info`` property
        (or cached history + cached info) before falling back to a full ``ticker.info`` call.
        """
        try:
            fi = getattr(ticker, "fast_info", None)
            if fi is None:
                return None
            # Avoid MagicMock auto-attributes in unit tests unless fast_info is a dict or real FastInfo
            if hasattr(fi, "_mock_name") and not isinstance(fi, dict):
                return None

            def _fi_get(key: str, attr: Optional[str] = None):
                if isinstance(fi, dict):
                    return fi.get(key)
                if hasattr(fi, "get"):
                    try:
                        val = fi.get(key)
                        if val is not None:
                            return val
                    except Exception:
                        pass
                return getattr(fi, attr or key, None)

            price = _safe_float(_fi_get("lastPrice", "last_price"))
            prev_close = _safe_float(_fi_get("previousClose", "previous_close"))
            if price is None:
                return None

            change_abs: Optional[float] = None
            change_pct: Optional[float] = None
            if prev_close is not None and prev_close > 0:
                change_abs = round(price - prev_close, 4)
                change_pct = round(((price - prev_close) / prev_close) * 100.0, 4)

            exchange = (
                str(_fi_get("exchange") or "")
                or _resolve_exchange(cached_info, symbol)
            )
            currency = str(_fi_get("currency") or cached_info.get("currency") or "INR").upper()
            name = (
                cached_info.get("longName")
                or cached_info.get("shortName")
                or symbol
            )
            return RawQuote(
                symbol=symbol,
                name=name,
                exchange=exchange,
                currency=currency,
                price=price,
                previous_close=prev_close,
                price_change_abs=change_abs,
                price_change_pct=change_pct,
                timestamp=datetime.now(tz=timezone.utc),
                source=self.source_name,
            )
        except Exception:
            return None

    def get_quote(self, symbol: str) -> RawQuote:
        now = time.monotonic()
        with self._lock:
            cached_q = self._quote_cache.get(symbol)
            if cached_q and now < cached_q[0]:
                return cached_q[1]

        ticker, cached_info = self._get_ticker_and_info(symbol, require_info=False)

        # Try fast_info first if we already have cached metadata (name/sector)
        if cached_info:
            fast_q = self._try_fast_info_quote(ticker, symbol, cached_info)
            if fast_q is not None:
                with self._lock:
                    self._quote_cache[symbol] = (now + self._current_quote_ttl(), fast_q)
                return fast_q

        # Otherwise fetch/use cached ticker.info (which also warms the 24h fundamentals cache)
        _, info = self._get_ticker_and_info(symbol, require_info=True)

        if not info or (not info.get("regularMarketPrice") and not info.get("currentPrice")):
            # Last resort: check if fast_info has a price even when info didn't
            fast_q = self._try_fast_info_quote(ticker, symbol, info or {})
            if fast_q is not None:
                with self._lock:
                    self._quote_cache[symbol] = (now + self._current_quote_ttl(), fast_q)
                return fast_q
            raise SymbolNotFoundError(
                f"Symbol '{symbol}' returned no price data from Yahoo Finance. "
                "Verify the ticker includes the exchange suffix (e.g. RELIANCE.NS for NSE)."
            )

        price = _safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
        prev_close = _safe_float(info.get("previousClose") or info.get("regularMarketPreviousClose"))
        change_abs = _safe_float(info.get("regularMarketChange"))
        change_pct = _safe_float(info.get("regularMarketChangePercent"))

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

        exchange = _resolve_exchange(info, symbol)
        currency = (info.get("currency") or "INR").upper()
        name = info.get("longName") or info.get("shortName") or symbol

        quote = RawQuote(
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
        with self._lock:
            self._quote_cache[symbol] = (now + self._current_quote_ttl(), quote)
        return quote

    def get_history(
        self, symbol: str, period: str = "1y"
    ) -> Tuple[List[RawHistoryBar], str]:
        yf_period = _PERIOD_MAP.get(period, "1y")
        cache_key = (symbol, yf_period)
        now = time.monotonic()

        with self._lock:
            cached_h = self._history_cache.get(cache_key)
            if cached_h and now < cached_h[0]:
                return cached_h[1]

        ticker, cached_info = self._get_ticker_and_info(symbol, require_info=False)
        try:
            df = ticker.history(period=yf_period, auto_adjust=False)
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Failed to fetch history for '{symbol}': {exc}"
            ) from exc

        deduped = _extract_bars_from_df(df)
        if not deduped:
            raise SymbolNotFoundError(
                f"No historical data returned for '{symbol}' with period={period}."
            )

        currency = (cached_info.get("currency") or "INR").upper() if cached_info else "INR"
        result = (deduped, currency)
        with self._lock:
            self._history_cache[cache_key] = (now + self._current_history_ttl(), result)
        return result

    def get_batch_history(
        self,
        symbols: List[str],
        period: str = "1y",
    ) -> Dict[str, Tuple[List[RawHistoryBar], str]]:
        """Download OHLCV history for *symbols* in a single batched ``yf.download`` call."""
        if not symbols:
            return {}

        yf_period = _PERIOD_MAP.get(period, "1y")
        now = time.monotonic()
        results: Dict[str, Tuple[List[RawHistoryBar], str]] = {}
        missing_symbols: List[str] = []

        with self._lock:
            for sym in symbols:
                cached_h = self._history_cache.get((sym, yf_period))
                if cached_h and now < cached_h[0]:
                    results[sym] = cached_h[1]
                else:
                    missing_symbols.append(sym)

        if not missing_symbols:
            return results

        try:
            import yfinance as yf  # type: ignore
        except ImportError as exc:
            raise ProviderUnavailableError("yfinance is not installed.") from exc

        download_fn = getattr(yf, "download", None)
        if callable(download_fn):
            try:
                batch_df = download_fn(
                    tickers=missing_symbols,
                    period=yf_period,
                    group_by="ticker",
                    auto_adjust=False,
                    threads=True,
                    progress=False,
                )
                if batch_df is not None and not getattr(batch_df, "empty", True):
                    ttl = self._current_history_ttl()
                    if len(missing_symbols) == 1:
                        sym = missing_symbols[0]
                        # Handle both MultiIndex and flat DataFrame for 1 symbol
                        sub_df = batch_df[sym] if hasattr(batch_df, "columns") and sym in getattr(batch_df.columns, "levels", [[]])[0] else batch_df
                        bars = _extract_bars_from_df(sub_df)
                        if bars:
                            entry = (bars, "INR")
                            results[sym] = entry
                            with self._lock:
                                self._history_cache[(sym, yf_period)] = (now + ttl, entry)
                    else:
                        top_cols = set(batch_df.columns.get_level_values(0)) if hasattr(batch_df.columns, "get_level_values") else set()
                        for sym in missing_symbols:
                            if sym in top_cols:
                                sub_df = batch_df[sym]
                                bars = _extract_bars_from_df(sub_df)
                                if bars:
                                    entry = (bars, "INR")
                                    results[sym] = entry
                                    with self._lock:
                                        self._history_cache[(sym, yf_period)] = (now + ttl, entry)
            except Exception as e:
                logger.warning("Batch yf.download failed (%s); falling back to per-symbol history.", e)

        # Fallback for any symbols not populated by yf.download
        for sym in missing_symbols:
            if sym not in results:
                try:
                    results[sym] = self.get_history(sym, period=yf_period)
                except Exception as e:
                    logger.warning("History fallback failed for %s: %s", sym, e)

        return results

    def get_fundamentals(self, symbol: str) -> RawFundamentals:
        now = time.monotonic()
        with self._lock:
            cached_f = self._fundamentals_cache.get(symbol)
            if cached_f and now < cached_f[0]:
                return cached_f[1]

        _, info = self._get_ticker_and_info(symbol, require_info=True)

        if not info:
            empty_fund = RawFundamentals(source=self.source_name)
            return empty_fund

        div_yield = _normalise_dividend_yield_unit(
            info.get("dividendYield"),
            info.get("trailingAnnualDividendYield"),
        )
        pe = _safe_float(info.get("trailingPE") or info.get("forwardPE"))
        pb = _safe_float(info.get("priceToBook"))
        de = _safe_float(info.get("debtToEquity"))
        if de is not None:
            de = de / 100.0  # yfinance returns 35.0 for 35%, normalise to 0.35
        mc = _safe_float(info.get("marketCap"))
        rev_growth = _safe_float(info.get("revenueGrowth"))
        earn_growth = _safe_float(info.get("earningsGrowth") or info.get("earningsQuarterlyGrowth"))

        fundamentals = RawFundamentals(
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
        with self._lock:
            self._fundamentals_cache[symbol] = (now + self._fundamentals_ttl, fundamentals)
        return fundamentals


# ── Provider factory ────────────────────────────────────────────────────────

def _is_demo_mode() -> bool:
    for var in ("MARKET_DATA_DEMO_MODE", "INVESTMENT_ANALYSIS_DEMO_MODE"):
        if os.getenv(var, "false").strip().lower() in ("1", "true", "yes"):
            return True
    return False


_provider_instance: Optional[MarketDataProvider] = None


def get_market_data_provider() -> MarketDataProvider:
    """Return the configured provider singleton."""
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
    """Return the list of equity candidate symbols available in demo mode."""
    return list(_DEMO_EQUITY_UNIVERSE.keys())
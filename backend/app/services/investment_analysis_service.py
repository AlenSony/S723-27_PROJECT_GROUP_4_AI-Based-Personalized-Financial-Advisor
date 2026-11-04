"""
Investment Analysis Service — candidate scanner and analysis orchestrator.

This module is the main analysis pipeline.  It:
1. Iterates over a configured symbol universe.
2. For each symbol: fetches quote + history + fundamentals from the provider.
3. Validates and normalises data.
4. Computes technical indicators.
5. Computes the opportunity score.
6. Builds CandidateSummary and TickerAnalysis objects.
7. Returns partial results with warnings when some symbols fail.

A single failed symbol does NOT abort the entire scan.

Nifty 50 coverage
-----------------
The configured universe is a subset of Nifty 50 with NSE suffix (.NS).
Not all symbols may return reliable data from yfinance at all times.
The ``candidates_attempted`` field in the scan result reflects actual coverage.

Configuration
-------------
MARKET_DATA_DEMO_MODE=true       — use demo fixtures
MARKET_UNIVERSE_SYMBOLS          — comma-separated overrides (optional)
MARKET_SCAN_CACHE_SECONDS        — seconds before a cached scan is considered
                                   stale (default 300)
"""

import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from app.services.market_data_service import (
    MarketDataError,
    ProviderUnavailableError,
    SymbolNotFoundError,
    get_market_data_provider,
    get_supported_demo_symbols,
    _is_demo_mode,
)
from app.services.technical_analysis import compute_all_indicators
from app.services.scoring_engine import (
    compute_opportunity_score,
    classify_risk_level,
    build_key_signals,
)
from app.models.market_analysis import (
    CandidateSummary,
    DataQuality,
    FundamentalsData,
    PriceHistoryResponse,
    PriceObservation,
    RiskLevel,
    ScanStatus,
    ScoreBreakdown,
    ScoreComponent,
    TickerAnalysis,
    TechnicalIndicators,
)

logger = logging.getLogger(__name__)

# ── Universe configuration ──────────────────────────────────────────────────

# Core Nifty 50 symbols (NSE suffix).  Subset chosen for reliable yfinance coverage.
_DEFAULT_NIFTY50_UNIVERSE = [
    "RELIANCE.NS",
    "TCS.NS",
    "HDFCBANK.NS",
    "INFY.NS",
    "ICICIBANK.NS",
    "HINDUNILVR.NS",
    "HDFC.NS",
    "SBIN.NS",
    "BAJFINANCE.NS",
    "BHARTIARTL.NS",
    "KOTAKBANK.NS",
    "LT.NS",
    "ASIANPAINT.NS",
    "AXISBANK.NS",
    "MARUTI.NS",
]

_BENCHMARK_SYMBOL = "^NSEI"       # Nifty 50 index
_BENCHMARK_NAME = "NIFTY 50"
_DEFAULT_SCAN_CACHE_SECONDS = int(os.getenv("MARKET_SCAN_CACHE_SECONDS", "300"))


def _get_universe() -> List[str]:
    """Return the configured symbol universe."""
    env_override = os.getenv("MARKET_UNIVERSE_SYMBOLS", "").strip()
    if env_override:
        return [s.strip().upper() for s in env_override.split(",") if s.strip()]
    if _is_demo_mode():
        return get_supported_demo_symbols()
    return _DEFAULT_NIFTY50_UNIVERSE


# ── In-memory scan cache ────────────────────────────────────────────────────
# Simple TTL cache.  Survives only for the process lifetime (not across restarts).

class _ScanCache:
    def __init__(self):
        self._result: Optional[Dict] = None
        self._timestamp: float = 0.0
        self._status: ScanStatus = ScanStatus.IDLE
        self._scan_id: Optional[str] = None

    def is_fresh(self) -> bool:
        return (
            self._result is not None
            and (time.monotonic() - self._timestamp) < _DEFAULT_SCAN_CACHE_SECONDS
        )

    def store(self, scan_id: str, result: Dict) -> None:
        self._scan_id = scan_id
        self._result = result
        self._timestamp = time.monotonic()
        self._status = ScanStatus.COMPLETED

    def get(self) -> Optional[Dict]:
        return self._result

    def scan_id(self) -> Optional[str]:
        return self._scan_id

    def status(self) -> ScanStatus:
        return self._status

    def set_status(self, status: ScanStatus) -> None:
        self._status = status

    def age_seconds(self) -> Optional[float]:
        if self._result is None:
            return None
        return time.monotonic() - self._timestamp


_scan_cache = _ScanCache()


# ── Data quality helpers ────────────────────────────────────────────────────

def _assess_data_quality(
    n_bars: int,
    has_fundamentals: bool,
    warnings: List[str],
) -> DataQuality:
    if n_bars == 0:
        return DataQuality.UNAVAILABLE
    if warnings:
        if any("stale" in w.lower() for w in warnings):
            return DataQuality.STALE
        return DataQuality.PARTIAL
    if n_bars < 20:
        return DataQuality.PARTIAL
    return DataQuality.GOOD if has_fundamentals else DataQuality.PARTIAL


def _build_pydantic_technicals(raw: dict) -> TechnicalIndicators:
    return TechnicalIndicators(
        sma_20=raw.get("sma_20"),
        sma_50=raw.get("sma_50"),
        sma_200=raw.get("sma_200"),
        rsi_14=raw.get("rsi_14"),
        price_change_1m_pct=raw.get("price_change_1m_pct"),
        price_change_3m_pct=raw.get("price_change_3m_pct"),
        price_change_6m_pct=raw.get("price_change_6m_pct"),
        price_change_1y_pct=raw.get("price_change_1y_pct"),
        volatility_30d_annualised=raw.get("volatility_30d_annualised"),
        above_sma_20=raw.get("above_sma_20"),
        above_sma_50=raw.get("above_sma_50"),
        above_sma_200=raw.get("above_sma_200"),
        observations_used=raw.get("observations_used", 0),
        computed_at=raw.get("computed_at"),
    )


def _build_pydantic_fundamentals(raw_fund) -> FundamentalsData:
    return FundamentalsData(
        pe_ratio=raw_fund.pe_ratio,
        pb_ratio=raw_fund.pb_ratio,
        dividend_yield=raw_fund.dividend_yield,
        debt_to_equity=raw_fund.debt_to_equity,
        market_cap=raw_fund.market_cap,
        revenue_growth_yoy=raw_fund.revenue_growth_yoy,
        earnings_growth_yoy=raw_fund.earnings_growth_yoy,
        sector=raw_fund.sector,
        industry=raw_fund.industry,
        data_date=raw_fund.data_date,
        source=raw_fund.source,
    )


def _build_pydantic_score(score_dict: dict) -> ScoreBreakdown:
    components = [
        ScoreComponent(
            name=c["name"],
            value=c.get("value"),
            raw_value=c.get("raw_value"),
            weight=c["weight"],
            direction=c["direction"],
            description=c["description"],
        )
        for c in score_dict.get("components", [])
    ]
    return ScoreBreakdown(
        total_score=score_dict.get("total_score"),
        components=components,
        model_version=score_dict.get("model_version", "v1.0"),
        sufficient_data=score_dict.get("sufficient_data", False),
        missing_inputs=score_dict.get("missing_inputs", []),
        computed_at=score_dict.get("computed_at"),
    )


# ── Single-ticker analysis ──────────────────────────────────────────────────

def _analyse_single_ticker(symbol: str, provider, scan_id: str) -> Tuple[Optional[CandidateSummary], Optional[TickerAnalysis], List[str]]:
    """Analyse one ticker.  Returns (summary, full_analysis, warnings).

    On failure returns (None, None, error_messages).
    """
    warnings: List[str] = []
    is_demo = _is_demo_mode()
    if is_demo:
        warnings.append("DEMO MODE: prices are illustrative, not real market data.")

    # 1. Fetch quote
    try:
        quote = provider.get_quote(symbol)
    except SymbolNotFoundError as e:
        return None, None, [f"Symbol not found: {e}"]
    except ProviderUnavailableError as e:
        return None, None, [f"Provider unavailable: {e}"]
    except MarketDataError as e:
        return None, None, [f"Market data error: {e}"]
    except Exception as e:
        logger.exception("Unexpected error fetching quote for %s", symbol)
        return None, None, [f"Unexpected error fetching quote for {symbol}: {e}"]

    if quote.price is None:
        return None, None, [f"No valid price returned for {symbol}."]

    # 2. Fetch history (1 year for indicator calculation)
    bars: List = []
    history_currency = quote.currency
    try:
        bars, history_currency = provider.get_history(symbol, period="1y")
    except (SymbolNotFoundError, ProviderUnavailableError, MarketDataError) as e:
        warnings.append(f"Historical data unavailable: {e}")
    except Exception as e:
        logger.exception("Unexpected error fetching history for %s", symbol)
        warnings.append(f"Unexpected error fetching history for {symbol}: {e}")

    closes = [b.close for b in bars if b.close is not None]

    # 3. Compute technical indicators
    tech_raw = compute_all_indicators(closes)
    technicals = _build_pydantic_technicals(tech_raw)

    if len(closes) < 20:
        warnings.append(f"Only {len(closes)} valid price observations available; "
                        "some indicators could not be computed.")

    # 4. Fetch fundamentals
    fund_data = None
    try:
        raw_fund = provider.get_fundamentals(symbol)
        fund_data = _build_pydantic_fundamentals(raw_fund)
    except (SymbolNotFoundError, ProviderUnavailableError, MarketDataError) as e:
        warnings.append(f"Fundamentals unavailable: {e}")
    except Exception as e:
        logger.exception("Unexpected error fetching fundamentals for %s", symbol)
        warnings.append(f"Unexpected error fetching fundamentals: {e}")

    # 5. Compute opportunity score
    score_dict = compute_opportunity_score(
        rsi_14=technicals.rsi_14,
        above_sma_50=technicals.above_sma_50,
        above_sma_200=technicals.above_sma_200,
        price_change_3m_pct=technicals.price_change_3m_pct,
        pe_ratio=fund_data.pe_ratio if fund_data else None,
        dividend_yield=fund_data.dividend_yield if fund_data else None,
    )
    score = _build_pydantic_score(score_dict)

    if not score.sufficient_data:
        warnings.append(
            "Opportunity score could not be computed due to insufficient data. "
            f"Missing: {', '.join(score.missing_inputs)}"
        )

    # 6. Risk level from volatility
    risk_str = classify_risk_level(technicals.volatility_30d_annualised)
    risk_level = RiskLevel(risk_str)

    # 7. Data quality
    has_fundamentals = fund_data is not None
    data_quality = _assess_data_quality(len(closes), has_fundamentals, warnings)

    # 8. Key signals
    key_signals = build_key_signals(
        score_dict.get("components", []),
        tech_raw,
        {"pe_ratio": fund_data.pe_ratio if fund_data else None,
         "dividend_yield": fund_data.dividend_yield if fund_data else None},
    )

    # 9. Build analysis narrative
    supporting: List[str] = []
    counter: List[str] = []
    key_risks: List[str] = []

    if technicals.above_sma_200 is True:
        supporting.append("Price is above the 200-day moving average (long-term uptrend).")
    elif technicals.above_sma_200 is False:
        counter.append("Price is below the 200-day moving average (long-term downtrend).")

    if technicals.rsi_14 is not None:
        if technicals.rsi_14 < 35:
            supporting.append(f"RSI ({technicals.rsi_14:.1f}) indicates oversold conditions.")
        elif technicals.rsi_14 > 70:
            counter.append(f"RSI ({technicals.rsi_14:.1f}) indicates overbought conditions.")

    if technicals.price_change_3m_pct is not None:
        if technicals.price_change_3m_pct > 10:
            supporting.append(f"Strong 3-month price return of +{technicals.price_change_3m_pct:.1f}%.")
        elif technicals.price_change_3m_pct < -10:
            counter.append(f"Weak 3-month price return of {technicals.price_change_3m_pct:.1f}%.")

    if fund_data and fund_data.pe_ratio is not None:
        if fund_data.pe_ratio <= 0:
            counter.append(f"Negative P/E ratio ({fund_data.pe_ratio:.1f}) — company reporting losses.")
            key_risks.append("Company currently reporting net losses based on trailing earnings.")
        elif fund_data.pe_ratio > 40:
            counter.append(f"Elevated P/E ratio ({fund_data.pe_ratio:.1f}) — stretched valuation.")

    if risk_level in (RiskLevel.HIGH, RiskLevel.VERY_HIGH):
        key_risks.append(
            f"High annualised volatility ({(technicals.volatility_30d_annualised or 0) * 100:.1f}%) "
            "indicates elevated price risk."
        )

    key_risks.append("Past performance is not indicative of future results.")
    key_risks.append("This analysis is informational only, not investment advice.")

    now = datetime.now(tz=timezone.utc)

    summary = CandidateSummary(
        symbol=symbol,
        name=quote.name,
        exchange=quote.exchange,
        currency=quote.currency,
        latest_price=quote.price,
        price_change_pct=quote.price_change_pct,
        price_change_period="1D",
        opportunity_score=score.total_score,
        risk_level=risk_level,
        sector=fund_data.sector if fund_data else None,
        key_signals=key_signals,
        warnings=warnings[:3],  # cap card warnings
        data_quality=data_quality,
        last_updated=now,
        data_timestamp=quote.timestamp,
    )

    analysis = TickerAnalysis(
        symbol=symbol,
        name=quote.name,
        exchange=quote.exchange,
        currency=quote.currency,
        latest_price=quote.price,
        price_change_abs=quote.price_change_abs,
        price_change_pct=quote.price_change_pct,
        price_change_period="1D",
        data_timestamp=quote.timestamp,
        data_source=quote.source,
        technicals=technicals,
        fundamentals=fund_data,
        score=score,
        opportunity_summary=(
            f"Opportunity score: {score.total_score:.0f}/100 "
            f"({'Insufficient data' if not score.sufficient_data else 'based on ' + str(len(score.components) - len(score.missing_inputs)) + ' signals'}). "
            "This score reflects available quantitative signals and does not constitute "
            "a recommendation to buy, sell, or hold this instrument."
        ) if score.total_score is not None else (
            "Opportunity score unavailable due to insufficient data."
        ),
        supporting_evidence=supporting,
        counter_evidence=counter,
        key_risks=key_risks,
        data_quality_warnings=warnings,
        suitability_status="unavailable",
        suitability_notes=[
            "Personalised suitability assessment requires a completed risk questionnaire. "
            "Complete the risk profile in the app to see suitability information."
        ],
        data_quality=data_quality,
        scan_id=scan_id,
        analysis_timestamp=now,
    )

    return summary, analysis, warnings


# ── Benchmark fetching ──────────────────────────────────────────────────────

def _fetch_benchmark() -> Dict:
    """Fetch Nifty 50 benchmark data.  Returns dict with partial data on failure."""
    provider = get_market_data_provider()
    benchmark_symbol = "^NSEI" if not _is_demo_mode() else "RELIANCE.NS"
    try:
        quote = provider.get_quote(benchmark_symbol)
        return {
            "symbol": benchmark_symbol,
            "name": _BENCHMARK_NAME,
            "latest_value": quote.price,
            "change_pct": quote.price_change_pct,
            "change_period": "1D",
            "data_timestamp": quote.timestamp,
            "currency": "INR",
        }
    except Exception as e:
        logger.warning("Failed to fetch benchmark %s: %s", benchmark_symbol, e)
        return {
            "symbol": benchmark_symbol,
            "name": _BENCHMARK_NAME,
            "latest_value": None,
            "change_pct": None,
            "change_period": None,
            "data_timestamp": None,
            "currency": "INR",
        }


# ── Main scan function ──────────────────────────────────────────────────────

def run_market_scan(force: bool = False) -> Dict:
    """Run analysis over the configured universe.

    Returns a dict with keys:
      scan_id, status, candidates (list of dicts), benchmark (dict),
      scan_warnings, started_at, completed_at,
      candidates_attempted, candidates_succeeded, candidates_failed,
      is_demo_mode.

    Uses in-memory cache unless *force* is True or cache is stale.
    """
    if not force and _scan_cache.is_fresh():
        cached = _scan_cache.get()
        if cached:
            logger.debug("Returning cached scan result (scan_id=%s)", _scan_cache.scan_id())
            return cached

    scan_id = str(uuid.uuid4())
    started_at = datetime.now(tz=timezone.utc)
    _scan_cache.set_status(ScanStatus.RUNNING)

    universe = _get_universe()
    provider = get_market_data_provider()
    is_demo = _is_demo_mode()

    summaries: List[Dict] = []
    full_analyses: Dict[str, Dict] = {}
    scan_warnings: List[str] = []
    attempted = 0
    succeeded = 0
    failed = 0

    for symbol in universe:
        attempted += 1
        try:
            summary, analysis, sym_warnings = _analyse_single_ticker(symbol, provider, scan_id)
        except Exception as e:
            logger.exception("Unhandled error analysing %s", symbol)
            failed += 1
            scan_warnings.append(f"{symbol}: analysis failed unexpectedly — {e}")
            continue

        if summary is None:
            failed += 1
            scan_warnings.extend(sym_warnings)
        else:
            succeeded += 1
            summaries.append(summary.model_dump())
            if analysis is not None:
                full_analyses[symbol] = analysis.model_dump()
            if sym_warnings:
                scan_warnings.append(f"{symbol}: {'; '.join(sym_warnings)}")

    # Sort by opportunity score (descending; None scores go last)
    summaries.sort(
        key=lambda c: (c["opportunity_score"] is None, -(c["opportunity_score"] or 0))
    )

    benchmark = _fetch_benchmark()

    # Classify market regime from benchmark history
    market_regime = None
    try:
        from app.services.market_regime import classify_market_regime
        benchmark_symbol = benchmark.get("symbol", "^NSEI")
        regime_bars, _ = provider.get_history(benchmark_symbol, period="1y")
        regime_closes = [b.close for b in regime_bars if b.close is not None]
        market_regime = classify_market_regime(regime_closes)
    except Exception as e:
        logger.warning("Market regime classification failed: %s", e)
        market_regime = {
            "regime": "Uncertain",
            "confidence": "none",
            "indicators_used": {},
            "description": "Regime classification unavailable.",
        }

    completed_at = datetime.now(tz=timezone.utc)

    overall_status = (
        ScanStatus.PARTIAL if (succeeded > 0 and failed > 0)
        else ScanStatus.COMPLETED if succeeded > 0
        else ScanStatus.FAILED
    )
    _scan_cache.set_status(overall_status)

    result = {
        "scan_id": scan_id,
        "status": overall_status.value,
        "candidates": summaries,
        "full_analyses": full_analyses,
        "benchmark": benchmark,
        "market_regime": market_regime,
        "scan_warnings": scan_warnings,
        "started_at": started_at.isoformat(),
        "completed_at": completed_at.isoformat(),
        "candidates_attempted": attempted,
        "candidates_succeeded": succeeded,
        "candidates_failed": failed,
        "is_demo_mode": is_demo,
    }
    _scan_cache.store(scan_id, result)
    logger.info(
        "Scan %s complete: %d/%d succeeded, %d failed, demo=%s",
        scan_id, succeeded, attempted, failed, is_demo,
    )
    return result


def get_scan_status() -> Dict:
    """Return current scan status metadata without the full candidate data."""
    cached = _scan_cache.get()
    return {
        "scan_id": _scan_cache.scan_id(),
        "status": _scan_cache.status().value,
        "started_at": cached.get("started_at") if cached else None,
        "completed_at": cached.get("completed_at") if cached else None,
        "candidates_attempted": cached.get("candidates_attempted", 0) if cached else 0,
        "candidates_succeeded": cached.get("candidates_succeeded", 0) if cached else 0,
        "candidates_failed": cached.get("candidates_failed", 0) if cached else 0,
        "is_demo_mode": _is_demo_mode(),
        "warnings": [],
    }


def get_ticker_detail(symbol: str) -> Dict:
    """Return full analysis for a single ticker.

    Checks cache first; falls back to a live single-ticker analysis if not cached.
    """
    cached = _scan_cache.get()
    if cached and symbol in cached.get("full_analyses", {}):
        return cached["full_analyses"][symbol]

    # Not in cache — run a targeted single-ticker analysis
    scan_id = str(uuid.uuid4())
    provider = get_market_data_provider()
    _, analysis, warnings = _analyse_single_ticker(symbol, provider, scan_id)
    if analysis is None:
        raise ValueError(
            f"Could not retrieve data for symbol '{symbol}'. "
            f"Errors: {'; '.join(warnings)}"
        )
    return analysis.model_dump()


def get_price_history(symbol: str, period: str = "1y") -> Dict:
    """Return a PriceHistoryResponse dict for the given symbol and period."""
    from app.services.market_data_service import (
        SymbolNotFoundError, ProviderUnavailableError, MarketDataError
    )
    valid_periods = {"1mo", "3mo", "6mo", "1y", "5y"}
    if period not in valid_periods:
        period = "1y"

    provider = get_market_data_provider()
    is_demo = _is_demo_mode()
    warnings: List[str] = []
    if is_demo:
        warnings.append("DEMO MODE: historical prices are illustrative, not real market data.")

    try:
        bars, currency = provider.get_history(symbol, period=period)
    except SymbolNotFoundError as e:
        raise ValueError(f"Symbol not found: {e}") from e
    except (ProviderUnavailableError, MarketDataError) as e:
        raise RuntimeError(f"Provider error: {e}") from e

    observations = [
        PriceObservation(
            date=b.date,
            open=b.open,
            high=b.high,
            low=b.low,
            close=b.close,
            volume=b.volume,
            adjusted_close=b.adjusted_close,
        )
        for b in bars
    ]

    dq = DataQuality.GOOD if len(bars) > 20 else DataQuality.PARTIAL
    if not bars:
        dq = DataQuality.UNAVAILABLE

    response = PriceHistoryResponse(
        symbol=symbol,
        currency=currency,
        period=period,
        start_date=bars[0].date if bars else None,
        end_date=bars[-1].date if bars else None,
        observations=observations,
        data_source=provider.source_name,
        is_adjusted=False,
        data_quality=dq,
        warnings=warnings,
        fetched_at=datetime.now(tz=timezone.utc),
    )
    return response.model_dump()


def compare_tickers(symbols: List[str]) -> Dict:
    """Build a comparison dict for 2–3 symbols."""
    from app.models.market_analysis import ComparisonField, CompareResponse

    analyses: Dict[str, Dict] = {}
    warnings: List[str] = []

    for sym in symbols:
        try:
            analyses[sym] = get_ticker_detail(sym)
        except Exception as e:
            warnings.append(f"Could not retrieve data for {sym}: {e}")
            analyses[sym] = {}

    def _pick(analysis: Dict, *keys):
        """Safely navigate nested dict."""
        obj = analysis
        for k in keys:
            if not isinstance(obj, dict):
                return None
            obj = obj.get(k)
        return obj

    fields = [
        ComparisonField(
            field_name="latest_price",
            label="Latest Price",
            unit="INR",
            values={s: _pick(analyses[s], "latest_price") for s in symbols},
        ),
        ComparisonField(
            field_name="price_change_pct_1d",
            label="1-Day Change",
            unit="%",
            values={s: _pick(analyses[s], "price_change_pct") for s in symbols},
        ),
        ComparisonField(
            field_name="opportunity_score",
            label="Opportunity Score",
            unit="/100",
            values={s: _pick(analyses[s], "score", "total_score") for s in symbols},
        ),
        ComparisonField(
            field_name="risk_level",
            label="Risk Level",
            unit=None,
            values={s: _pick(analyses[s], "risk_level") for s in symbols},
        ),
        ComparisonField(
            field_name="volatility_30d",
            label="30D Annualised Volatility",
            unit="%",
            values={
                s: (
                    round((_pick(analyses[s], "technicals", "volatility_30d_annualised") or 0) * 100, 2)
                    if _pick(analyses[s], "technicals", "volatility_30d_annualised") is not None
                    else None
                )
                for s in symbols
            },
        ),
        ComparisonField(
            field_name="price_change_3m",
            label="3-Month Return",
            unit="%",
            values={s: _pick(analyses[s], "technicals", "price_change_3m_pct") for s in symbols},
        ),
        ComparisonField(
            field_name="pe_ratio",
            label="P/E Ratio",
            unit=None,
            values={s: _pick(analyses[s], "fundamentals", "pe_ratio") for s in symbols},
        ),
        ComparisonField(
            field_name="pb_ratio",
            label="P/B Ratio",
            unit=None,
            values={s: _pick(analyses[s], "fundamentals", "pb_ratio") for s in symbols},
        ),
        ComparisonField(
            field_name="dividend_yield",
            label="Dividend Yield",
            unit="%",
            values={
                s: (
                    round((_pick(analyses[s], "fundamentals", "dividend_yield") or 0) * 100, 2)
                    if _pick(analyses[s], "fundamentals", "dividend_yield") is not None
                    else None
                )
                for s in symbols
            },
        ),
        ComparisonField(
            field_name="market_cap",
            label="Market Cap",
            unit="INR",
            values={s: _pick(analyses[s], "fundamentals", "market_cap") for s in symbols},
        ),
        ComparisonField(
            field_name="sector",
            label="Sector",
            unit=None,
            values={s: _pick(analyses[s], "fundamentals", "sector") for s in symbols},
        ),
    ]

    warnings.append(
        "Comparison is for informational purposes only. A higher opportunity score "
        "does not imply that an instrument is more suitable for any individual investor."
    )

    response = CompareResponse(
        symbols=symbols,
        period="1D/3M (mixed)",
        fields=fields,
        warnings=warnings,
        generated_at=datetime.now(tz=timezone.utc),
    )
    return response.model_dump()

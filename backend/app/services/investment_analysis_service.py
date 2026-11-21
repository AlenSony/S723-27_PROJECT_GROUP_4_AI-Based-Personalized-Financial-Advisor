"""
Investment Analysis Service — candidate scanner and analysis orchestrator.

This module is the main analysis pipeline.  It:
1. Pre-warms historical OHLCV data for the universe + benchmark in a single batch call.
2. Analyses symbols concurrently via a bounded ThreadPoolExecutor.
3. Validates and normalises data, computes technical indicators and opportunity scores.
4. Persists the latest good snapshot to MongoDB and serves stale snapshots with a
   visible warning when an upstream refresh fails (instead of HTTP 503).
5. Runs a background asyncio refresh loop started at app startup so routes read
   from memory without blocking the FastAPI event loop.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Tuple
import uuid

from app.services.market_data_service import (
    MarketDataError,
    ProviderUnavailableError,
    RawHistoryBar,
    SymbolNotFoundError,
    get_market_data_provider,
    get_supported_demo_symbols,
    is_data_stale,
    is_nse_market_open,
    _is_demo_mode,
)
from app.services.technical_analysis import compute_all_indicators, validate_price_bars
from statistics import median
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

_UNIVERSE_FILE_PATH = Path(__file__).resolve().parents[2] / "data" / "nifty50_universe.json"

_FALLBACK_NIFTY50_METADATA: List[Dict[str, str]] = [
    {"symbol": "RELIANCE.NS", "name": "Reliance Industries Ltd", "sector": "Energy", "bucket": "Large-Cap Equity"},
    {"symbol": "TCS.NS", "name": "Tata Consultancy Services Ltd", "sector": "Information Technology", "bucket": "Large-Cap Equity"},
    {"symbol": "HDFCBANK.NS", "name": "HDFC Bank Ltd", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
    {"symbol": "INFY.NS", "name": "Infosys Ltd", "sector": "Information Technology", "bucket": "Large-Cap Equity"},
    {"symbol": "ICICIBANK.NS", "name": "ICICI Bank Ltd", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
    {"symbol": "HINDUNILVR.NS", "name": "Hindustan Unilever Ltd", "sector": "Consumer Defensive", "bucket": "Large-Cap Equity"},
    {"symbol": "SBIN.NS", "name": "State Bank of India", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
    {"symbol": "BAJFINANCE.NS", "name": "Bajaj Finance Ltd", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
    {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel Ltd", "sector": "Communication Services", "bucket": "Large-Cap Equity"},
    {"symbol": "KOTAKBANK.NS", "name": "Kotak Mahindra Bank Ltd", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
    {"symbol": "LT.NS", "name": "Larsen & Toubro Ltd", "sector": "Industrials", "bucket": "Large-Cap Equity"},
    {"symbol": "ASIANPAINT.NS", "name": "Asian Paints Ltd", "sector": "Basic Materials", "bucket": "Large-Cap Equity"},
    {"symbol": "AXISBANK.NS", "name": "Axis Bank Ltd", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
    {"symbol": "MARUTI.NS", "name": "Maruti Suzuki India Ltd", "sector": "Consumer Cyclical", "bucket": "Large-Cap Equity"},
]


def _load_universe_file(path: Optional[Path] = None) -> List[Dict[str, str]]:
    """Load universe metadata entries from JSON file at startup."""
    target = path or _UNIVERSE_FILE_PATH
    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            valid: List[Dict[str, str]] = []
            for item in data:
                if isinstance(item, dict) and item.get("symbol"):
                    sym = str(item["symbol"]).strip().upper()
                    if sym == "HDFC.NS":
                        continue
                    valid.append({
                        "symbol": sym,
                        "name": str(item.get("name") or sym),
                        "sector": str(item.get("sector") or ""),
                        "bucket": str(item.get("bucket") or "Large-Cap Equity"),
                    })
            if valid:
                return valid
    except Exception as e:
        logger.warning("Failed to load universe JSON from %s: %s; using fallback.", target, e)
    return list(_FALLBACK_NIFTY50_METADATA)


_UNIVERSE_METADATA: List[Dict[str, str]] = _load_universe_file()
_UNIVERSE_BY_SYMBOL: Dict[str, Dict[str, str]] = {
    entry["symbol"]: entry for entry in _UNIVERSE_METADATA
}
_DEFAULT_NIFTY50_UNIVERSE: List[str] = [entry["symbol"] for entry in _UNIVERSE_METADATA]

_BENCHMARK_SYMBOL = "^NSEI"       # Nifty 50 index
_BENCHMARK_NAME = "NIFTY 50"
_DEFAULT_SCAN_CACHE_SECONDS = int(os.getenv("MARKET_SCAN_CACHE_SECONDS", "300"))
_SCAN_MAX_WORKERS = int(os.getenv("MARKET_SCAN_MAX_WORKERS", "8"))


def get_universe_metadata() -> Dict[str, Dict[str, str]]:
    """Return mapping of symbol -> {symbol, name, sector, bucket} from the loaded universe."""
    return dict(_UNIVERSE_BY_SYMBOL)


def _get_universe() -> List[str]:
    """Return the configured symbol universe."""
    env_override = os.getenv("MARKET_UNIVERSE_SYMBOLS", "").strip()
    if env_override:
        return [s.strip().upper() for s in env_override.split(",") if s.strip() and s.strip().upper() != "HDFC.NS"]
    if _is_demo_mode():
        return get_supported_demo_symbols()
    return list(_DEFAULT_NIFTY50_UNIVERSE)


def is_supported_stock(symbol: str) -> bool:
    return symbol in _get_universe()


# ── In-memory scan cache ────────────────────────────────────────────────────

class _ScanCache:
    def __init__(self):
        self._result: Optional[Dict] = None
        self._timestamp: float = 0.0
        self._status: ScanStatus = ScanStatus.IDLE
        self._scan_id: Optional[str] = None

    def is_fresh(self) -> bool:
        ttl = (
            int(os.getenv("MARKET_SCAN_CACHE_SECONDS", str(_DEFAULT_SCAN_CACHE_SECONDS)))
            if is_nse_market_open()
            else int(os.getenv("MARKET_SCAN_CACHE_CLOSED_SECONDS", "1800"))
        )
        return (
            self._result is not None
            and not self._result.get("is_stale", False)
            and (time.monotonic() - self._timestamp) < ttl
        )

    def store(self, scan_id: str, result: Dict, status: Optional[ScanStatus] = None) -> None:
        self._scan_id = scan_id
        self._result = result
        self._timestamp = time.monotonic()
        self._status = status or ScanStatus.COMPLETED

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


def _mark_snapshot_as_stale(snapshot: Dict[str, Any], reason: str) -> Dict[str, Any]:
    """Return a copy of *snapshot* marked with ``is_stale=True`` and a visible warning."""
    stale_copy = dict(snapshot)
    stale_copy["is_stale"] = True
    completed_at = stale_copy.get("completed_at") or "unknown time"
    warning_msg = f"Live market refresh failed ({reason}); serving last known snapshot from {completed_at}."
    existing_warnings = list(stale_copy.get("scan_warnings", []))
    if warning_msg not in existing_warnings:
        existing_warnings.insert(0, warning_msg)
    stale_copy["scan_warnings"] = existing_warnings

    updated_candidates = []
    for c in stale_copy.get("candidates", []):
        c_copy = dict(c)
        c_copy["is_stale"] = True
        c_copy["data_quality"] = DataQuality.STALE.value
        updated_candidates.append(c_copy)
    stale_copy["candidates"] = updated_candidates
    return stale_copy


# ── Data quality helpers ────────────────────────────────────────────────────

def _assess_data_quality(
    n_bars: int,
    has_fundamentals: bool,
    warnings: List[str],
    is_stale: bool = False,
) -> DataQuality:
    if n_bars == 0:
        return DataQuality.UNAVAILABLE
    if is_stale or any("stale" in w.lower() for w in warnings):
        return DataQuality.STALE
    if warnings:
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
        drawdown_52w_pct=raw.get("drawdown_52w_pct"),
        above_sma_20=raw.get("above_sma_20"),
        above_sma_50=raw.get("above_sma_50"),
        above_sma_200=raw.get("above_sma_200"),
        observations_used=raw.get("observations_used", 0),
        computed_at=raw.get("computed_at"),
    )


def _build_pydantic_fundamentals(raw_fund, fallback_sector: Optional[str] = None) -> FundamentalsData:
    return FundamentalsData(
        pe_ratio=raw_fund.pe_ratio,
        pb_ratio=raw_fund.pb_ratio,
        dividend_yield=raw_fund.dividend_yield,
        debt_to_equity=raw_fund.debt_to_equity,
        market_cap=raw_fund.market_cap,
        revenue_growth_yoy=raw_fund.revenue_growth_yoy,
        earnings_growth_yoy=raw_fund.earnings_growth_yoy,
        sector=raw_fund.sector or fallback_sector,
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

def _analyse_single_ticker(
    symbol: str,
    provider,
    scan_id: str,
    prefetched_history: Optional[Tuple[List[RawHistoryBar], str]] = None,
    benchmark_return_3m_pct: Optional[float] = None,
    benchmark_return_6m_pct: Optional[float] = None,
    sector_median_pe: Optional[float] = None,
) -> Tuple[Optional[CandidateSummary], Optional[TickerAnalysis], List[str]]:
    """Analyse one ticker.  Returns (summary, full_analysis, warnings)."""
    warnings: List[str] = []
    dq_reasons: List[str] = []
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

    # 2. Fetch history (use prefetched batch history if available)
    bars: List = []
    history_currency = quote.currency
    if prefetched_history is not None:
        bars, history_currency = prefetched_history
    else:
        try:
            bars, history_currency = provider.get_history(symbol, period="1y")
        except (SymbolNotFoundError, ProviderUnavailableError, MarketDataError) as e:
            warnings.append(f"Historical data unavailable: {e}")
        except Exception as e:
            logger.exception("Unexpected error fetching history for %s", symbol)
            warnings.append(f"Unexpected error fetching history for {symbol}: {e}")

    bars, bar_reasons = validate_price_bars(bars)
    if bar_reasons:
        dq_reasons.extend(bar_reasons)
        warnings.extend(bar_reasons)

    closes = [b.close for b in bars if b.close is not None]

    # 3. Compute technical indicators
    tech_raw = compute_all_indicators(closes)
    technicals = _build_pydantic_technicals(tech_raw)

    if len(closes) < 20:
        msg = f"Only {len(closes)} valid price observations available; some indicators could not be computed."
        dq_reasons.append(msg)
        warnings.append(msg)

    # 4. Fetch fundamentals
    meta = _UNIVERSE_BY_SYMBOL.get(symbol, {})
    fallback_sector = meta.get("sector") or None
    bucket = meta.get("bucket") or "Large-Cap Equity"

    fund_data = None
    try:
        raw_fund = provider.get_fundamentals(symbol)
        fund_data = _build_pydantic_fundamentals(raw_fund, fallback_sector=fallback_sector)
    except (SymbolNotFoundError, ProviderUnavailableError, MarketDataError) as e:
        warnings.append(f"Fundamentals unavailable: {e}")
    except Exception as e:
        logger.exception("Unexpected error fetching fundamentals for %s", symbol)
        warnings.append(f"Unexpected error fetching fundamentals: {e}")

    resolved_sector = (fund_data.sector if fund_data and fund_data.sector else fallback_sector)

    # 5. Compute opportunity score (v1.1)
    score_dict = compute_opportunity_score(
        rsi_14=technicals.rsi_14,
        above_sma_50=technicals.above_sma_50,
        above_sma_200=technicals.above_sma_200,
        price_change_3m_pct=technicals.price_change_3m_pct,
        pe_ratio=fund_data.pe_ratio if fund_data else None,
        dividend_yield=fund_data.dividend_yield if fund_data else None,
        price_change_6m_pct=technicals.price_change_6m_pct,
        benchmark_return_3m_pct=benchmark_return_3m_pct,
        benchmark_return_6m_pct=benchmark_return_6m_pct,
        drawdown_52w_pct=technicals.drawdown_52w_pct,
        revenue_growth_yoy=fund_data.revenue_growth_yoy if fund_data else None,
        earnings_growth_yoy=fund_data.earnings_growth_yoy if fund_data else None,
        debt_to_equity=fund_data.debt_to_equity if fund_data else None,
        sector=resolved_sector,
        sector_median_pe=sector_median_pe,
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

    # 7. Staleness and Data quality
    stale_flag = False
    if not is_demo and is_data_stale(quote.timestamp):
        stale_flag = True
        stale_msg = "Quote data is stale relative to NSE market session hours."
        dq_reasons.append(stale_msg)
        warnings.append(stale_msg)

    has_fundamentals = fund_data is not None
    data_quality = _assess_data_quality(
        len(closes),
        has_fundamentals,
        warnings,
        is_stale=stale_flag,
    )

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
        if technicals.rsi_14 < 35 and technicals.above_sma_200 is not False:
            supporting.append(f"RSI ({technicals.rsi_14:.1f}) indicates oversold conditions in an uptrend.")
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
    display_name = quote.name if (quote.name and quote.name != symbol) else (meta.get("name") or symbol)

    summary = CandidateSummary(
        symbol=symbol,
        name=display_name,
        exchange=quote.exchange,
        currency=quote.currency,
        latest_price=quote.price,
        price_change_pct=quote.price_change_pct,
        price_change_period="1D",
        opportunity_score=score.total_score,
        risk_level=risk_level,
        sector=resolved_sector,
        bucket=bucket,
        pe_ratio=fund_data.pe_ratio if fund_data else None,
        dividend_yield=fund_data.dividend_yield if fund_data else None,
        market_cap=fund_data.market_cap if fund_data else None,
        above_sma_200=technicals.above_sma_200,
        key_signals=key_signals,
        warnings=warnings[:3],
        data_quality_reasons=dq_reasons,
        data_quality=data_quality,
        is_stale=stale_flag,
        last_updated=now,
        data_timestamp=quote.timestamp,
    )

    analysis = TickerAnalysis(
        symbol=symbol,
        name=display_name,
        exchange=quote.exchange,
        currency=quote.currency,
        latest_price=quote.price,
        price_change_abs=quote.price_change_abs,
        price_change_pct=quote.price_change_pct,
        price_change_period="1D",
        data_timestamp=quote.timestamp,
        data_source=quote.source,
        risk_level=risk_level,
        technicals=technicals,
        fundamentals=fund_data,
        score=score,
        opportunity_summary=(
            f"Opportunity score: {score.total_score:.0f}/100 "
            f"({'Insufficient data' if not score.sufficient_data else 'based on ' + str(len([c for c in score.components if c.value is not None])) + ' signals'}). "
            "This score reflects available quantitative signals and does not constitute "
            "a recommendation to buy, sell, or hold this instrument."
        ) if score.total_score is not None else (
            "Opportunity score unavailable due to insufficient data."
        ),
        supporting_evidence=supporting,
        counter_evidence=counter,
        key_risks=key_risks,
        data_quality_warnings=warnings,
        data_quality_reasons=dq_reasons,
        suitability_status="unavailable",
        suitability_notes=[
            "Personalised suitability assessment requires a completed risk questionnaire. "
            "Complete the risk profile in the app to see suitability information."
        ],
        data_quality=data_quality,
        is_stale=stale_flag,
        scan_id=scan_id,
        analysis_timestamp=now,
    )

    return summary, analysis, warnings


# ── Benchmark fetching ──────────────────────────────────────────────────────

def _fetch_benchmark() -> Dict:
    """Fetch Nifty 50 benchmark data (^NSEI in both live and demo modes)."""
    provider = get_market_data_provider()
    benchmark_symbol = _BENCHMARK_SYMBOL
    is_demo = _is_demo_mode()
    display_name = f"{_BENCHMARK_NAME} (Demo)" if is_demo else _BENCHMARK_NAME
    try:
        quote = provider.get_quote(benchmark_symbol)
        return {
            "symbol": benchmark_symbol,
            "name": display_name,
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
            "name": display_name,
            "latest_value": None,
            "change_pct": None,
            "change_period": None,
            "data_timestamp": None,
            "currency": "INR",
        }


# ── Main scan function ──────────────────────────────────────────────────────

def run_market_scan(force: bool = False) -> Dict:
    """Run analysis over the configured universe using batched history + thread pool.

    If all symbols fail during a refresh and a previous good snapshot exists in
    ``_scan_cache``, marks that snapshot as ``is_stale=True`` with a warning
    and returns it instead of failing with an empty/503 scan.
    """
    if not force and _scan_cache.is_fresh():
        cached = _scan_cache.get()
        if cached:
            logger.debug("Returning cached scan result (scan_id=%s)", _scan_cache.scan_id())
            return cached

    previous_good = _scan_cache.get()
    scan_id = str(uuid.uuid4())
    started_at = datetime.now(tz=timezone.utc)
    _scan_cache.set_status(ScanStatus.RUNNING)

    universe = _get_universe()
    provider = get_market_data_provider()
    is_demo = _is_demo_mode()

    # Step 1: Batch-download 1Y history for universe + benchmark in one call
    batch_symbols = list(dict.fromkeys([*universe, _BENCHMARK_SYMBOL]))
    batch_histories: Dict[str, Tuple[List[RawHistoryBar], str]] = {}
    if hasattr(provider, "get_batch_history"):
        try:
            batch_histories = provider.get_batch_history(batch_symbols, period="1y")
        except Exception as e:
            logger.warning("Batch history prefetch failed: %s", e)

    # Compute benchmark 3M and 6M returns upfront for relative-strength scoring
    bench_ret_3m: Optional[float] = None
    bench_ret_6m: Optional[float] = None
    try:
        if _BENCHMARK_SYMBOL in batch_histories:
            b_bars, _ = batch_histories[_BENCHMARK_SYMBOL]
        else:
            b_bars, _ = provider.get_history(_BENCHMARK_SYMBOL, period="1y")
        b_closes = [b.close for b in b_bars if b.close is not None]
        b_tech = compute_all_indicators(b_closes)
        bench_ret_3m = b_tech.get("price_change_3m_pct")
        bench_ret_6m = b_tech.get("price_change_6m_pct")
    except Exception as e:
        logger.warning("Could not pre-compute benchmark returns for relative strength: %s", e)

    summaries: List[Dict] = []
    full_analyses: Dict[str, Dict] = {}
    scan_warnings: List[str] = []
    attempted = len(universe)
    succeeded = 0
    failed = 0

    # Step 2: Parallelize per-symbol quote + fundamentals + indicator calculation
    max_workers = min(_SCAN_MAX_WORKERS, max(1, len(universe)))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_to_sym = {
            pool.submit(
                _analyse_single_ticker,
                symbol,
                provider,
                scan_id,
                batch_histories.get(symbol),
                bench_ret_3m,
                bench_ret_6m,
                None,
            ): symbol
            for symbol in universe
        }
        for fut in as_completed(future_to_sym):
            symbol = future_to_sym[fut]
            try:
                summary, analysis, sym_warnings = fut.result()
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

    # If the scan completely failed (e.g., Yahoo rate-limit / offline) and we have a
    # last good snapshot, serve the last good snapshot with is_stale=True.
    if succeeded == 0 and previous_good and previous_good.get("candidates_succeeded", 0) > 0:
        logger.warning("Market scan %s failed for all %d symbols; serving last good snapshot as stale.", scan_id, attempted)
        stale_snapshot = _mark_snapshot_as_stale(previous_good, "all upstream symbol requests failed")
        _scan_cache.store(stale_snapshot.get("scan_id", scan_id), stale_snapshot, status=ScanStatus.PARTIAL)
        return stale_snapshot

    # Step 2b: Compute sector median P/E across scanned universe and re-score with sector_median_pe
    sector_pes: Dict[str, List[float]] = {}
    for c in summaries:
        sec = (c.get("sector") or "").strip().lower()
        pe = c.get("pe_ratio")
        if sec and pe is not None and pe > 0:
            sector_pes.setdefault(sec, []).append(float(pe))
    sector_medians: Dict[str, float] = {
        sec: round(float(median(vals)), 2) for sec, vals in sector_pes.items() if len(vals) >= 2
    }

    if sector_medians:
        for c in summaries:
            sym = c["symbol"]
            sec_key = (c.get("sector") or "").strip().lower()
            med_pe = sector_medians.get(sec_key)
            if med_pe is not None and sym in full_analyses:
                fa = full_analyses[sym]
                tech = fa.get("technicals") or {}
                fund = fa.get("fundamentals") or {}
                rescore = compute_opportunity_score(
                    rsi_14=tech.get("rsi_14"),
                    above_sma_50=tech.get("above_sma_50"),
                    above_sma_200=tech.get("above_sma_200"),
                    price_change_3m_pct=tech.get("price_change_3m_pct"),
                    pe_ratio=fund.get("pe_ratio"),
                    dividend_yield=fund.get("dividend_yield"),
                    price_change_6m_pct=tech.get("price_change_6m_pct"),
                    benchmark_return_3m_pct=bench_ret_3m,
                    benchmark_return_6m_pct=bench_ret_6m,
                    drawdown_52w_pct=tech.get("drawdown_52w_pct"),
                    revenue_growth_yoy=fund.get("revenue_growth_yoy"),
                    earnings_growth_yoy=fund.get("earnings_growth_yoy"),
                    debt_to_equity=fund.get("debt_to_equity"),
                    sector=c.get("sector"),
                    sector_median_pe=med_pe,
                )
                re_score_model = _build_pydantic_score(rescore)
                c["opportunity_score"] = re_score_model.total_score
                fa["score"] = re_score_model.model_dump()

    summaries.sort(
        key=lambda c: (c["opportunity_score"] is None, -(c["opportunity_score"] or 0))
    )

    benchmark = _fetch_benchmark()

    # Compute universe breadth (% of candidates with valid SMA-200 that are above SMA-200)
    sma200_flags = [c.get("above_sma_200") for c in summaries if c.get("above_sma_200") is not None]
    breadth_pct: Optional[float] = (
        round(sum(1 for f in sma200_flags if f is True) / len(sma200_flags) * 100.0, 2)
        if sma200_flags else None
    )

    # Optional India VIX quote
    india_vix_val: Optional[float] = None
    try:
        vix_q = provider.get_quote("^INDIAVIX")
        india_vix_val = vix_q.price
    except Exception:
        pass

    prev_regime_dict = previous_good.get("market_regime") if isinstance(previous_good, dict) else None
    prev_regime_label = prev_regime_dict.get("regime") if isinstance(prev_regime_dict, dict) else None
    prev_eval_count = int(prev_regime_dict.get("consecutive_eval_count", 0)) if isinstance(prev_regime_dict, dict) else 0

    # Classify market regime (v2) from benchmark history (^NSEI) + VIX + breadth + hysteresis
    market_regime = None
    try:
        from app.services.market_regime import classify_market_regime
        benchmark_symbol = benchmark.get("symbol", _BENCHMARK_SYMBOL)
        if benchmark_symbol in batch_histories:
            regime_bars, _ = batch_histories[benchmark_symbol]
        else:
            regime_bars, _ = provider.get_history(benchmark_symbol, period="1y")
        regime_closes = [b.close for b in regime_bars if b.close is not None]
        market_regime = classify_market_regime(
            regime_closes,
            india_vix=india_vix_val,
            breadth_above_sma200_pct=breadth_pct,
            previous_regime=prev_regime_label,
            consecutive_eval_count=prev_eval_count,
        )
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

    any_stale = any(c.get("is_stale", False) for c in summaries)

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
        "is_stale": any_stale,
    }
    _scan_cache.store(scan_id, result, status=overall_status)
    logger.info(
        "Scan %s complete: %d/%d succeeded, %d failed, demo=%s",
        scan_id, succeeded, attempted, failed, is_demo,
    )
    return result


# ── Async / Background scan orchestration & MongoDB persistence ─────────────

_scan_lock: Optional[asyncio.Lock] = None
_bg_scan_task: Optional[asyncio.Task] = None


def _get_scan_lock() -> asyncio.Lock:
    global _scan_lock  # noqa: PLW0603
    if _scan_lock is None:
        _scan_lock = asyncio.Lock()
    return _scan_lock


async def load_persisted_scan_on_startup() -> Optional[Dict[str, Any]]:
    """Load the last good scan snapshot from MongoDB into memory at app startup."""
    from app.db.market_scan_repository import load_latest_scan_snapshot

    snapshot = await load_latest_scan_snapshot(allow_demo=_is_demo_mode())
    if snapshot and snapshot.get("candidates_succeeded", 0) > 0:
        # Check if the loaded snapshot is stale relative to NSE session hours
        completed_raw = snapshot.get("completed_at")
        completed_dt: Optional[datetime] = None
        if completed_raw:
            try:
                completed_dt = datetime.fromisoformat(completed_raw)
            except Exception:
                pass
        if not snapshot.get("is_demo_mode") and is_data_stale(completed_dt):
            snapshot["is_stale"] = True
            for c in snapshot.get("candidates", []):
                c["is_stale"] = True
                c["data_quality"] = DataQuality.STALE.value
        _scan_cache.store(
            snapshot.get("scan_id", str(uuid.uuid4())),
            snapshot,
            status=ScanStatus(snapshot.get("status", "completed")),
        )
        logger.info("Loaded persisted market scan snapshot (scan_id=%s) from MongoDB.", snapshot.get("scan_id"))
        return snapshot
    return None


async def trigger_scan_async(force: bool = False) -> Dict[str, Any]:
    """Run ``run_market_scan`` in a worker thread without blocking the event loop,
    and persist the resulting snapshot to MongoDB if it succeeded.
    """
    if not force and _scan_cache.is_fresh():
        cached = _scan_cache.get()
        if cached:
            return cached

    from app.db.market_scan_repository import save_scan_snapshot, load_latest_scan_snapshot
    from app.services.stock_price_alert_service import evaluate_price_alerts

    async with _get_scan_lock():
        if not force and _scan_cache.is_fresh():
            cached = _scan_cache.get()
            if cached:
                return cached

        try:
            result = await asyncio.to_thread(run_market_scan, force=force)
        except Exception as exc:
            logger.warning("Async market scan raised exception: %s", exc)
            result = None

        if result and result.get("candidates_succeeded", 0) > 0:
            if not result.get("is_stale", False):
                await save_scan_snapshot(result)
                try:
                    await evaluate_price_alerts(result)
                except Exception:
                    logger.exception("Could not evaluate stock price alerts")
            return result

        # Fallback to in-memory or MongoDB persisted snapshot with stale=True
        fallback = _scan_cache.get()
        if not fallback or fallback.get("candidates_succeeded", 0) == 0:
            fallback = await load_latest_scan_snapshot(allow_demo=_is_demo_mode())

        if fallback and fallback.get("candidates_succeeded", 0) > 0:
            stale_snap = _mark_snapshot_as_stale(fallback, "upstream scan failed")
            _scan_cache.store(stale_snap.get("scan_id", str(uuid.uuid4())), stale_snap, status=ScanStatus.PARTIAL)
            return stale_snap

        if result is not None:
            return result
        raise ProviderUnavailableError("Market scan failed and no persisted snapshot is available.")


async def get_latest_scan_snapshot(force: bool = False) -> Dict[str, Any]:
    """Return the latest in-memory scan snapshot for routes without blocking.

    - If a snapshot is already in memory and ``force=False``, returns it immediately
      (and triggers a non-blocking background refresh if its TTL has expired).
    - If memory is cold, attempts to load the persisted snapshot from MongoDB first,
      then falls back to ``trigger_scan_async``.
    """
    if not force:
        cached = _scan_cache.get()
        if cached and cached.get("candidates_succeeded", 0) > 0:
            if not _scan_cache.is_fresh() and _scan_cache.status() != ScanStatus.RUNNING:
                # Fire-and-forget background refresh so request returns immediately
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(trigger_scan_async(force=True))
                except RuntimeError:
                    pass
            return cached

        loaded = await load_persisted_scan_on_startup()
        if loaded and loaded.get("candidates_succeeded", 0) > 0:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(trigger_scan_async(force=True))
            except RuntimeError:
                pass
            return loaded

    return await trigger_scan_async(force=force)


async def get_cached_scan_snapshot() -> Dict[str, Any]:
    """Read available market data without waiting for a new scan."""
    from app.db.market_scan_repository import load_latest_scan_snapshot

    demo = _is_demo_mode()
    cached = _scan_cache.get()
    if (
        cached
        and cached.get("candidates_succeeded", 0) > 0
        and bool(cached.get("is_demo_mode")) == demo
    ):
        return cached
    return await load_latest_scan_snapshot(allow_demo=demo) or {}


async def _background_scan_worker() -> None:
    """Periodic background task that keeps the market scan snapshot warm."""
    open_interval = int(os.getenv("MARKET_SCAN_BG_OPEN_SECONDS", "300"))
    closed_interval = int(os.getenv("MARKET_SCAN_BG_CLOSED_SECONDS", "1800"))
    try:
        await load_persisted_scan_on_startup()
        await trigger_scan_async(force=False)
    except Exception as e:
        logger.warning("Initial background market scan failed: %s", e)

    while True:
        sleep_secs = open_interval if is_nse_market_open() else closed_interval
        await asyncio.sleep(max(30, sleep_secs))
        try:
            await trigger_scan_async(force=True)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning("Scheduled background market scan failed: %s", e)


def start_background_scan_loop() -> Optional[asyncio.Task]:
    """Start the background market scan refresh task if not already running."""
    global _bg_scan_task  # noqa: PLW0603
    if os.getenv("MARKET_SCAN_DISABLE_BG", "false").strip().lower() in ("1", "true", "yes"):
        return None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if _bg_scan_task is None or _bg_scan_task.done():
        _bg_scan_task = loop.create_task(_background_scan_worker())
    return _bg_scan_task


async def stop_background_scan_loop() -> None:
    """Cancel and await the background market scan task on app shutdown."""
    global _bg_scan_task  # noqa: PLW0603
    if _bg_scan_task is not None and not _bg_scan_task.done():
        _bg_scan_task.cancel()
        try:
            await _bg_scan_task
        except asyncio.CancelledError:
            pass
    _bg_scan_task = None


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
        "warnings": cached.get("scan_warnings", [])[:3] if cached else [],
    }


def get_ticker_detail(symbol: str) -> Dict:
    """Return full analysis for a single ticker."""
    cached = _scan_cache.get()
    if cached and symbol in cached.get("full_analyses", {}):
        return cached["full_analyses"][symbol]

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

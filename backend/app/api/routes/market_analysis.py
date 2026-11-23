"""
Market Analysis API Endpoints.

  GET  /market-analysis/overview              — Market overview and scan metadata
  GET  /market-analysis/candidates            — Paginated, filtered candidate list
  GET  /market-analysis/watchlist             — Saved stocks and latest available quotes
  POST /market-analysis/watchlist/{symbol}    — Save a supported stock
  DELETE /market-analysis/watchlist/{symbol}  — Remove a saved stock
  GET  /market-analysis/watchlist/alerts      — List personal price alerts
  POST /market-analysis/watchlist/alerts/{symbol} — Set or replace a price alert
  DELETE /market-analysis/watchlist/alerts/{symbol} — Remove a price alert
  GET  /market-analysis/tickers/{symbol}      — Full ticker analysis
  GET  /market-analysis/tickers/{symbol}/history — Historical price data
  POST /market-analysis/compare               — Side-by-side comparison (2–3 tickers)
  GET  /market-analysis/scan-status           — Current scan status
  POST /market-analysis/scan                  — Trigger a new scan (rate-limited per user)
  GET  /market-analysis/recommendations       — Personalized investment recommendations

Authentication: all endpoints require a valid Bearer token.
Provider failures return the last persisted snapshot with stale=true when available,
or 503 if no snapshot exists; symbol-not-found returns 404.
"""

import asyncio
from datetime import datetime
import logging
import time
from typing import Dict, List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from pydantic import ValidationError

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.models.user import UserOut
from app.models.market_analysis import (
    BenchmarkInfo,
    CandidateListResponse,
    CandidateSummary,
    CompareRequest,
    CompareResponse,
    DataQuality,
    MarketOverview,
    ScanStatus,
    ScanStatusResponse,
    SortField,
    TickerAnalysis,
    WatchlistResponse,
)
from app.services.investment_analysis_service import (
    get_cached_scan_snapshot,
    get_latest_scan_snapshot,
    get_universe_metadata,
    is_supported_stock,
    trigger_scan_async,
    get_scan_status,
    get_ticker_detail,
    get_price_history,
    compare_tickers,
)
from app.services.market_data_service import is_data_stale
from app.services.suitability_engine import assess_suitability
from app.services.personalized_recommendations_service import (
    get_personalized_recommendations as load_personalized_recommendations,
    RecommendationUnavailableError,
)
from app.models.recommendations import PersonalizedRecommendationResponse
from app.models.price_alerts import PriceAlertsResponse, PriceAlertTarget, StockPriceAlert
from app.db.risk_profile_repository import get_current_risk_profile
from app.services import stock_price_alert_service as price_alerts


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market-analysis", tags=["market-analysis"])

# Per-user rate-limit for POST /market-analysis/scan
_SCAN_RATE_LIMIT_SECONDS = 120
_last_forced_scan_by_user: Dict[str, float] = {}


async def _require_scan_data_async(force: bool = False) -> dict:
    """Ensure we have a scan snapshot without blocking the event loop."""
    try:
        if force:
            return await trigger_scan_async(force=True)
        return await get_latest_scan_snapshot(force=False)
    except Exception as exc:
        logger.exception("Market scan failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Market analysis service unavailable: {exc}",
        ) from exc


# ── GET /market-analysis/overview ───────────────────────────────────────────

@router.get(
    "/overview",
    response_model=MarketOverview,
    summary="Market overview with benchmark data and scan metadata",
)
async def get_market_overview(
    current_user: UserOut = Depends(get_current_user),
) -> MarketOverview:
    """Return high-level market status, benchmark, and scan summary."""
    scan = await _require_scan_data_async(force=False)

    benchmark_dict = scan.get("benchmark", {})
    benchmark = None
    if benchmark_dict and benchmark_dict.get("latest_value") is not None:
        benchmark = BenchmarkInfo(**{
            k: v for k, v in benchmark_dict.items()
            if k in BenchmarkInfo.model_fields
        })

    candidates = scan.get("candidates", [])
    with_scores = sum(1 for c in candidates if c.get("opportunity_score") is not None)

    last_scan_raw = scan.get("completed_at")
    last_scan_at = None
    if last_scan_raw:
        try:
            last_scan_at = datetime.fromisoformat(last_scan_raw)
        except Exception:
            pass

    warnings = list(scan.get("scan_warnings", []))[:5]
    if scan.get("is_demo_mode"):
        demo_msg = "DEMO MODE: all prices are illustrative and not real market data."
        if demo_msg not in warnings:
            warnings.insert(0, demo_msg)

    regime_data = scan.get("market_regime")
    regime_label = regime_data.get("regime") if isinstance(regime_data, dict) else None
    regime_available = regime_label is not None and regime_label != "Uncertain"

    if with_scores == 0:
        freshness = DataQuality.UNAVAILABLE
    elif scan.get("is_stale") or any(c.get("data_quality") == DataQuality.STALE.value for c in candidates):
        freshness = DataQuality.STALE
    else:
        freshness = DataQuality.GOOD

    return MarketOverview(
        benchmark=benchmark,
        market_regime=regime_label,
        market_regime_available=regime_available,
        candidates_analyzed=scan.get("candidates_succeeded", 0),
        candidates_with_scores=with_scores,
        last_scan_at=last_scan_at,
        scan_status=ScanStatus(scan.get("status", "idle")),
        data_freshness=freshness,
        warnings=warnings,
        is_demo_mode=scan.get("is_demo_mode", False),
    )


# ── GET /market-analysis/candidates ─────────────────────────────────────────

@router.get(
    "/candidates",
    response_model=CandidateListResponse,
    summary="Paginated and filtered list of investment candidates",
)
async def list_candidates(
    search: Optional[str] = Query(None, max_length=50, description="Filter by symbol or name (case-insensitive)"),
    sector: Optional[str] = Query(None, max_length=80, description="Filter by sector"),
    risk_level: Optional[str] = Query(None, description="Filter by risk level: low, moderate, high, very_high"),
    sort_by: SortField = Query(SortField.OPPORTUNITY_SCORE, description="Sort field"),
    limit: int = Query(20, ge=1, le=50, description="Max results to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    current_user: UserOut = Depends(get_current_user),
) -> CandidateListResponse:
    """Return a filtered, sorted, paginated list of candidates."""
    scan = await _require_scan_data_async(force=False)
    all_candidates = scan.get("candidates", [])

    filtered = all_candidates
    if search:
        q = search.lower()
        filtered = [
            c for c in filtered
            if q in c.get("symbol", "").lower() or q in c.get("name", "").lower()
        ]
    if sector:
        filtered = [c for c in filtered if (c.get("sector") or "").lower() == sector.lower()]
    if risk_level:
        filtered = [c for c in filtered if c.get("risk_level") == risk_level]

    if sort_by == SortField.SYMBOL:
        filtered = sorted(filtered, key=lambda c: c.get("symbol", ""))
    elif sort_by == SortField.PRICE_CHANGE_PCT:
        filtered = sorted(
            filtered,
            key=lambda c: (c.get("price_change_pct") is None, -(c.get("price_change_pct") or 0)),
        )
    elif sort_by == SortField.VOLATILITY:
        filtered = sorted(
            filtered,
            key=lambda c: (c.get("volatility_30d_annualised") is None,
                           c.get("volatility_30d_annualised") or 0),
        )

    total = len(filtered)
    page = filtered[offset: offset + limit]

    scan_id = scan.get("scan_id")
    completed_at_raw = scan.get("completed_at")
    generated_at = None
    if completed_at_raw:
        try:
            generated_at = datetime.fromisoformat(completed_at_raw)
        except Exception:
            pass

    warnings = []
    if scan.get("is_demo_mode"):
        warnings.append("DEMO MODE: prices are illustrative, not real market data.")
    if scan.get("is_stale"):
        warnings.append("Showing cached market snapshot; live refresh was unavailable.")
    if scan.get("candidates_failed", 0) > 0:
        warnings.append(
            f"{scan['candidates_failed']} symbol(s) could not be analysed and are excluded."
        )

    candidates = []
    for c_dict in page:
        try:
            candidates.append(CandidateSummary(**c_dict))
        except Exception as e:
            logger.warning("Could not parse candidate dict: %s", e)

    return CandidateListResponse(
        candidates=candidates,
        total=total,
        offset=offset,
        limit=limit,
        scan_id=scan_id,
        generated_at=generated_at,
        warnings=warnings,
        is_demo_mode=scan.get("is_demo_mode", False),
    )


@router.get("/watchlist", response_model=WatchlistResponse)
async def get_watchlist(
    current_user: UserOut = Depends(get_current_user),
) -> WatchlistResponse:
    user = await get_database().users.find_one(
        {"_id": ObjectId(current_user.id)}, {"stock_watchlist": 1}
    )
    symbols = (user or {}).get("stock_watchlist", [])
    if not symbols:
        return WatchlistResponse()

    scan = await get_cached_scan_snapshot()
    candidates = {row.get("symbol"): row for row in scan.get("candidates", [])}
    universe = get_universe_metadata()
    demo = bool(scan.get("is_demo_mode"))
    stocks = []
    for symbol in symbols:
        if symbol in candidates:
            try:
                stock = CandidateSummary(**candidates[symbol])
            except ValidationError:
                logger.warning("Invalid quote for saved stock %s", symbol)
            else:
                if stock.latest_price is not None and (
                    scan.get("is_stale")
                    or stock.is_stale
                    or (not demo and is_data_stale(stock.data_timestamp))
                ):
                    stock = stock.model_copy(update={
                        "is_stale": True, "data_quality": DataQuality.STALE
                    })
                stocks.append(stock)
                continue

        # A missing quote or a change to the supported universe must not
        # hide a saved stock or prevent the user from removing it.
        stocks.append(CandidateSummary(
            symbol=symbol, name=universe.get(symbol, {}).get("name", symbol), exchange=""
        ))
    return WatchlistResponse(stocks=stocks, is_demo_mode=demo)


@router.post("/watchlist/{symbol}", status_code=204, response_class=Response)
async def save_watchlist_stock(
    symbol: str = Path(min_length=1, max_length=40),
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    symbol = symbol.strip().upper()
    if not is_supported_stock(symbol):
        raise HTTPException(404, "Stock is outside the supported market universe.")
    result = await get_database().users.update_one(
        {"_id": ObjectId(current_user.id)}, {"$addToSet": {"stock_watchlist": symbol}}
    )
    if not result.matched_count:
        raise HTTPException(404, "Account not found.")
    return Response(status_code=204)


@router.delete("/watchlist/{symbol}", status_code=204, response_class=Response)
async def remove_watchlist_stock(
    symbol: str = Path(min_length=1, max_length=40),
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    symbol = symbol.strip().upper()
    await get_database().users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$pull": {"stock_watchlist": symbol},
         "$unset": {price_alerts.alert_path(symbol): ""}},
    )
    return Response(status_code=204)


@router.get("/watchlist/alerts", response_model=PriceAlertsResponse)
async def get_price_alerts(current_user: UserOut = Depends(get_current_user)):
    return PriceAlertsResponse(alerts=await price_alerts.list_alerts(current_user.id))


@router.post("/watchlist/alerts/{symbol}", response_model=StockPriceAlert)
async def save_price_alert(
    target: PriceAlertTarget,
    symbol: str = Path(min_length=1, max_length=40),
    current_user: UserOut = Depends(get_current_user),
):
    alert = await price_alerts.set_alert(current_user.id, symbol.strip().upper(), target)
    if alert is None:
        raise HTTPException(404, "Save this stock to your watchlist first.")
    return alert


@router.delete("/watchlist/alerts/{symbol}", status_code=204, response_class=Response)
async def delete_price_alert(
    symbol: str = Path(min_length=1, max_length=40),
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    await price_alerts.remove_alert(current_user.id, symbol.strip().upper())
    return Response(status_code=204)


@router.post("/watchlist/alerts/{symbol}/seen/{alert_id}", status_code=204, response_class=Response)
async def acknowledge_price_alert(
    symbol: str = Path(min_length=1, max_length=40),
    alert_id: str = Path(pattern=r"^[a-f0-9]{32}$"),
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    await price_alerts.mark_alert_seen(current_user.id, symbol.strip().upper(), alert_id)
    return Response(status_code=204)


# ── GET /market-analysis/tickers/{symbol} ───────────────────────────────────

@router.get(
    "/tickers/{symbol}",
    response_model=TickerAnalysis,
    summary="Full analysis for a single ticker",
)
async def get_ticker_analysis(
    symbol: str,
    current_user: UserOut = Depends(get_current_user),
) -> TickerAnalysis:
    """Return the complete analysis for one ticker symbol."""
    symbol = symbol.upper()
    try:
        analysis_dict = await asyncio.to_thread(get_ticker_detail, symbol)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.exception("Unexpected error retrieving ticker analysis for %s", symbol)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analysis failed for {symbol}.",
        ) from e

    # Work on a shallow copy so patching suitability for one user does not mutate shared cache
    analysis_dict = dict(analysis_dict)

    try:
        risk_doc = await get_current_risk_profile(current_user.id)
        if risk_doc:
            risk_category = risk_doc.get("final_category")
            risk_level = analysis_dict.get("risk_level", "unavailable")
            if hasattr(risk_level, "value"):
                risk_level = risk_level.value
            fundamentals = analysis_dict.get("fundamentals") or {}
            suitability = assess_suitability(
                risk_category=risk_category,
                risk_level=risk_level,
                opportunity_score=(
                    analysis_dict.get("score", {}).get("total_score")
                    if isinstance(analysis_dict.get("score"), dict) else None
                ),
                pe_ratio=fundamentals.get("pe_ratio") if isinstance(fundamentals, dict) else None,
                dividend_yield=fundamentals.get("dividend_yield") if isinstance(fundamentals, dict) else None,
            )
            analysis_dict["suitability_status"] = "assessed"
            analysis_dict["suitability_notes"] = suitability["notes"]
    except Exception as e:
        logger.warning("Suitability patching failed for %s: %s", symbol, e)

    try:
        return TickerAnalysis(**analysis_dict)
    except Exception as e:
        logger.exception("Failed to parse analysis dict for %s", symbol)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal analysis data is malformed.",
        ) from e


# ── GET /market-analysis/tickers/{symbol}/history ───────────────────────────

@router.get(
    "/tickers/{symbol}/history",
    summary="Historical price series for a ticker",
)
async def get_ticker_history(
    symbol: str,
    period: str = Query("1y", description="Period: 1mo | 3mo | 6mo | 1y | 5y"),
    current_user: UserOut = Depends(get_current_user),
) -> dict:
    """Return historical OHLCV data for one ticker."""
    symbol = symbol.upper()
    valid_periods = {"1mo", "3mo", "6mo", "1y", "5y"}
    if period not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid period '{period}'. Valid values: {', '.join(sorted(valid_periods))}",
        )
    try:
        return await asyncio.to_thread(get_price_history, symbol, period)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error fetching history for %s", symbol)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="History fetch failed.") from e


# ── POST /market-analysis/compare ───────────────────────────────────────────

@router.post(
    "/compare",
    response_model=CompareResponse,
    summary="Compare 2–3 tickers side by side",
)
async def compare_candidates(
    body: CompareRequest,
    current_user: UserOut = Depends(get_current_user),
) -> CompareResponse:
    """Return a normalised comparison table for 2–3 tickers."""
    symbols = [s.upper() for s in body.symbols]
    if len(set(symbols)) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide at least 2 distinct ticker symbols.",
        )
    try:
        result = await asyncio.to_thread(compare_tickers, symbols)
        return CompareResponse(**result)
    except Exception as e:
        logger.exception("Compare failed for %s", symbols)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Comparison failed: {e}",
        ) from e


# ── GET /market-analysis/scan-status ────────────────────────────────────────

@router.get(
    "/scan-status",
    response_model=ScanStatusResponse,
    summary="Current market scan status",
)
async def scan_status(
    current_user: UserOut = Depends(get_current_user),
) -> ScanStatusResponse:
    """Return metadata about the most recent market scan."""
    s = get_scan_status()
    started_raw = s.get("started_at")
    completed_raw = s.get("completed_at")

    def _parse_dt(raw):
        if not raw:
            return None
        try:
            return datetime.fromisoformat(raw)
        except Exception:
            return None

    return ScanStatusResponse(
        scan_id=s.get("scan_id"),
        status=ScanStatus(s.get("status", "idle")),
        started_at=_parse_dt(started_raw),
        completed_at=_parse_dt(completed_raw),
        candidates_attempted=s.get("candidates_attempted", 0),
        candidates_succeeded=s.get("candidates_succeeded", 0),
        candidates_failed=s.get("candidates_failed", 0),
        is_demo_mode=s.get("is_demo_mode", False),
        warnings=s.get("warnings", []),
    )


# ── POST /market-analysis/scan ──────────────────────────────────────────────

@router.post(
    "/scan",
    summary="Trigger a new market scan (rate-limited per user)",
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_scan(
    current_user: UserOut = Depends(get_current_user),
) -> dict:
    """Request a fresh market scan, rate-limited per authenticated user."""
    user_key = str(current_user.id)
    now = time.monotonic()
    last_user_scan = _last_forced_scan_by_user.get(user_key, 0.0)
    elapsed = now - last_user_scan
    if last_user_scan > 0.0 and elapsed < _SCAN_RATE_LIMIT_SECONDS:
        retry_in = int(_SCAN_RATE_LIMIT_SECONDS - elapsed)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"You triggered a scan recently. "
                f"Please wait {retry_in} more seconds before requesting another."
            ),
        )

    _last_forced_scan_by_user[user_key] = now
    scan = await _require_scan_data_async(force=True)
    return {
        "scan_id": scan.get("scan_id"),
        "status": scan.get("status"),
        "candidates_succeeded": scan.get("candidates_succeeded", 0),
        "is_demo_mode": scan.get("is_demo_mode", False),
        "is_stale": scan.get("is_stale", False),
        "message": "Scan completed.",
    }


# ── GET /market-analysis/recommendations ────────────────────────────────────

@router.get(
    "/recommendations",
    response_model=PersonalizedRecommendationResponse,
    summary="Personalized investment recommendations based on financial profile and risk tolerance",
)
async def get_personalized_recommendations(
    current_user: UserOut = Depends(get_current_user),
) -> PersonalizedRecommendationResponse:
    """Generate personalized investment recommendations."""
    try:
        result = await load_personalized_recommendations(str(current_user.id))
    except RecommendationUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Recommendation generation failed")
        raise HTTPException(status_code=500, detail="Failed to generate recommendations.") from exc
    return PersonalizedRecommendationResponse(**result)

"""
Market Analysis API Endpoints.

  GET  /market-analysis/overview              — Market overview and scan metadata
  GET  /market-analysis/candidates            — Paginated, filtered candidate list
  GET  /market-analysis/tickers/{symbol}      — Full ticker analysis
  GET  /market-analysis/tickers/{symbol}/history — Historical price data
  POST /market-analysis/compare               — Side-by-side comparison (2–3 tickers)
  GET  /market-analysis/scan-status           — Current scan status
  POST /market-analysis/scan                  — Trigger a new scan (rate-limited)
  GET  /market-analysis/recommendations       — Personalized investment recommendations

Authentication: all endpoints require a valid Bearer token.
Provider failures return 503; symbol-not-found returns 404.
"""

import logging
import time
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import get_current_user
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
)
from app.services.investment_analysis_service import (
    run_market_scan,
    get_scan_status,
    get_ticker_detail,
    get_price_history,
    compare_tickers,
)
from app.services.market_regime import classify_market_regime
from app.services.suitability_engine import assess_suitability
from app.services.recommendation_engine import generate_recommendations
from app.models.recommendations import PersonalizedRecommendationResponse
from app.db.risk_profile_repository import get_current_risk_profile
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.recommendations_repository import (
    cache_recommendations,
    get_cached_recommendations,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market-analysis", tags=["market-analysis"])

# Rate-limit: one forced scan per user per N seconds (global process-level)
_SCAN_RATE_LIMIT_SECONDS = 120
_last_forced_scan_at: float = 0.0


def _require_scan_data(force: bool = False) -> dict:
    """Ensure we have a scan result, triggering one if necessary."""
    try:
        return run_market_scan(force=force)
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
    """Return high-level market status, benchmark, and scan summary.

    Market regime assessment is not implemented in this version and will
    be returned as unavailable.  Do not infer sentiment from missing fields.
    """
    scan = _require_scan_data(force=False)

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
    from datetime import datetime, timezone
    last_scan_at = None
    if last_scan_raw:
        try:
            last_scan_at = datetime.fromisoformat(last_scan_raw)
        except Exception:
            pass

    warnings = scan.get("scan_warnings", [])[:5]  # cap for API response
    if scan.get("is_demo_mode"):
        warnings.insert(0, "DEMO MODE: all prices are illustrative and not real market data.")

    # Populate market regime from scan data
    regime_data = scan.get("market_regime")
    regime_label = regime_data.get("regime") if isinstance(regime_data, dict) else None
    regime_available = regime_label is not None and regime_label != "Uncertain"

    return MarketOverview(
        benchmark=benchmark,
        market_regime=regime_label,
        market_regime_available=regime_available,
        candidates_analyzed=scan.get("candidates_succeeded", 0),
        candidates_with_scores=with_scores,
        last_scan_at=last_scan_at,
        scan_status=ScanStatus(scan.get("status", "idle")),
        data_freshness=DataQuality.GOOD if with_scores > 0 else DataQuality.UNAVAILABLE,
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
    """Return a filtered, sorted, paginated list of candidates.

    Default ordering is by opportunity score descending (best-ranked first).
    Candidates without a score appear last.
    """
    scan = _require_scan_data(force=False)
    all_candidates = scan.get("candidates", [])

    # Apply filters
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

    # Apply sort
    reverse = True
    if sort_by == SortField.SYMBOL:
        filtered = sorted(filtered, key=lambda c: c.get("symbol", ""))
        reverse = False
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
    # Default / OPPORTUNITY_SCORE: already sorted from scan

    total = len(filtered)
    page = filtered[offset: offset + limit]

    scan_id = scan.get("scan_id")
    completed_at_raw = scan.get("completed_at")
    from datetime import datetime
    generated_at = None
    if completed_at_raw:
        try:
            generated_at = datetime.fromisoformat(completed_at_raw)
        except Exception:
            pass

    warnings = []
    if scan.get("is_demo_mode"):
        warnings.append("DEMO MODE: prices are illustrative, not real market data.")
    if scan.get("candidates_failed", 0) > 0:
        warnings.append(
            f"{scan['candidates_failed']} symbol(s) could not be analysed and are excluded."
        )

    # Convert dicts back to Pydantic models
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
    """Return the complete analysis for one ticker symbol.

    Checks the scan cache first; performs a targeted single-ticker analysis
    on a cache miss.  Returns 404 if the symbol is not in the supported
    universe or if the provider returns no data.
    """
    symbol = symbol.upper()
    try:
        analysis_dict = get_ticker_detail(symbol)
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

    # Patch suitability using the authenticated user's risk profile
    try:
        risk_doc = await get_current_risk_profile(current_user.id)
        if risk_doc:
            risk_category = risk_doc.get("final_category")
            risk_level = analysis_dict.get("risk_level", "unavailable")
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
    """Return historical OHLCV data for one ticker.

    Prices may be delayed by 15–20 minutes depending on the exchange.
    Data labelled as DEMO MODE is entirely illustrative.
    """
    symbol = symbol.upper()
    valid_periods = {"1mo", "3mo", "6mo", "1y", "5y"}
    if period not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid period '{period}'. Valid values: {', '.join(sorted(valid_periods))}",
        )
    try:
        return get_price_history(symbol, period=period)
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
    """Return a normalised comparison table for 2–3 tickers.

    Missing metrics are explicitly returned as null, not zero.
    A higher opportunity score does not imply suitability for any individual investor.
    """
    symbols = [s.upper() for s in body.symbols]
    if len(set(symbols)) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide at least 2 distinct ticker symbols.",
        )
    try:
        result = compare_tickers(symbols)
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
    from datetime import datetime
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
    summary="Trigger a new market scan (rate-limited)",
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_scan(
    current_user: UserOut = Depends(get_current_user),
) -> dict:
    """Request a fresh market scan.

    Rate-limited to one forced scan every 120 seconds across all users to
    prevent uncontrolled upstream API hammering.  If a scan was recently
    completed, returns a 429 with the retry-after timestamp.

    Note: This is a synchronous scan running in the request thread.
    For production deployments with large universes, use a background task queue.
    """
    global _last_forced_scan_at  # noqa: PLW0603

    now = time.monotonic()
    elapsed = now - _last_forced_scan_at
    if elapsed < _SCAN_RATE_LIMIT_SECONDS:
        retry_in = int(_SCAN_RATE_LIMIT_SECONDS - elapsed)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"A scan was triggered recently. "
                f"Please wait {retry_in} more seconds before requesting another."
            ),
        )

    _last_forced_scan_at = now
    scan = _require_scan_data(force=True)
    return {
        "scan_id": scan.get("scan_id"),
        "status": scan.get("status"),
        "candidates_succeeded": scan.get("candidates_succeeded", 0),
        "is_demo_mode": scan.get("is_demo_mode", False),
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
    """Generate personalized investment recommendations.

    Combines the user's financial profile (investable surplus), risk profile
    (suitability and allocation), current market regime, and existing
    opportunity scores into a ranked recommendation list.

    Graceful degradation:
      - No risk profile → opportunity-score-only ranking with warnings.
      - Insufficient financial data → surplus unavailable, generic allocation.
      - LLM failure → deterministic template narrative.

    Results are cached for 30 minutes per user.
    """
    user_id = str(current_user.id)

    # Check cache
    cached = await get_cached_recommendations(user_id)
    if cached:
        # Remove MongoDB internal fields
        cached.pop("_id", None)
        cached.pop("cached_at", None)
        cached.pop("expires_at", None)
        cached["user_id"] = user_id
        try:
            return PersonalizedRecommendationResponse(**cached)
        except Exception as e:
            logger.warning("Cached recommendation parse failed: %s; regenerating.", e)

    # Gather inputs
    try:
        summaries = await get_monthly_summaries(user_id)
    except Exception as e:
        logger.warning("Failed to fetch monthly summaries: %s", e)
        summaries = []

    try:
        risk_profile = await get_current_risk_profile(user_id)
    except Exception as e:
        logger.warning("Failed to fetch risk profile: %s", e)
        risk_profile = None

    # Get scan data (candidates + benchmark)
    try:
        scan = _require_scan_data(force=False)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Market scan failed during recommendations")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Market analysis service unavailable: {exc}",
        ) from exc

    candidates = scan.get("candidates", [])

    # Extract benchmark closes for regime classification
    benchmark_closes: list[float] = []
    try:
        from app.services.market_data_service import get_market_data_provider
        provider = get_market_data_provider()
        benchmark_symbol = scan.get("benchmark", {}).get("symbol", "^NSEI")
        bars, _ = provider.get_history(benchmark_symbol, period="1y")
        benchmark_closes = [b.close for b in bars if b.close is not None]
    except Exception as e:
        logger.warning("Failed to fetch benchmark history for regime: %s", e)

    # Run recommendation pipeline
    try:
        result = generate_recommendations(
            user_id=user_id,
            summaries=summaries,
            risk_profile=risk_profile,
            candidates=candidates,
            benchmark_closes=benchmark_closes,
        )
    except Exception as exc:
        logger.exception("Recommendation generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate recommendations.",
        ) from exc

    # Cache result
    try:
        await cache_recommendations(user_id, result)
    except Exception as e:
        logger.warning("Failed to cache recommendations: %s", e)

    return PersonalizedRecommendationResponse(**result)

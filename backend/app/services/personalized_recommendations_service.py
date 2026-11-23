"""Shared, asynchronous recommendation workflow for the API and advisor chat."""
import asyncio
import logging

from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import get_current_risk_profile
from app.db.recommendations_repository import (
    cache_recommendations, get_cached_recommendations, risk_profile_cache_key,
)
from app.models.recommendations import PersonalizedRecommendationResponse
from app.services.investment_analysis_service import get_latest_scan_snapshot
from app.services.market_data_service import get_market_data_provider
from app.services.recommendation_engine import generate_recommendations

logger = logging.getLogger(__name__)


class RecommendationUnavailableError(RuntimeError):
    """Current profile or market evidence cannot be verified."""


async def get_personalized_recommendations(user_id: str) -> dict:
    user_id = str(user_id)
    try:
        risk_profile = await get_current_risk_profile(user_id)
    except Exception as exc:
        raise RecommendationUnavailableError("Unable to verify your risk profile. Please try again.") from exc

    try:
        scan = await get_latest_scan_snapshot(force=False)
    except Exception as exc:
        raise RecommendationUnavailableError("Market analysis is unavailable. Please try again.") from exc

    market_context = {
        "scan_completed_at": scan.get("completed_at"),
        "is_demo_mode": bool(scan.get("is_demo_mode", False)),
        "is_stale": bool(scan.get("is_stale", False)),
    }
    profile_key = risk_profile_cache_key(risk_profile)
    try:
        cached = await get_cached_recommendations(user_id, profile_key=profile_key)
        if cached and all(cached.get(key) == value for key, value in market_context.items()):
            cached["user_id"] = user_id
            return PersonalizedRecommendationResponse(**cached).model_dump()
    except Exception as exc:
        logger.warning("Recommendation cache unavailable or malformed: %s", exc)

    try:
        summaries = await get_monthly_summaries(user_id)
    except Exception as exc:
        logger.warning("Failed to fetch monthly summaries: %s", exc)
        summaries = []
    benchmark_closes = []
    try:
        provider = get_market_data_provider()
        symbol = (scan.get("benchmark") or {}).get("symbol", "^NSEI")
        bars, _ = await asyncio.to_thread(provider.get_history, symbol, "1y")
        benchmark_closes = [bar.close for bar in bars if bar.close is not None]
    except Exception as exc:
        logger.warning("Failed to fetch benchmark history for regime: %s", exc)

    result = await asyncio.to_thread(
        generate_recommendations,
        user_id=user_id, summaries=summaries, risk_profile=risk_profile,
        candidates=scan.get("candidates", []), benchmark_closes=benchmark_closes,
    )
    result.update(market_context)
    if result["is_stale"]:
        result["warnings"].insert(0, "Showing cached market snapshot; live refresh was unavailable.")
    result = PersonalizedRecommendationResponse(**result).model_dump()
    try:
        await cache_recommendations(user_id, result, profile_key=profile_key)
    except Exception as exc:
        logger.warning("Failed to cache recommendations: %s", exc)
    return result

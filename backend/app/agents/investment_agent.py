"""
Investment Strategy Agent.

Orchestrates personalized portfolio construction, asset allocation, and stock
discovery. Acts as the agent interface for the deterministic recommendation
engine (app.services.recommendation_engine).

In accordance with system design constraints:
  - All numerical calculation, ranking, and suitability verdict generation is
    purely deterministic.
  - The LLM is used strictly for narrative summarization or query interpretation.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.services.recommendation_engine import generate_recommendations
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import get_current_risk_profile
from app.services.investment_analysis_service import run_market_scan as _require_scan_data
from app.services.market_data_service import get_market_data_provider

logger = logging.getLogger(__name__)


async def run_investment_agent(user_id: str) -> Dict[str, Any]:
    """Execute the full investment recommendation workflow for a user.

    Fetches financial summaries and risk profile from MongoDB, pulls the
    current market scan candidate set, classifies the benchmark market regime,
    and returns a complete, deterministic personalized recommendation response.

    Parameters
    ----------
    user_id : str
        The unique user identifier.

    Returns
    -------
    dict
        Structured personalized recommendation response.
    """
    # 1. Fetch user financial summaries
    try:
        summaries = await get_monthly_summaries(user_id)
    except Exception as e:
        logger.warning("Failed to fetch monthly summaries for agent: %s", e)
        summaries = []

    # 2. Fetch user risk profile
    try:
        risk_profile = await get_current_risk_profile(user_id)
    except Exception as e:
        logger.warning("Failed to fetch risk profile for agent: %s", e)
        risk_profile = None

    # 3. Fetch market scan candidates
    try:
        scan = _require_scan_data(force=False)
        candidates = scan.get("candidates", [])
    except Exception as e:
        logger.warning("Failed to fetch market scan candidates for agent: %s", e)
        scan = {}
        candidates = []

    # 4. Fetch benchmark price history for regime classification
    benchmark_closes: List[float] = []
    try:
        provider = get_market_data_provider()
        benchmark_symbol = scan.get("benchmark", {}).get("symbol", "^NSEI")
        bars, _ = provider.get_history(benchmark_symbol, period="1y")
        benchmark_closes = [b.close for b in bars if b.close is not None]
    except Exception as e:
        logger.warning("Failed to fetch benchmark history for agent: %s", e)

    # 5. Execute deterministic recommendation engine
    return generate_recommendations(
        user_id=user_id,
        summaries=summaries,
        risk_profile=risk_profile,
        candidates=candidates,
        benchmark_closes=benchmark_closes,
    )

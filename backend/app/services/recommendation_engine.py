"""
Personalized Recommendation Engine — the top-level orchestrator.

Combines:
  - Investable surplus (surplus_calculator.py)
  - Market regime (market_regime.py)
  - Suitability assessments (suitability_engine.py)
  - Portfolio allocation (portfolio_engine.py)
  - Existing opportunity scores (scoring_engine.py, untouched)

into a ranked, personalized recommendation list.

The LLM is used ONLY at the final step to generate a natural-language
summary of the deterministic results.  It never influences ranking,
allocation, or suitability verdicts.

Design constraints:
  - All ranking and filtering is deterministic.
  - Graceful degradation: no risk profile → opportunity-score-only ranking;
    no financial data → surplus unavailable; LLM failure → template fallback.
  - The output shape is stable regardless of how much data is available.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.services.surplus_calculator import compute_investable_surplus
from app.services.market_regime import classify_market_regime
from app.services.suitability_engine import (
    assess_suitability,
    SUITABILITY_SCORES,
)
from app.services.portfolio_engine import (
    compute_allocation,
    ASSET_CLASS_DESCRIPTIONS,
)
from app.ml.risk_framing import get_surplus_allocation_framing

logger = logging.getLogger(__name__)


# ── Composite ranking weights ────────────────────────────────────────────────
# Used in the personalized_score formula.  Must sum to 1.0.

WEIGHT_OPPORTUNITY: float = 0.40
"""Weight for the existing opportunity score (0–100 from scoring_engine.py).
Captures market-signal quality independently of the user's profile."""

WEIGHT_SUITABILITY: float = 0.35
"""Weight for risk-profile suitability (0–100 from suitability_engine.py).
Ensures recommendations respect the user's risk tolerance and capacity."""

WEIGHT_ALLOCATION_AFFINITY: float = 0.25
"""Weight for how well the candidate matches the user's target allocation.
Aligns specific stock picks with the broader portfolio strategy."""

assert abs(WEIGHT_OPPORTUNITY + WEIGHT_SUITABILITY + WEIGHT_ALLOCATION_AFFINITY - 1.0) < 1e-9


# ── Candidate → Asset-class mapping ─────────────────────────────────────────
# Maps candidates to allocation buckets based on sector and volatility.

# Sectors considered "large-cap defensive" for allocation mapping
_LARGE_CAP_SECTORS = {
    "financial services", "technology", "consumer defensive",
    "healthcare", "industrials", "basic materials", "communication services",
    "consumer cyclical", "energy", "utilities", "real estate",
}


def _map_candidate_to_asset_class(candidate: Dict[str, Any]) -> str:
    """Map a candidate's sector and volatility to an asset-class bucket.

    In this version all candidates are from the Nifty 50 equity universe,
    so the mapping is between Large-Cap and Mid/Small-Cap based on
    volatility.

    Parameters
    ----------
    candidate : dict
        Candidate dict with ``risk_level`` and optionally ``sector``.

    Returns
    -------
    str
        One of "Large-Cap Equity" or "Mid/Small-Cap Equity".
    """
    risk_level = candidate.get("risk_level", "unavailable")

    if risk_level in ("high", "very_high"):
        return "Mid/Small-Cap Equity"

    # Low or moderate volatility → Large-Cap
    return "Large-Cap Equity"


def _compute_allocation_affinity(
    candidate_bucket: str,
    allocation: Dict[str, Any],
) -> float:
    """Score how well a candidate's asset-class bucket aligns with the
    user's target allocation (0–100).

    Higher weight for the candidate's bucket → higher affinity.
    """
    allocations = allocation.get("allocations", [])
    for alloc in allocations:
        if alloc.get("asset_class") == candidate_bucket:
            # The weight_pct itself serves as the affinity score
            # (a 50% allocation → 50 affinity → strong match)
            return min(alloc.get("weight_pct", 0.0), 100.0)
    return 0.0


def _compute_personalized_score(
    opportunity_score: Optional[float],
    suitability_score: float,
    allocation_affinity: float,
) -> float:
    """Compute the composite personalized ranking score (0–100).

    When opportunity_score is None, uses a neutral 50.0 so the candidate
    is not unfairly penalised or boosted.
    """
    opp = opportunity_score if opportunity_score is not None else 50.0
    score = (
        opp * WEIGHT_OPPORTUNITY
        + suitability_score * WEIGHT_SUITABILITY
        + allocation_affinity * WEIGHT_ALLOCATION_AFFINITY
    )
    return round(max(0.0, min(100.0, score)), 2)


def _rank_candidates(
    candidates: List[Dict[str, Any]],
    risk_category: Optional[str],
    allocation: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Score and rank candidates by the composite formula.

    Parameters
    ----------
    candidates : list[dict]
        Raw candidate summary dicts from the scan pipeline.
    risk_category : str | None
        User's risk category, or None if unavailable.
    allocation : dict
        Output from ``compute_allocation()``.

    Returns
    -------
    list[dict]
        Ranked recommendation dicts, sorted by personalized_score descending.
    """
    ranked: List[Dict[str, Any]] = []

    for candidate in candidates:
        symbol = candidate.get("symbol", "")
        name = candidate.get("name", "")
        opportunity_score = candidate.get("opportunity_score")
        risk_level = candidate.get("risk_level", "unavailable")

        # Suitability assessment
        if risk_category:
            suitability = assess_suitability(
                risk_category=risk_category,
                risk_level=risk_level,
                opportunity_score=opportunity_score,
                pe_ratio=None,  # Not in candidate summary; available in detail
                dividend_yield=None,
            )
        else:
            suitability = {
                "status": "unavailable",
                "notes": [
                    "Complete the risk questionnaire to receive personalised "
                    "suitability assessments."
                ],
                "compatibility_score": SUITABILITY_SCORES["unavailable"],
            }

        # Asset-class mapping and allocation affinity
        asset_class_bucket = _map_candidate_to_asset_class(candidate)
        allocation_affinity = _compute_allocation_affinity(
            asset_class_bucket, allocation
        )

        # Composite score
        personalized_score = _compute_personalized_score(
            opportunity_score,
            suitability["compatibility_score"],
            allocation_affinity,
        )

        ranked.append({
            "symbol": symbol,
            "name": name,
            "personalized_score": personalized_score,
            "opportunity_score": opportunity_score,
            "suitability_status": suitability["status"],
            "suitability_notes": suitability["notes"],
            "asset_class_bucket": asset_class_bucket,
            "allocation_for_bucket_pct": next(
                (a["weight_pct"] for a in allocation.get("allocations", [])
                 if a.get("asset_class") == asset_class_bucket),
                0.0,
            ),
            "key_signals": candidate.get("key_signals", []),
            "risk_level": risk_level,
            "sector": candidate.get("sector"),
            "latest_price": candidate.get("latest_price"),
            "price_change_pct": candidate.get("price_change_pct"),
        })

    # Sort by personalized score descending
    ranked.sort(key=lambda r: r["personalized_score"], reverse=True)

    # Assign ranks
    for i, rec in enumerate(ranked, 1):
        rec["rank"] = i

    return ranked


def _build_non_equity_guidance(
    allocation: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Generate guidance entries for non-equity buckets (Debt, Gold).

    Since the current universe only contains equity candidates, debt and
    gold allocations are surfaced as general guidance with amounts, not
    specific ticker recommendations.
    """
    guidance: List[Dict[str, Any]] = []
    equity_classes = {"Large-Cap Equity", "Mid/Small-Cap Equity"}

    for alloc in allocation.get("allocations", []):
        asset_class = alloc.get("asset_class", "")
        if asset_class not in equity_classes:
            guidance.append({
                "asset_class": asset_class,
                "monthly_amount": alloc.get("monthly_amount", 0.0),
                "weight_pct": alloc.get("weight_pct", 0.0),
                "description": ASSET_CLASS_DESCRIPTIONS.get(asset_class, ""),
                "rationale": alloc.get("rationale", ""),
            })

    return guidance


def _generate_narrative_fallback(result: Dict[str, Any]) -> str:
    """Deterministic template-based narrative when LLM is unavailable.

    This is the guaranteed fallback — always produces a valid explanation.
    """
    surplus = result.get("surplus", {})
    regime = result.get("regime", {})
    allocation = result.get("allocation", {})
    recommendations = result.get("recommendations", [])

    monthly = surplus.get("monthly_surplus", 0)
    regime_name = regime.get("regime", "Uncertain")
    risk_cat = allocation.get("risk_category_used", "Moderate")
    n_recs = len(recommendations)

    parts: List[str] = []

    if not surplus.get("sufficient_data", False):
        parts.append(
            "We don't have enough financial data yet to calculate your "
            "investable surplus. Upload more bank statements to unlock "
            "personalised allocation amounts."
        )
    elif monthly <= 0:
        ef_status = surplus.get("emergency_fund_status", "unknown")
        if ef_status == "inadequate":
            parts.append(
                "Your emergency fund is below the recommended minimum of "
                "3 months of essential expenses. We recommend building your "
                "emergency reserves before allocating funds to investments."
            )
        else:
            parts.append(
                "Based on your current income and expenses, there is no "
                "additional surplus available for investing at this time."
            )
    else:
        parts.append(
            f"Based on your financial profile, you have an estimated "
            f"₹{monthly:,.0f} available for monthly investment."
        )

    parts.append(
        f"The market is currently in a '{regime_name}' regime. "
        f"Your '{risk_cat}' risk profile has been used to tailor "
        f"the allocation and suitability assessments."
    )

    if n_recs > 0:
        top = recommendations[0]
        parts.append(
            f"The top-ranked candidate is {top.get('name', top.get('symbol', 'N/A'))} "
            f"with a personalised score of {top.get('personalized_score', 0):.0f}/100."
        )

    parts.append(
        "This analysis is for informational purposes only and does not "
        "constitute investment advice."
    )

    return " ".join(parts)


def _generate_narrative(result: Dict[str, Any]) -> str:
    """Generate an LLM-narrated summary of the deterministic results.

    Falls back to ``_generate_narrative_fallback`` on any LLM failure.

    The LLM receives the pre-computed result and is instructed to
    summarize it — it never computes, estimates, or invents numbers.
    """
    try:
        from groq import Groq

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            logger.debug("GROQ_API_KEY not set; using template narrative.")
            return _generate_narrative_fallback(result)

        client = Groq(api_key=api_key)

        # Build a concise data summary for the LLM
        surplus = result.get("surplus", {})
        regime = result.get("regime", {})
        allocation = result.get("allocation", {})
        recommendations = result.get("recommendations", [])[:5]

        data_summary = (
            f"Monthly investable surplus: ₹{surplus.get('monthly_surplus', 0):,.0f}\n"
            f"Emergency fund status: {surplus.get('emergency_fund_status', 'unknown')}\n"
            f"Market regime: {regime.get('regime', 'Uncertain')}\n"
            f"Risk category: {allocation.get('risk_category_used', 'Moderate')}\n"
            f"Top recommendations: {', '.join(r.get('symbol', '') for r in recommendations)}\n"
        )

        system_prompt = (
            "You are a certified financial advisor AI summarising a personalised "
            "investment analysis for a user. The analysis was computed by a "
            "deterministic engine. Your job is to narrate it clearly in 3–5 "
            "sentences.\n\n"
            "RULES:\n"
            "- Do NOT alter any numbers, rankings, or suitability verdicts.\n"
            "- Do NOT recommend specific products, funds, or stocks beyond "
            "what is in the analysis.\n"
            "- Use plain language accessible to someone with no financial "
            "background.\n"
            "- End with a brief disclaimer that this is informational only.\n"
        )

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": data_summary},
            ],
            temperature=0.3,
            max_tokens=300,
        )

        narrative = response.choices[0].message.content
        if narrative and narrative.strip():
            return narrative.strip()

        return _generate_narrative_fallback(result)

    except Exception as e:
        logger.warning("LLM narrative generation failed: %s. Using fallback.", e)
        return _generate_narrative_fallback(result)


# ── Public API ───────────────────────────────────────────────────────────────

def generate_recommendations(
    user_id: str,
    summaries: List[Dict[str, Any]],
    risk_profile: Optional[Dict[str, Any]],
    candidates: List[Dict[str, Any]],
    benchmark_closes: List[float],
) -> Dict[str, Any]:
    """Generate personalised investment recommendations.

    This is the top-level orchestrator that calls all sub-engines in
    sequence and assembles the final result.

    Parameters
    ----------
    user_id : str
        The authenticated user's ID.
    summaries : list[dict]
        Monthly summary documents from MongoDB.
    risk_profile : dict | None
        The user's current risk profile document, or None if unassessed.
    candidates : list[dict]
        Candidate summary dicts from the most recent market scan.
    benchmark_closes : list[float]
        Chronologically sorted benchmark closing prices (~1 year).

    Returns
    -------
    dict
        Complete recommendation response with surplus, regime, allocation,
        ranked recommendations, non-equity guidance, narrative, and warnings.
    """
    warnings: List[str] = []
    generated_at = datetime.now(tz=timezone.utc).isoformat()

    # ── 1. Compute investable surplus ────────────────────────────────────
    surplus = compute_investable_surplus(summaries)
    if not surplus["sufficient_data"]:
        warnings.append(
            "Insufficient financial data for surplus calculation. "
            "Upload more bank statements to enable personalised allocation."
        )

    # ── 2. Classify market regime ────────────────────────────────────────
    regime = classify_market_regime(benchmark_closes)

    # ── 3. Extract risk category ─────────────────────────────────────────
    risk_category: Optional[str] = None
    if risk_profile:
        risk_category = risk_profile.get("final_category")
        if not risk_category:
            risk_category = risk_profile.get("risk_category")

    if not risk_category:
        warnings.append(
            "No risk profile available. Recommendations are based on "
            "opportunity scores only. Complete the risk questionnaire "
            "for personalised suitability and allocation."
        )

    # ── 4. Compute portfolio allocation ──────────────────────────────────
    allocation = compute_allocation(
        risk_category=risk_category or "Moderate",
        regime=regime["regime"],
        monthly_surplus=surplus["monthly_surplus"],
        emergency_fund_status=surplus["emergency_fund_status"],
    )

    # ── 5. Rank candidates ───────────────────────────────────────────────
    recommendations = _rank_candidates(
        candidates=candidates,
        risk_category=risk_category,
        allocation=allocation,
    )

    # Filter out candidates with no opportunity score (no data)
    scored_recs = [r for r in recommendations if r.get("opportunity_score") is not None]
    unscored_count = len(recommendations) - len(scored_recs)
    if unscored_count > 0:
        warnings.append(
            f"{unscored_count} candidate(s) excluded from ranking due to "
            "insufficient market data."
        )

    # ── 6. Build non-equity guidance ─────────────────────────────────────
    non_equity_guidance = _build_non_equity_guidance(allocation)

    # ── 7. Get framing guidance ──────────────────────────────────────────
    framing = get_surplus_allocation_framing(risk_category)

    # ── 8. Assemble result ───────────────────────────────────────────────
    result = {
        "user_id": user_id,
        "surplus": {
            "monthly_surplus": surplus["monthly_surplus"],
            "emergency_fund_status": surplus["emergency_fund_status"],
            "emergency_months_covered": surplus.get("emergency_months_covered"),
            "sufficient_data": surplus["sufficient_data"],
            "constraints_applied": surplus.get("constraints_applied", []),
        },
        "regime": {
            "regime": regime["regime"],
            "confidence": regime["confidence"],
            "description": regime["description"],
        },
        "allocation": allocation,
        "recommendations": scored_recs,
        "non_equity_guidance": non_equity_guidance,
        "framing": framing,
        "warnings": warnings,
        "generated_at": generated_at,
        "has_risk_profile": risk_category is not None,
        "risk_category_used": risk_category or "Moderate",
    }

    # ── 9. Generate narrative (LLM or fallback) ─────────────────────────
    result["narrative"] = _generate_narrative(result)

    # Standard disclaimer (always appended)
    result["disclaimer"] = (
        "This analysis is for informational purposes only. It does not "
        "constitute investment advice, a recommendation to buy/sell any "
        "financial instrument, or a guarantee of future performance. "
        "Past performance is not indicative of future results."
    )

    return result

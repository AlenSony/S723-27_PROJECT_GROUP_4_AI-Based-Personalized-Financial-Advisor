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

import hashlib
import json
import logging
import math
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
from app.ml.risk_profiler import compute_goal_effective_category
from app.services.llm_gateway import call_llm_with_fallback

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


_VALID_BUCKETS = {
    "Large-Cap Equity",
    "Mid/Small-Cap Equity",
    "Debt/Fixed Income",
    "Gold/Commodity",
}

# Market-cap threshold for Large-Cap vs Mid/Small-Cap in INR (~Rs 75,000 Cr)
_LARGE_CAP_MIN_MARKET_CAP_INR = 750_000_000_000.0
MAX_PER_SECTOR_TOP_N = 2
TOP_N_SECTOR_CAP_WINDOW = 10


def _map_candidate_to_asset_class(candidate: Dict[str, Any]) -> str:
    """Map a candidate to an asset-class bucket using explicit index/ETF bucket
    metadata or market cap — NOT volatility for large-cap stocks.
    """
    explicit_bucket = candidate.get("bucket")
    if explicit_bucket in _VALID_BUCKETS:
        return str(explicit_bucket)

    sym = str(candidate.get("symbol") or "").upper()
    if "GOLD" in sym:
        return "Gold/Commodity"
    if "LIQUID" in sym or "GILT" in sym or "BOND" in sym:
        return "Debt/Fixed Income"
    if "MID" in sym or "JUNIOR" in sym or "NEXT50" in sym or "SMALL" in sym:
        return "Mid/Small-Cap Equity"

    market_cap = candidate.get("market_cap")
    if market_cap is None and isinstance(candidate.get("fundamentals"), dict):
        market_cap = candidate["fundamentals"].get("market_cap")
    if market_cap is not None:
        return (
            "Large-Cap Equity"
            if float(market_cap) >= _LARGE_CAP_MIN_MARKET_CAP_INR
            else "Mid/Small-Cap Equity"
        )

    # Fallback for synthetic test dicts that lack bucket and market_cap
    risk_level = candidate.get("risk_level", "unavailable")
    if risk_level in ("high", "very_high"):
        return "Mid/Small-Cap Equity"
    return "Large-Cap Equity"


def _compute_allocation_affinity(
    candidate_bucket: str,
    allocation: Dict[str, Any],
    within_bucket_percentile: float = 1.0,
) -> float:
    """Score how well a candidate's asset-class bucket aligns with the
    user's target allocation (0–100), scaled by within-bucket standing so it is
    not an identical constant for every stock in the same bucket.
    """
    allocations = allocation.get("allocations", [])
    max_weight = max((a.get("weight_pct", 0.0) for a in allocations), default=0.0)
    for alloc in allocations:
        if alloc.get("asset_class") == candidate_bucket:
            w = float(alloc.get("weight_pct", 0.0))
            if w <= 0:
                return 0.0
            # Normalise bucket weight relative to the portfolio's largest bucket (0–100 scale)
            relative_bucket_weight = (w / max_weight * 100.0) if max_weight > 0 else w
            # Blend bucket target share (70%) with within-bucket standing (30%)
            affinity = 0.70 * relative_bucket_weight + 0.30 * (within_bucket_percentile * 100.0)
            return round(min(100.0, max(0.0, affinity)), 2)
    return 0.0


def _compute_personalized_score(
    opportunity_score: Optional[float],
    suitability_score: float,
    allocation_affinity: float,
) -> float:
    """Compute the composite personalized ranking score (0–100)."""
    opp = opportunity_score if opportunity_score is not None else 50.0
    score = (
        opp * WEIGHT_OPPORTUNITY
        + suitability_score * WEIGHT_SUITABILITY
        + allocation_affinity * WEIGHT_ALLOCATION_AFFINITY
    )
    return round(max(0.0, min(100.0, score)), 2)


def _apply_sector_cap(
    sorted_recs: List[Dict[str, Any]],
    max_per_sector: int = MAX_PER_SECTOR_TOP_N,
    top_n: int = TOP_N_SECTOR_CAP_WINDOW,
) -> List[Dict[str, Any]]:
    """Enforce at most *max_per_sector* candidates per equity sector in the top *top_n*."""
    if len(sorted_recs) <= max_per_sector:
        return sorted_recs

    primary: List[Dict[str, Any]] = []
    deferred: List[Dict[str, Any]] = []
    sector_counts: Dict[str, int] = {}

    for rec in sorted_recs:
        sector_key = (rec.get("sector") or "").strip().lower()
        bucket = rec.get("asset_class_bucket", "")
        # Don't cap ETFs / non-sector instruments or items once top_n is filled
        if len(primary) < top_n and sector_key and bucket in ("Large-Cap Equity", "Mid/Small-Cap Equity"):
            count = sector_counts.get(sector_key, 0)
            if count >= max_per_sector:
                deferred.append(rec)
                continue
            sector_counts[sector_key] = count + 1
        primary.append(rec)

    # Insert deferred items after the top_n window (or at the end if fewer than top_n)
    insert_pos = min(len(primary), top_n)
    return primary[:insert_pos] + deferred + primary[insert_pos:]


def _rank_candidates(
    candidates: List[Dict[str, Any]],
    risk_category: Optional[str],
    allocation: Dict[str, Any],
    regime: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Score and rank candidates with regime suitability gating, meaningful
    within-bucket allocation affinity, and sector concentration capping.
    """
    active_regime = regime or allocation.get("regime_used", "Uncertain")
    defensive_regime = active_regime in ("Bear", "Volatile")

    # Pre-compute within-bucket opportunity score percentiles so allocation_affinity
    # differentiates candidates within the same bucket.
    bucket_groups: Dict[str, List[float]] = {}
    for c in candidates:
        b = _map_candidate_to_asset_class(c)
        opp_val = c.get("opportunity_score")
        if opp_val is not None:
            bucket_groups.setdefault(b, []).append(float(opp_val))
    for b in bucket_groups:
        bucket_groups[b].sort()

    def _within_bucket_pct(bucket_name: str, opp_val: Optional[float]) -> float:
        scores = bucket_groups.get(bucket_name, [])
        if not scores or opp_val is None or len(scores) == 1:
            return 1.0
        idx = sum(1 for s in scores if s <= opp_val) - 1
        return max(0.0, min(1.0, idx / (len(scores) - 1)))

    ranked: List[Dict[str, Any]] = []

    for candidate in candidates:
        symbol = candidate.get("symbol", "")
        name = candidate.get("name", "")
        opportunity_score = candidate.get("opportunity_score")
        risk_level = candidate.get("risk_level", "unavailable")
        if hasattr(risk_level, "value"):
            risk_level = risk_level.value

        fundamentals = candidate.get("fundamentals") if isinstance(candidate.get("fundamentals"), dict) else {}
        pe_ratio = candidate.get("pe_ratio")
        if pe_ratio is None and fundamentals:
            pe_ratio = fundamentals.get("pe_ratio")

        dividend_yield = candidate.get("dividend_yield")
        if dividend_yield is None and fundamentals:
            dividend_yield = fundamentals.get("dividend_yield")

        above_sma_200 = candidate.get("above_sma_200")
        if above_sma_200 is None:
            # Infer from key_signals if not explicitly on the dict
            sigs = " ".join(candidate.get("key_signals", [])).lower()
            if "below 200-day" in sigs:
                above_sma_200 = False
            elif "above 200-day" in sigs:
                above_sma_200 = True

        asset_class_bucket = _map_candidate_to_asset_class(candidate)

        if risk_category:
            suitability = assess_suitability(
                risk_category=risk_category,
                risk_level=risk_level,
                opportunity_score=opportunity_score,
                pe_ratio=pe_ratio,
                dividend_yield=dividend_yield,
            )
            suitability = {
                "status": suitability["status"],
                "notes": list(suitability["notes"]),
                "compatibility_score": suitability["compatibility_score"],
            }
        else:
            suitability = {
                "status": "unavailable",
                "notes": [
                    "Complete the risk questionnaire to receive personalised "
                    "suitability assessments."
                ],
                "compatibility_score": SUITABILITY_SCORES["unavailable"],
            }

        # Regime gate: in Bear or Volatile regime, stocks below their 200-day SMA
        # cannot be labeled "suitable" — cap at "caution" with a plain-language reason.
        if (
            defensive_regime
            and above_sma_200 is False
            and asset_class_bucket in ("Large-Cap Equity", "Mid/Small-Cap Equity")
        ):
            if suitability["status"] == "suitable":
                suitability["status"] = "caution"
                suitability["compatibility_score"] = SUITABILITY_SCORES["caution"]
            gate_note = (
                f"Caution: In the current {active_regime} market regime, this stock is trading "
                "below its 200-day moving average (long-term downtrend)."
            )
            if gate_note not in suitability["notes"]:
                suitability["notes"].insert(0, gate_note)

        pct_in_bucket = _within_bucket_pct(asset_class_bucket, opportunity_score)
        allocation_affinity = _compute_allocation_affinity(
            asset_class_bucket,
            allocation,
            within_bucket_percentile=pct_in_bucket,
        )

        personalized_score = _compute_personalized_score(
            opportunity_score,
            suitability["compatibility_score"],
            allocation_affinity,
        )

        # Unprofiled discovery uses market opportunity alone.
        if not risk_category:
            personalized_score = opportunity_score if opportunity_score is not None else 0.0
        # In Bear/Volatile regimes, lean personalized ranking toward lower volatility.
        elif defensive_regime:
            vol_adjust = {"low": +4.0, "moderate": +1.0, "high": -4.0, "very_high": -8.0}.get(str(risk_level), 0.0)
            personalized_score = round(max(0.0, min(100.0, personalized_score + vol_adjust)), 2)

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

    ranked.sort(key=lambda r: r["personalized_score"], reverse=True)
    if risk_category:
        # Diversify within each suitability tier so a sector cap cannot promote
        # a caution candidate above a candidate that fits the user's risk.
        ranked = [
            rec
            for status in ("suitable", "caution", "unavailable", "unsuitable")
            for rec in _apply_sector_cap(
                [r for r in ranked if r["suitability_status"] == status],
                max_per_sector=MAX_PER_SECTOR_TOP_N,
                top_n=TOP_N_SECTOR_CAP_WINDOW,
            )
        ]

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
    parts.extend(c for c in allocation.get("constraints", []) if c.startswith("Goal risk limit:"))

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


_NARRATIVE_CACHE: Dict[str, str] = {}


def _compute_narrative_hash(result: Dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash of the core recommendation output."""
    surplus = result.get("surplus", {})
    regime = result.get("regime", {})
    allocation = result.get("allocation", {})
    recs = result.get("recommendations", [])[:5]
    payload = {
        "monthly_surplus": round(float(surplus.get("monthly_surplus", 0.0)), 0),
        "sufficient_data": bool(surplus.get("sufficient_data", False)),
        "emergency_fund_status": surplus.get("emergency_fund_status"),
        "regime": regime.get("regime"),
        "risk_category": allocation.get("risk_category_used"),
        "constraints": allocation.get("constraints", []),
        "allocations": [
            (a.get("asset_class"), round(float(a.get("weight_pct", 0.0)), 1))
            for a in allocation.get("allocations", [])
        ],
        "top_recs": [
            (r.get("symbol"), round(float(r.get("personalized_score", 0.0)), 1), r.get("suitability_status"))
            for r in recs
        ],
    }
    canonical = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _generate_narrative(result: Dict[str, Any]) -> str:
    """Generate an LLM-narrated summary of the deterministic results, cached by content hash
    and validated as strict JSON ``{"narrative": "..."}`` with deterministic fallback.
    """
    cache_key = _compute_narrative_hash(result)
    if cache_key in _NARRATIVE_CACHE:
        return _NARRATIVE_CACHE[cache_key]

    try:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            logger.debug("GROQ_API_KEY not set; using template narrative.")
            fallback = _generate_narrative_fallback(result)
            return fallback

        surplus = result.get("surplus", {})
        regime = result.get("regime", {})
        allocation = result.get("allocation", {})
        recommendations = result.get("recommendations", [])[:5]

        data_summary = (
            f"Monthly investable surplus: ₹{surplus.get('monthly_surplus', 0):,.0f}\n"
            f"Emergency fund status: {surplus.get('emergency_fund_status', 'unknown')}\n"
            f"Market regime: {regime.get('regime', 'Uncertain')}\n"
            f"Risk category: {allocation.get('risk_category_used', 'Moderate')}\n"
            f"Allocation constraints: {allocation.get('constraints', [])}\n"
            f"Allocation amounts and percentages: {json.dumps(allocation.get('allocations', []), ensure_ascii=False)}\n"
            f"Ranked candidates and suitability: {json.dumps(recommendations, ensure_ascii=False)}\n"
        )

        system_prompt = (
            "You are a financial analysis assistant summarising a personalised "
            "investment analysis for a user. The analysis was computed by a "
            "deterministic engine. Respond ONLY with a valid JSON object containing "
            "a single key \"narrative\" whose value is a 3–5 sentence summary string.\n\n"
            "RULES:\n"
            "- Do NOT alter any numbers, rankings, or suitability verdicts.\n"
            "- Only use the supplied amounts and percentages; do not invent returns or allocations.\n"
            "- Preserve caution labels; never endorse unsuitable or unavailable candidates.\n"
            "- Do NOT recommend specific products, funds, or stocks beyond "
            "what is in the analysis.\n"
            "- Use plain language accessible to someone with no financial background.\n"
            "- Format money in Indian rupees with Indian digit grouping.\n"
            "- End with a brief disclaimer that this is informational only.\n"
        )

        # The gateway owns the compatible httpx client and configured models.
        response, _ = call_llm_with_fallback(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": data_summary},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=1000,
        )

        raw_content = (response.choices[0].message.content or "").strip()
        if raw_content:
            parsed = json.loads(raw_content)
            narrative = parsed.get("narrative") if isinstance(parsed, dict) else None
            if isinstance(narrative, str) and narrative.strip():
                clean_narrative = narrative.strip()
                _NARRATIVE_CACHE[cache_key] = clean_narrative
                return clean_narrative

        fallback = _generate_narrative_fallback(result)
        return fallback

    except Exception as e:
        logger.warning("LLM narrative generation failed: %s. Using fallback.", e)
        fallback = _generate_narrative_fallback(result)
        return fallback


# ── Public API ───────────────────────────────────────────────────────────────

def _profile_constraints(profile: Optional[Dict[str, Any]]) -> tuple[Optional[str], List[str], Optional[str]]:
    """Resolve a common plan using the strictest goal cap and funding guard.

    The API has no goal selector or separate goal funding pools, so the shared
    allocation must satisfy every declared goal, including withdrawal needs.
    """
    if not profile:
        return None, [], None
    ranks = {"Conservative": 0, "Moderate": 1, "Aggressive": 2}
    category = profile.get("final_category") or profile.get("risk_category")
    if category not in ranks:
        return None, [], "Investment planning paused: complete a valid risk assessment."

    original_category = category
    for goal in profile.get("goals") or []:
        caps = [category]
        stored_cap = goal.get("effective_category")
        if stored_cap in ranks:
            caps.append(stored_cap)
        horizon = goal.get("horizon_years")
        if isinstance(horizon, (int, float)) and math.isfinite(horizon) and horizon > 0:
            caps.append(compute_goal_effective_category(
                original_category, horizon, bool(goal.get("may_need_early_withdrawal")),
            ))
        elif goal.get("may_need_early_withdrawal"):
            caps.append("Conservative")
        category = min(caps, key=ranks.__getitem__)

    constraints = []
    if category != original_category:
        constraints.append(
            f"Goal risk limit: the shared allocation and suitability use {category} "
            f"instead of {original_category} to respect the most restrictive goal "
            "horizon or early-withdrawal requirement."
        )

    guidance = profile.get("guidance") or {}
    reason = None
    if profile.get("needs_reassessment"):
        reason = "Update your risk assessment before planning investment contributions."
    elif profile.get("confidence") == "low":
        reason = guidance.get("message") or "Verify your financial details before planning investment contributions."
    elif guidance.get("status") in {
        "verify_finances", "verify_reserves", "cash_flow_first", "build_reserves",
        "review_debt", "adjust_goals",
    }:
        reason = guidance.get("message") or "Resolve your financial planning requirements before investing."
    if reason:
        reason = f"Investment planning paused: {reason} Contribution amounts and personalised candidates are withheld."
    return category, constraints, reason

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
    risk_category, profile_constraints, blocking_reason = _profile_constraints(risk_profile)
    warnings.extend(profile_constraints)
    if blocking_reason:
        warnings.insert(0, blocking_reason)
        surplus["monthly_surplus"] = 0.0
        surplus.setdefault("constraints_applied", []).append(blocking_reason)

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
        regime_confidence=regime.get("confidence_score"),
    )
    allocation["constraints"].extend(profile_constraints)
    if blocking_reason:
        allocation["constraints"].append(blocking_reason)

    # ── 5. Rank candidates ───────────────────────────────────────────────
    recommendations = _rank_candidates(
        candidates=[] if blocking_reason else candidates,
        risk_category=risk_category,
        allocation=allocation,
        regime=regime["regime"],
    )

    # Filter out candidates with no opportunity score (no data)
    scored_recs = [r for r in recommendations if r.get("opportunity_score") is not None]
    unscored_count = len(recommendations) - len(scored_recs)
    if unscored_count > 0:
        warnings.append(
            f"{unscored_count} candidate(s) excluded from ranking due to "
            "insufficient market data."
        )

    if risk_category and not blocking_reason:
        eligible_recs = [
            rec for rec in scored_recs
            if rec["suitability_status"] in ("suitable", "caution")
            and rec["allocation_for_bucket_pct"] > 0
        ]
        excluded_count = len(scored_recs) - len(eligible_recs)
        if excluded_count:
            warnings.append(
                f"{excluded_count} candidate(s) excluded from your shortlist because "
                f"they exceed your {risk_category} risk limits, lack a risk assessment, "
                "or belong to an asset class with no target allocation."
            )
        scored_recs = eligible_recs
        if scored_recs:
            warnings.append(
                f"Your shortlist uses your {risk_category} risk profile. Suitable "
                "investments appear first, followed by candidates requiring caution. "
                "Within each group, market signals, target allocation and sector "
                "diversification determine the order."
            )
        else:
            warnings.append(
                f"No scored investments currently match your {risk_category} risk "
                "limits and target allocation. Refresh market data to check again."
            )

    # Filtering must leave contiguous ranks in the API and advisor chat.
    for rank, rec in enumerate(scored_recs, 1):
        rec["rank"] = rank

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
    # A blocked plan must explain the required action, never narrate stock picks.
    result["narrative"] = blocking_reason if blocking_reason else _generate_narrative(result)

    # Standard disclaimer (always appended)
    result["disclaimer"] = (
        "This analysis is for informational purposes only. It does not "
        "constitute investment advice, a recommendation to buy/sell any "
        "financial instrument, or a guarantee of future performance. "
        "Past performance is not indicative of future results."
    )

    return result

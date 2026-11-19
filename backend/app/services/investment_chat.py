"""Grounded investment-tool filtering and chat rendering, without LLM stock picks."""
from typing import Literal, Optional

from pydantic import BaseModel, Field
from app.utils.currency import format_inr


class InvestmentFilters(BaseModel):
    symbols: Optional[list[str]] = Field(None, max_length=10)
    query: Optional[str] = Field(None, max_length=100)
    sector: Optional[str] = Field(None, max_length=80)
    risk_level: Optional[Literal["low", "moderate", "high", "very_high"]] = None
    asset_class: Optional[Literal[
        "Large-Cap Equity", "Mid/Small-Cap Equity", "Debt/Fixed Income", "Gold/Commodity",
    ]] = None
    limit: int = Field(5, ge=1, le=10)


def _sector(value: str) -> str:
    value = value.strip().casefold()
    return {"it": "technology", "information technology": "technology",
            "banking": "financial services", "financials": "financial services"}.get(value, value)


def build_investment_tool_result(recs: dict, filters: InvestmentFilters) -> dict:
    surplus = recs.get("surplus", {})
    allocation = recs.get("allocation", {})
    warnings = list(recs.get("warnings", []))
    reason = next((w for w in warnings if w.startswith("Investment planning paused:")), None)
    if not reason and not recs.get("has_risk_profile"):
        reason = "Complete your risk assessment before requesting personalised investment picks."
    if not reason and not surplus.get("sufficient_data"):
        reason = "Upload recent bank statements so your investable surplus can be verified."
    if not reason and allocation.get("total_monthly", 0) <= 0:
        reason = next(iter(surplus.get("constraints_applied", [])),
                      "There is no verified monthly surplus available for investment contributions.")

    # Filtering narrows eligible recommendations; it cannot override risk limits.
    candidates = [r for r in recs.get("recommendations", [])
                  if r.get("suitability_status") in {"suitable", "caution"}]
    if filters.symbols is not None:
        symbols = {s.strip().upper() for s in filters.symbols}
        candidates = [r for r in candidates if r.get("symbol", "").upper() in symbols
                      or r.get("symbol", "").upper().removesuffix(".NS") in symbols]
    if filters.query:
        query = filters.query.strip().casefold()
        candidates = [r for r in candidates if query in r.get("name", "").casefold()
                      or query in r.get("symbol", "").casefold()]
    if filters.sector:
        candidates = [r for r in candidates if _sector(r.get("sector") or "") == _sector(filters.sector)]
    if filters.asset_class:
        candidates = [r for r in candidates if r.get("asset_class_bucket") == filters.asset_class]
    if filters.risk_level:
        candidates = [r for r in candidates if r.get("risk_level") == filters.risk_level]
    matches = len(candidates)
    status = "blocked" if reason else "ready" if matches else "no_matches"
    if status == "no_matches":
        reason = "No eligible candidates in the current market scan match those filters. Try another company, sector or asset class."
    return {
        "recommendation_status": status,
        "reason": reason,
        "insufficient_data": not surplus.get("sufficient_data", False) or not recs.get("has_risk_profile", False),
        "surplus": surplus,
        "risk_category_used": recs.get("risk_category_used"),
        "has_risk_profile": recs.get("has_risk_profile", False),
        "market_regime": recs.get("regime", {}),
        "allocation": allocation.get("allocations", []),
        "allocation_constraints": allocation.get("constraints", []),
        "top_recommendations": candidates[:filters.limit] if status == "ready" else [],
        "matched_candidates": matches if status == "ready" else 0,
        "filters": filters.model_dump(exclude_none=True),
        "warnings": warnings,
        "framing": recs.get("framing", {}),
        "generated_at": recs.get("generated_at"),
        "scan_completed_at": recs.get("scan_completed_at"),
        "is_stale": recs.get("is_stale", False),
        "is_demo_mode": recs.get("is_demo_mode", False),
        "disclaimer": recs.get("disclaimer", "This analysis is informational only and does not constitute investment advice."),
    }


def build_investment_chat_response(result: dict) -> dict:
    """Render only this turn's verified picks, amounts and constraint messages."""
    ready = result.get("recommendation_status") == "ready"
    parts = []
    if result.get("is_demo_mode"):
        parts.append("DEMO MODE: prices and market data are illustrative.")
    if result.get("is_stale"):
        parts.append("These results use a cached market snapshot; live refresh was unavailable.")
    if ready:
        parts.append(f"For your {result.get('risk_category_used')} risk category, these candidates match your request:")
        for pick in result.get("top_recommendations", []):
            line = f"{pick['name']} ({pick['symbol']}): {pick['suitability_status']}"
            if pick.get("personalized_score") is not None:
                line += f", personalised score {pick['personalized_score']}/100"
            notes = pick.get("suitability_notes", [])
            if notes:
                line += ". " + " ".join(notes)
            parts.append(line)
        allocations = result.get("allocation", [])
        if allocations:
            parts.append("Monthly allocation: " + "; ".join(
                f"{a['asset_class']}: {a['weight_pct']}% (₹{format_inr(a['monthly_amount'])})"
                for a in allocations
            ) + ".")
    else:
        parts.append(result.get("reason") or "I couldn't verify current investment recommendations. Please try again.")
    parts.extend(result.get("warnings", []))
    if result.get("scan_completed_at"):
        parts.append(f"Market scan: {result['scan_completed_at']}.")
    parts.append(result.get("disclaimer") or "This analysis is informational only and does not constitute investment advice.")
    figures = []
    if ready:
        figures = [
            {"label": "Risk category", "value": str(result.get("risk_category_used")), "source_tool": "get_investment_recommendations"},
            {"label": "Monthly investable surplus", "value": "₹" + format_inr(result["surplus"]["monthly_surplus"]), "source_tool": "get_investment_recommendations"},
            {"label": "Market regime", "value": str(result.get("market_regime", {}).get("regime", "Uncertain")), "source_tool": "get_investment_recommendations"},
        ]
    return {
        "summary": "\n\n".join(dict.fromkeys(parts)),
        "key_figures": figures,
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": True,
        "insufficient_data_note": result.get("reason") if result.get("insufficient_data") else None,
    }

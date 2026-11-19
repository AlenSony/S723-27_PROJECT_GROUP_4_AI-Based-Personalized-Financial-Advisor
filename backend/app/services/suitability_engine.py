"""
Investment Suitability Engine — deterministic compatibility assessment.

Maps {risk_category, asset_volatility_class} → suitability_verdict using
a static lookup table.  Generates human-readable suitability notes that
explain the verdict.

Design constraints:
  - Never consults an LLM or ML model.
  - The lookup table is the single source of truth for all suitability
    verdicts.  Adding a new risk category or volatility class requires
    only extending the table — no code changes.
  - Compatible with the ``risk_framing.py`` framing module, which
    controls the TONE of notes (not the verdict itself).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# ── Suitability lookup table ─────────────────────────────────────────────────
# Key: (risk_category, risk_level_of_asset)
# Value: suitability verdict
#
# risk_category: from the user's risk profile ("Conservative", "Moderate", "Aggressive")
# risk_level:    from the asset's volatility classification ("low", "moderate", "high", "very_high")
#                as produced by classify_risk_level() in scoring_engine.py

SUITABILITY_TABLE: Dict[tuple[str, str], str] = {
    # Conservative investors
    ("Conservative", "low"): "suitable",
    ("Conservative", "moderate"): "caution",
    ("Conservative", "high"): "unsuitable",
    ("Conservative", "very_high"): "unsuitable",
    # Moderate investors
    ("Moderate", "low"): "suitable",
    ("Moderate", "moderate"): "suitable",
    ("Moderate", "high"): "caution",
    ("Moderate", "very_high"): "unsuitable",
    # Aggressive investors
    ("Aggressive", "low"): "suitable",
    ("Aggressive", "moderate"): "suitable",
    ("Aggressive", "high"): "suitable",
    ("Aggressive", "very_high"): "caution",
}

# ── Suitability score mapping ────────────────────────────────────────────────
# Numeric score used in the composite ranking formula.

SUITABILITY_SCORES: Dict[str, float] = {
    "suitable": 100.0,
    "caution": 50.0,
    "unsuitable": 0.0,
    "unavailable": 50.0,  # neutral when we can't assess
}


# ── Note templates ───────────────────────────────────────────────────────────
# Deterministic note generation based on verdict.  These are human-readable
# explanations that reference specific factors.

_NOTE_TEMPLATES: Dict[str, str] = {
    "suitable": (
        "This investment's risk profile ({risk_level} volatility) aligns well "
        "with your {risk_category} risk category."
    ),
    "caution": (
        "This investment's volatility ({risk_level}) is at the boundary of "
        "what is typically appropriate for a {risk_category} investor. "
        "Consider your comfort with potential price fluctuations."
    ),
    "unsuitable": (
        "This investment's volatility ({risk_level}) exceeds the typical "
        "comfort zone for a {risk_category} investor. The price swings "
        "may be larger than appropriate for your risk profile."
    ),
}


def _generate_notes(
    verdict: str,
    risk_category: str,
    risk_level: str,
    opportunity_score: Optional[float] = None,
    pe_ratio: Optional[float] = None,
    dividend_yield: Optional[float] = None,
) -> List[str]:
    """Generate human-readable suitability notes.

    All notes are deterministic template expansions — never LLM-generated.
    """
    notes: List[str] = []

    # Primary suitability note
    template = _NOTE_TEMPLATES.get(verdict)
    if template:
        notes.append(
            template.format(risk_level=risk_level, risk_category=risk_category)
        )

    # Supplementary notes based on available data
    if opportunity_score is not None:
        if opportunity_score >= 70:
            notes.append(
                f"Opportunity score ({opportunity_score:.0f}/100) indicates "
                "strong quantitative signals — this is a model-based signal, "
                "not a buy recommendation."
            )
        elif opportunity_score < 30:
            notes.append(
                f"Opportunity score ({opportunity_score:.0f}/100) is below "
                "average, indicating weaker quantitative signals at this time."
            )

    if pe_ratio is not None:
        if pe_ratio <= 0:
            notes.append(
                "Company is currently reporting net losses (negative P/E ratio). "
                "This adds additional risk beyond volatility."
            )
        elif pe_ratio > 40:
            notes.append(
                f"P/E ratio ({pe_ratio:.1f}) is elevated, suggesting a "
                "stretched valuation relative to earnings."
            )

    if dividend_yield is not None and dividend_yield > 0.03:
        notes.append(
            f"Dividend yield ({dividend_yield * 100:.1f}%) is above average, "
            "which may partially offset price volatility."
        )

    return notes


# ── Public API ───────────────────────────────────────────────────────────────

def assess_suitability(
    risk_category: str,
    risk_level: str,
    opportunity_score: Optional[float] = None,
    pe_ratio: Optional[float] = None,
    dividend_yield: Optional[float] = None,
) -> Dict[str, Any]:
    """Assess suitability of a single investment for a given risk profile.

    Parameters
    ----------
    risk_category : str
        User's final risk category: "Conservative", "Moderate", or "Aggressive".
    risk_level : str
        Asset's volatility classification: "low", "moderate", "high",
        "very_high", or "unavailable".
    opportunity_score : float | None
        Existing 0–100 opportunity score from the scoring engine.
    pe_ratio : float | None
        Price-to-earnings ratio (trailing).
    dividend_yield : float | None
        Dividend yield as a decimal (e.g., 0.025 = 2.5%).

    Returns
    -------
    dict
        {
            "status": str,               # "suitable" | "caution" | "unsuitable" | "unavailable"
            "notes": list[str],          # Human-readable explanations
            "compatibility_score": float, # 0–100 numeric score for ranking
        }
    """
    # Handle unavailable inputs
    if risk_level == "unavailable" or risk_level is None:
        return {
            "status": "unavailable",
            "notes": [
                "Suitability cannot be assessed: asset volatility data is unavailable."
            ],
            "compatibility_score": SUITABILITY_SCORES["unavailable"],
        }

    if risk_category not in ("Conservative", "Moderate", "Aggressive"):
        return {
            "status": "unavailable",
            "notes": [
                "Suitability cannot be assessed: risk profile category is "
                f"unrecognised ('{risk_category}'). Complete the risk "
                "questionnaire to receive personalised suitability assessments."
            ],
            "compatibility_score": SUITABILITY_SCORES["unavailable"],
        }

    # Table lookup
    key = (risk_category, risk_level)
    verdict = SUITABILITY_TABLE.get(key)

    if verdict is None:
        # Defensive: should never happen with valid inputs
        logger.warning(
            "Suitability table miss for key %s — defaulting to 'unavailable'", key
        )
        return {
            "status": "unavailable",
            "notes": [
                f"Suitability assessment is not available for the combination "
                f"of {risk_category} profile and {risk_level} volatility."
            ],
            "compatibility_score": SUITABILITY_SCORES["unavailable"],
        }

    notes = _generate_notes(
        verdict, risk_category, risk_level,
        opportunity_score=opportunity_score,
        pe_ratio=pe_ratio,
        dividend_yield=dividend_yield,
    )

    return {
        "status": verdict,
        "notes": notes,
        "compatibility_score": SUITABILITY_SCORES[verdict],
    }


def batch_assess_suitability(
    risk_category: str,
    candidates: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Assess suitability for a list of candidate dicts.

    Each candidate dict is expected to have at least:
      - ``risk_level`` (str)
      - ``opportunity_score`` (float | None) — in the ``score.total_score`` path
      - ``fundamentals.pe_ratio`` (float | None)
      - ``fundamentals.dividend_yield`` (float | None)

    Returns the same candidate dicts, each augmented with:
      - ``suitability_status`` (str)
      - ``suitability_notes`` (list[str])
      - ``compatibility_score`` (float)
    """
    results: List[Dict[str, Any]] = []

    for candidate in candidates:
        risk_level = candidate.get("risk_level", "unavailable")
        opportunity_score = candidate.get("opportunity_score")

        # Navigate nested structures safely
        fundamentals = candidate.get("fundamentals") or {}
        pe_ratio = fundamentals.get("pe_ratio") if isinstance(fundamentals, dict) else None
        dividend_yield = fundamentals.get("dividend_yield") if isinstance(fundamentals, dict) else None

        assessment = assess_suitability(
            risk_category=risk_category,
            risk_level=risk_level,
            opportunity_score=opportunity_score,
            pe_ratio=pe_ratio,
            dividend_yield=dividend_yield,
        )

        augmented = dict(candidate)
        augmented["suitability_status"] = assessment["status"]
        augmented["suitability_notes"] = assessment["notes"]
        augmented["compatibility_score"] = assessment["compatibility_score"]
        results.append(augmented)

    return results

"""
Hybrid Deterministic Risk Profiler Module.

Computes two independently-derived NUMERIC scores (0–100 each):

  1. Risk TOLERANCE  — Subjective questionnaire based on the validated
     Grable & Lytton (1999) 13-item Financial Risk Tolerance Scale.
     Raw score (13–47) is linearly normalized to 0–100.

  2. Risk CAPACITY   — Objective function of the user's actual financial
     data (income stability, expense-to-income ratio, savings buffer,
     debt-to-income ratio).  Each factor is normalized to 0–100 then
     combined via fixed weights.

Blends them into a single Final Risk Score (0–100) using configurable
weights (default 50/50), then maps to a categorical label:
  0–33 = Conservative, 34–66 = Moderate, 67–100 = Aggressive.

The LLM may only narrate an already-computed risk profile (see
``generate_risk_explanation``); it never computes or overrides one.

References:
  Grable, J. E., & Lytton, R. H. (1999). Financial risk tolerance
  revisited: The development of a risk assessment instrument.
  Financial Services Review, 8(3), 163–181.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from .risk_tolerance_config import (
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    TOLERANCE_QUESTIONS,
    QUESTION_DISPLAY_TEXT,
    RAW_SCORE_MIN,
    RAW_SCORE_MAX,
)


logger = logging.getLogger(__name__)

# Re-export config symbols so existing imports from this module keep working.
__all__ = [
    "RISK_TOLERANCE_QUESTIONNAIRE_VERSION",
    "TOLERANCE_QUESTIONS",
    "QUESTION_DISPLAY_TEXT",
    "RiskToleranceValidationError",
    "score_risk_tolerance",
    "compute_risk_capacity",
    "blend_risk_scores",
    "build_risk_profile",
    "generate_risk_explanation",
    # Capacity config constants (exported for tests)
    "CAPACITY_WEIGHT_INCOME_STABILITY",
    "CAPACITY_WEIGHT_EXPENSE_RATIO",
    "CAPACITY_WEIGHT_SAVINGS_BUFFER",
    "CAPACITY_WEIGHT_DEBT_RATIO",
    "BLEND_WEIGHT_TOLERANCE",
    "BLEND_WEIGHT_CAPACITY",
]


# ═══════════════════════════════════════════════════════════════════════════════
# Part 1: Risk Tolerance Questionnaire & Scoring
# ═══════════════════════════════════════════════════════════════════════════════

class RiskToleranceValidationError(ValueError):
    """Raised when questionnaire responses are missing or invalid."""
    pass


def _normalize_tolerance_score(raw_score: int) -> float:
    """Linearly normalize raw Grable-Lytton score to 0–100.

    Formula: normalized = (raw - min) / (max - min) × 100

    With 13 questions scoring 1–4 (some 1–3), the theoretical range is
    13–47.  A raw score of 13 maps to 0.0; 47 maps to 100.0.
    """
    if RAW_SCORE_MAX == RAW_SCORE_MIN:
        return 50.0  # degenerate case — should never happen
    normalized = (raw_score - RAW_SCORE_MIN) / (RAW_SCORE_MAX - RAW_SCORE_MIN) * 100.0
    return round(max(0.0, min(100.0, normalized)), 2)


def score_risk_tolerance(responses: Dict[str, str]) -> Dict[str, Any]:
    """Score questionnaire responses deterministically.

    Parameters
    ----------
    responses : dict
        Map of question_id → selected option_id.

    Returns
    -------
    dict
        {
            "raw_score": int,
            "tolerance_score": float (0–100),
            "tolerance_category": str,
            "questionnaire_version": str,
        }

    Raises
    ------
    RiskToleranceValidationError
        If any question is unanswered or has an invalid option.
    """
    if not isinstance(responses, dict):
        raise RiskToleranceValidationError(
            "Responses must be provided as a key-value mapping."
        )

    total_score = 0

    for q in TOLERANCE_QUESTIONS:
        qid = q["id"]
        options_dict = dict(q["options"])

        if qid not in responses:
            raise RiskToleranceValidationError(
                f"Missing response for question '{qid}'."
            )

        selected_option = responses[qid]
        if selected_option not in options_dict:
            raise RiskToleranceValidationError(
                f"Invalid option '{selected_option}' for question '{qid}'. "
                f"Valid options: {list(options_dict.keys())}."
            )

        total_score += options_dict[selected_option]

    normalized = _normalize_tolerance_score(total_score)
    category = score_to_category(normalized)

    return {
        "raw_score": total_score,
        "tolerance_score": normalized,
        "tolerance_category": category,
        "questionnaire_version": RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 2: Risk Capacity — Weighted Numeric Scoring
# ═══════════════════════════════════════════════════════════════════════════════
#
# Each factor is individually normalized to 0–100, then combined via
# fixed weights.  Weights are documented with rationale and sum to 1.0.
#
# Factor weights rationale:
#   - Savings buffer (30%): The single strongest objective indicator of
#     risk-bearing ability.  A healthy emergency fund means the user can
#     absorb short-term losses without forced liquidation.
#   - Income stability (25%): Stable income provides confidence that
#     future contributions and obligations can be met, supporting
#     longer-horizon risk exposure.
#   - Expense-to-income ratio (25%): Core measure of financial health —
#     lower ratio means more headroom for discretionary risk-taking.
#   - Debt-to-income ratio (20%): Existing debt obligations constrain
#     how much additional risk a user can safely take on, but weighted
#     slightly lower since debt type matters (mortgage vs. credit card)
#     and we don't currently distinguish.
#
# These weights are based on standard financial planning heuristics and
# should be calibrated empirically as user data accumulates.

CAPACITY_WEIGHT_INCOME_STABILITY = 0.25
CAPACITY_WEIGHT_EXPENSE_RATIO = 0.25
CAPACITY_WEIGHT_SAVINGS_BUFFER = 0.30
CAPACITY_WEIGHT_DEBT_RATIO = 0.20

# Thresholds for individual factor normalization.
# Each factor is mapped to 0–100 using a piecewise-linear function:
#   value <= LOW  → 100 (or 0, depending on direction)
#   value >= HIGH → 0 (or 100)
#   between      → linear interpolation

# Income stability: coefficient of variation (lower = better)
_INCOME_CV_LOW = 0.05    # CV ≤ 5%  → score 100 (very stable)
_INCOME_CV_HIGH = 0.50   # CV ≥ 50% → score 0 (very unstable)

# Expense-to-income ratio (lower = better)
_EXPENSE_RATIO_LOW = 0.30   # ratio ≤ 30% → score 100 (very frugal)
_EXPENSE_RATIO_HIGH = 0.90  # ratio ≥ 90% → score 0 (spending nearly all income)

# Savings buffer in months of expenses (higher = better)
_SAVINGS_BUFFER_LOW = 0.0    # 0 months → score 0
_SAVINGS_BUFFER_HIGH = 12.0  # ≥ 12 months → score 100

# Debt-to-income ratio (lower = better)
_DEBT_RATIO_LOW = 0.0    # no debt → score 100
_DEBT_RATIO_HIGH = 0.60  # debt ≥ 60% of income → score 0


def _normalize_factor_inverse(value: float, low: float, high: float) -> float:
    """Normalize a factor where LOWER values are BETTER (e.g. CV, ratios).

    Returns 100 when value <= low, 0 when value >= high, linear between.
    """
    if high <= low:
        return 50.0
    if value <= low:
        return 100.0
    if value >= high:
        return 0.0
    return round((1.0 - (value - low) / (high - low)) * 100.0, 2)


def _normalize_factor_direct(value: float, low: float, high: float) -> float:
    """Normalize a factor where HIGHER values are BETTER (e.g. savings months).

    Returns 0 when value <= low, 100 when value >= high, linear between.
    """
    if high <= low:
        return 50.0
    if value <= low:
        return 0.0
    if value >= high:
        return 100.0
    return round((value - low) / (high - low) * 100.0, 2)


def compute_risk_capacity(
    monthly_reliable_income: float,
    income_stability_cv: float,
    recurring_obligation: float,
    essential_expense: float,
    disposable_income: float,
    emergency_fund_months: Optional[float],
) -> Dict[str, Any]:
    """Compute objective financial risk capacity as a numeric score (0–100).

    Parameters match the output of ``_extract_financial_inputs`` in the
    API route layer — they are pre-computed averages from the user's
    monthly summary data in MongoDB.

    Returns
    -------
    dict
        {
            "capacity_score": float (0–100),
            "capacity_category": str,
            "factor_scores": {factor_name: float, ...},
            "factor_breakdown": {factor_name: str_category, ...},
            "evidence": {raw financial values},
        }
    """
    evidence: Dict[str, Any] = {
        "monthly_reliable_income": round(float(monthly_reliable_income), 2),
        "income_stability_cv": round(float(income_stability_cv), 4),
        "recurring_obligation": round(float(recurring_obligation), 2),
        "essential_expense": round(float(essential_expense), 2),
        "disposable_income": round(float(disposable_income), 2),
        "emergency_fund_months": (
            round(float(emergency_fund_months), 2)
            if emergency_fund_months is not None
            else None
        ),
    }

    # ── Insufficient data checks ────────────────────────────────────────
    if monthly_reliable_income <= 0:
        evidence["reason"] = "Monthly reliable income is zero or negative."
        return {
            "capacity_score": None,
            "capacity_category": "insufficient_data",
            "factor_scores": {
                "income_stability": None,
                "expense_ratio": None,
                "savings_buffer": None,
                "debt_ratio": None,
            },
            "factor_breakdown": {
                "income_stability": "insufficient_data",
                "debt_burden": "insufficient_data",
                "emergency_fund": "insufficient_data",
                "disposable_income": "insufficient_data",
            },
            "evidence": evidence,
        }

    # ── Individual factor scoring ───────────────────────────────────────

    # 1. Income stability (CV: lower = better)
    income_stability_score = _normalize_factor_inverse(
        income_stability_cv, _INCOME_CV_LOW, _INCOME_CV_HIGH
    )

    # 2. Expense-to-income ratio (lower = better)
    total_expenses = essential_expense + recurring_obligation
    expense_ratio = total_expenses / monthly_reliable_income
    evidence["expense_to_income_ratio"] = round(expense_ratio, 4)
    expense_ratio_score = _normalize_factor_inverse(
        expense_ratio, _EXPENSE_RATIO_LOW, _EXPENSE_RATIO_HIGH
    )

    # 3. Savings buffer (higher = better)
    if emergency_fund_months is not None:
        savings_buffer_score = _normalize_factor_direct(
            emergency_fund_months, _SAVINGS_BUFFER_LOW, _SAVINGS_BUFFER_HIGH
        )
    else:
        # No savings data → assume worst case (0 months), score = 0
        savings_buffer_score = 0.0
        evidence["reason"] = (
            "Emergency fund coverage cannot be estimated "
            "(no balance or savings data available)."
        )

    # 4. Debt-to-income ratio (lower = better)
    debt_ratio = recurring_obligation / monthly_reliable_income
    evidence["debt_to_income_ratio"] = round(debt_ratio, 4)
    debt_ratio_score = _normalize_factor_inverse(
        debt_ratio, _DEBT_RATIO_LOW, _DEBT_RATIO_HIGH
    )

    # ── Weighted combination ────────────────────────────────────────────
    capacity_score = round(
        income_stability_score * CAPACITY_WEIGHT_INCOME_STABILITY
        + expense_ratio_score * CAPACITY_WEIGHT_EXPENSE_RATIO
        + savings_buffer_score * CAPACITY_WEIGHT_SAVINGS_BUFFER
        + debt_ratio_score * CAPACITY_WEIGHT_DEBT_RATIO,
        2,
    )

    factor_scores = {
        "income_stability": income_stability_score,
        "expense_ratio": expense_ratio_score,
        "savings_buffer": savings_buffer_score,
        "debt_ratio": debt_ratio_score,
    }

    # Categorical breakdown for each factor (for display compatibility)
    factor_breakdown = {
        "income_stability": score_to_category(income_stability_score),
        "debt_burden": score_to_category(debt_ratio_score),
        "emergency_fund": score_to_category(savings_buffer_score),
        "disposable_income": score_to_category(expense_ratio_score),
    }

    return {
        "capacity_score": capacity_score,
        "capacity_category": score_to_category(capacity_score),
        "factor_scores": factor_scores,
        "factor_breakdown": factor_breakdown,
        "evidence": evidence,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 3: Blending Logic
# ═══════════════════════════════════════════════════════════════════════════════
#
# Default 50/50 blend — configurable via these constants.
# Weights must sum to 1.0.

BLEND_WEIGHT_TOLERANCE = 0.50
"""Weight applied to the tolerance score in the final blend."""

BLEND_WEIGHT_CAPACITY = 0.50
"""Weight applied to the capacity score in the final blend."""

# Mismatch threshold: if tolerance and capacity scores diverge by more
# than this many points, we flag a mismatch for the LLM to explain.
MISMATCH_THRESHOLD = 30


def score_to_category(score: float) -> str:
    """Map a 0–100 score to a categorical label.

    0–33:  Conservative
    34–66: Moderate
    67–100: Aggressive
    """
    if score <= 33:
        return "Conservative"
    elif score < 67:
        return "Moderate"
    else:
        return "Aggressive"


def blend_risk_scores(
    tolerance_score: float,
    capacity_score: Optional[float],
) -> Dict[str, Any]:
    """Blend tolerance and capacity into a final risk score.

    If ``capacity_score`` is None (insufficient data), falls back to
    tolerance_score alone, with ``used_tolerance_only=True``.

    Returns
    -------
    dict
        {
            "final_risk_score": float (0–100),
            "risk_category": str,
            "tolerance_score": float,
            "capacity_score": float | None,
            "mismatch": bool,
            "used_tolerance_only": bool,
        }
    """
    if capacity_score is None:
        return {
            "final_risk_score": round(tolerance_score, 2),
            "risk_category": score_to_category(tolerance_score),
            "tolerance_score": tolerance_score,
            "capacity_score": None,
            "mismatch": False,
            "used_tolerance_only": True,
        }

    final_score = round(
        tolerance_score * BLEND_WEIGHT_TOLERANCE
        + capacity_score * BLEND_WEIGHT_CAPACITY,
        2,
    )
    mismatch = abs(tolerance_score - capacity_score) > MISMATCH_THRESHOLD

    return {
        "final_risk_score": final_score,
        "risk_category": score_to_category(final_score),
        "tolerance_score": tolerance_score,
        "capacity_score": capacity_score,
        "mismatch": mismatch,
        "used_tolerance_only": False,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 4: LLM Synthesis — Natural Language Explanation
# ═══════════════════════════════════════════════════════════════════════════════

_EXPLANATION_SYSTEM_PROMPT = """\
You are a certified financial advisor AI explaining a user's risk profile \
assessment result. Your job is to produce a clear, empathetic, 2–4 sentence \
natural language explanation of their risk profile.

Rules:
- You MUST NOT alter the numeric score or category — only explain it.
- Reference the specific factors that drove the result (e.g. income stability, \
  savings buffer, investment comfort level).
- Use plain language accessible to someone with no financial background.
- If a mismatch between tolerance and capacity is flagged, explicitly explain \
  the divergence and why the final score balances both.
- Keep the explanation concise (max 4 sentences).
- Do NOT give specific investment advice or recommend products.
"""


def generate_risk_explanation(
    tolerance_score: float,
    capacity_score: Optional[float],
    final_risk_score: float,
    risk_category: str,
    mismatch: bool,
    used_tolerance_only: bool,
    factor_scores: Optional[Dict[str, float]] = None,
) -> str:
    """Generate a natural-language explanation of the risk profile using
    the Groq LLM.

    This is the ONLY place where an LLM is involved in risk profiling.
    The LLM explains a pre-computed result — it never computes or
    overrides the numeric score or category.

    Falls back to a deterministic template if the LLM call fails.

    Parameters
    ----------
    tolerance_score : float
        Normalized risk tolerance score (0–100).
    capacity_score : float | None
        Risk capacity score (0–100), or None if insufficient data.
    final_risk_score : float
        Blended final score (0–100).
    risk_category : str
        Final categorical label (Conservative/Moderate/Aggressive).
    mismatch : bool
        Whether tolerance and capacity diverge by > 30 points.
    used_tolerance_only : bool
        Whether capacity data was unavailable.
    factor_scores : dict | None
        Individual capacity factor scores for richer explanation.

    Returns
    -------
    str
        Natural-language explanation (2–4 sentences).
    """
    # Build a structured context for the LLM
    context_parts = [
        f"Risk Category: {risk_category}",
        f"Final Risk Score: {final_risk_score}/100",
        f"Risk Tolerance Score (questionnaire): {tolerance_score}/100",
    ]

    if capacity_score is not None:
        context_parts.append(f"Risk Capacity Score (financial data): {capacity_score}/100")
    else:
        context_parts.append("Risk Capacity: Not available (insufficient financial data)")

    if factor_scores:
        context_parts.append("Capacity Factor Scores:")
        factor_labels = {
            "income_stability": "Income Stability",
            "expense_ratio": "Expense-to-Income Ratio",
            "savings_buffer": "Savings Buffer",
            "debt_ratio": "Debt-to-Income Ratio",
        }
        for key, label in factor_labels.items():
            val = factor_scores.get(key)
            if val is not None:
                context_parts.append(f"  - {label}: {val}/100")

    if mismatch:
        context_parts.append(
            "IMPORTANT: There is a significant mismatch (>30 points) between "
            "the user's stated risk tolerance and their objective financial "
            "capacity. Please explain this divergence clearly."
        )

    if used_tolerance_only:
        context_parts.append(
            "Note: The capacity score was not available due to insufficient "
            "financial data. The final score is based solely on the questionnaire."
        )

    user_prompt = "\n".join(context_parts)

    # Try the LLM call
    try:
        import os
        from groq import Groq

        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set")

        client = Groq(api_key=api_key)
        model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _EXPLANATION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=300,
        )

        explanation = response.choices[0].message.content.strip()
        if explanation:
            return explanation

    except Exception as e:
        logger.warning(
            "LLM explanation generation failed, using deterministic fallback: %s", e
        )

    # ── Deterministic fallback ──────────────────────────────────────────
    return _build_fallback_explanation(
        tolerance_score=tolerance_score,
        capacity_score=capacity_score,
        final_risk_score=final_risk_score,
        risk_category=risk_category,
        mismatch=mismatch,
        used_tolerance_only=used_tolerance_only,
    )


def _build_fallback_explanation(
    tolerance_score: float,
    capacity_score: Optional[float],
    final_risk_score: float,
    risk_category: str,
    mismatch: bool,
    used_tolerance_only: bool,
) -> str:
    """Deterministic fallback explanation when LLM is unavailable."""
    parts = []

    parts.append(
        f"Your overall risk profile is {risk_category} "
        f"(score: {final_risk_score}/100)."
    )

    if used_tolerance_only:
        parts.append(
            "This is based solely on your questionnaire responses, as we "
            "don't yet have enough financial data to assess your objective "
            "risk capacity. Upload more bank statements for a complete assessment."
        )
    elif mismatch and capacity_score is not None:
        if tolerance_score > capacity_score:
            parts.append(
                f"Your stated comfort with risk ({tolerance_score:.0f}/100) is "
                f"higher than what your current financial position supports "
                f"({capacity_score:.0f}/100). We've balanced both in your "
                f"final score to ensure recommendations stay realistic."
            )
        else:
            parts.append(
                f"Your financial data shows strong capacity for risk "
                f"({capacity_score:.0f}/100), but your stated comfort level "
                f"is more cautious ({tolerance_score:.0f}/100). We respect "
                f"your preference and have weighted the final score accordingly."
            )
    else:
        if capacity_score is not None:
            parts.append(
                f"Your questionnaire score ({tolerance_score:.0f}/100) and "
                f"financial capacity ({capacity_score:.0f}/100) are well "
                f"aligned, giving us high confidence in this assessment."
            )

    return " ".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# Part 5: Orchestration
# ═══════════════════════════════════════════════════════════════════════════════

def build_risk_profile(
    user_id: str,
    tolerance_responses: Dict[str, str],
    financial_inputs: Dict[str, Any],
) -> Dict[str, Any]:
    """Pure orchestrator function.

    Scores tolerance, computes capacity from pre-extracted financial
    inputs, blends the two scores, and generates an explanation.

    This function has NO side effects — it does not call the database
    or any external services.  The API layer is responsible for
    persistence and the LLM call for explanation.

    Returns a dict ready to be persisted by the repository layer.
    """
    tolerance_result = score_risk_tolerance(tolerance_responses)
    capacity_result = compute_risk_capacity(**financial_inputs)

    blend_result = blend_risk_scores(
        tolerance_score=tolerance_result["tolerance_score"],
        capacity_score=capacity_result["capacity_score"],
    )

    # Generate explanation (calls LLM with fallback)
    explanation = generate_risk_explanation(
        tolerance_score=tolerance_result["tolerance_score"],
        capacity_score=capacity_result["capacity_score"],
        final_risk_score=blend_result["final_risk_score"],
        risk_category=blend_result["risk_category"],
        mismatch=blend_result["mismatch"],
        used_tolerance_only=blend_result["used_tolerance_only"],
        factor_scores=capacity_result.get("factor_scores"),
    )

    return {
        "user_id": user_id,
        "tolerance_responses": tolerance_responses,
        "questionnaire_version": tolerance_result["questionnaire_version"],
        # Tolerance scores
        "tolerance_raw_score": tolerance_result["raw_score"],
        "tolerance_score": tolerance_result["tolerance_score"],
        "tolerance_category": tolerance_result["tolerance_category"],
        # Capacity scores
        "capacity_score": capacity_result["capacity_score"],
        "capacity_category": capacity_result["capacity_category"],
        "factor_scores": capacity_result.get("factor_scores", {}),
        "factor_breakdown": capacity_result["factor_breakdown"],
        "evidence": capacity_result["evidence"],
        # Blended result
        "final_risk_score": blend_result["final_risk_score"],
        "final_category": blend_result["risk_category"],
        "mismatch": blend_result["mismatch"],
        "used_tolerance_only": blend_result["used_tolerance_only"],
        # LLM explanation
        "llm_explanation": explanation,
    }

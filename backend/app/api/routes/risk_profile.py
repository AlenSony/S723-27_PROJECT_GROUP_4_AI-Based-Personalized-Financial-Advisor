"""
Risk Profile API Endpoints.

  GET  /risk-profile/questionnaire  — Public questionnaire structure and display copy
  POST /risk-profile/assess         — Assess risk profile (auth required)
  GET  /risk-profile/me             — Current stored profile or unassessed status (auth required)
"""

from datetime import datetime
from statistics import pstdev
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.security import get_current_user
from app.models.user import UserOut, PyObjectId
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import (
    get_current_risk_profile,
    upsert_risk_profile,
)
from app.ml.risk_profiler import (
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    TOLERANCE_QUESTIONS,
    QUESTION_DISPLAY_TEXT,
    RiskToleranceValidationError,
    score_risk_tolerance,
    build_risk_profile,
)
from app.agents.loan_based_recommendation_agent.loan_affordability import MIN_COMPLETE_MONTHS

router = APIRouter(prefix="/risk-profile", tags=["risk-profile"])


# ── Pydantic Models ──────────────────────────────────────────────────────────

class QuestionOptionOut(BaseModel):
    id: str
    text: str


class ToleranceQuestionOut(BaseModel):
    id: str
    text: str
    options: List[QuestionOptionOut]


class QuestionnaireResponse(BaseModel):
    version: str
    questions: List[ToleranceQuestionOut]


class RiskAssessRequest(BaseModel):
    tolerance_responses: Dict[str, str] = Field(
        ...,
        description="Map of question_id -> selected option_id",
    )


class FactorBreakdownOut(BaseModel):
    income_stability: str
    debt_burden: str
    emergency_fund: str
    disposable_income: str


class FactorScoresOut(BaseModel):
    income_stability: Optional[float] = None
    expense_ratio: Optional[float] = None
    savings_buffer: Optional[float] = None
    debt_ratio: Optional[float] = None


class RiskProfileOut(BaseModel):
    user_id: PyObjectId
    tolerance_responses: Dict[str, str]
    questionnaire_version: str
    # Tolerance scores
    tolerance_raw_score: int
    tolerance_score: float
    tolerance_category: str
    # Capacity scores
    capacity_score: Optional[float] = None
    capacity_category: str
    factor_scores: FactorScoresOut
    factor_breakdown: FactorBreakdownOut
    evidence: Dict[str, Any]
    # Blended result
    final_risk_score: float
    final_category: str
    mismatch: bool
    used_tolerance_only: bool
    # LLM explanation
    llm_explanation: str
    # Timestamps
    computed_at: datetime
    next_reassessment_due: datetime


class RiskProfileMeResponse(BaseModel):
    has_profile: bool
    profile: Optional[RiskProfileOut] = None


# ── Helper: Extract financial inputs ─────────────────────────────────────────

def _extract_financial_inputs(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extracts financial parameters needed for risk capacity scoring from monthly summaries.
    Uses only complete (non-partial) months, matching loan affordability convention.
    """
    complete_months = [s for s in summaries if not s.get("is_partial_month", False)]

    if len(complete_months) < MIN_COMPLETE_MONTHS:
        return {
            "monthly_reliable_income": 0.0,
            "income_stability_cv": 0.0,
            "recurring_obligation": 0.0,
            "essential_expense": 0.0,
            "disposable_income": 0.0,
            "emergency_fund_months": None,
        }

    n = len(complete_months)
    monthly_incomes = [float(s.get("total_income", 0.0)) for s in complete_months]
    avg_income = sum(monthly_incomes) / n

    if avg_income > 0:
        cv = pstdev(monthly_incomes) / avg_income
    else:
        cv = 0.0

    avg_fixed = sum(float(s.get("total_recurring_obligation", 0.0)) for s in complete_months) / n
    avg_essential = sum(float(s.get("total_essential", 0.0)) for s in complete_months) / n
    disposable = avg_income - avg_fixed - avg_essential

    total_savings = sum(float(s.get("total_savings", 0.0)) for s in complete_months)
    if avg_essential > 0 and total_savings > 0:
        emergency_fund_months = round(total_savings / avg_essential, 2)
    else:
        emergency_fund_months = None

    return {
        "monthly_reliable_income": round(avg_income, 2),
        "income_stability_cv": round(cv, 4),
        "recurring_obligation": round(avg_fixed, 2),
        "essential_expense": round(avg_essential, 2),
        "disposable_income": round(disposable, 2),
        "emergency_fund_months": emergency_fund_months,
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get(
    "/questionnaire",
    response_model=QuestionnaireResponse,
    summary="Get public risk tolerance questionnaire structure and copy",
)
def get_questionnaire() -> QuestionnaireResponse:
    """
    Returns the versioned risk tolerance questionnaire in a frontend-ready shape,
    combining structured question identifiers with human-readable text.
    Option point values are intentionally omitted.
    """
    questions_out: List[ToleranceQuestionOut] = []

    for q in TOLERANCE_QUESTIONS:
        qid = q["id"]
        q_copy = QUESTION_DISPLAY_TEXT.get(qid, {})
        q_text = q_copy.get("text", qid)
        options_copy = q_copy.get("options", {})

        options_out = [
            QuestionOptionOut(
                id=opt_id,
                text=options_copy.get(opt_id, opt_id),
            )
            for opt_id, _ in q["options"]
        ]

        questions_out.append(
            ToleranceQuestionOut(
                id=qid,
                text=q_text,
                options=options_out,
            )
        )

    return QuestionnaireResponse(
        version=RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
        questions=questions_out,
    )


@router.post(
    "/assess",
    response_model=RiskProfileOut,
    summary="Submit tolerance questionnaire and compute reconciled risk profile",
)
async def assess_risk_profile(
    body: RiskAssessRequest,
    current_user: UserOut = Depends(get_current_user),
) -> RiskProfileOut:
    """
    Validates tolerance responses, gathers user financials, computes capacity
    and tolerance, blends them, generates an LLM explanation, and persists.
    """
    # 1. Validate questionnaire input
    try:
        score_risk_tolerance(body.tolerance_responses)
    except RiskToleranceValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    # 2. Extract financials from existing monthly summaries
    summaries = await get_monthly_summaries(current_user.id)
    financial_inputs = _extract_financial_inputs(summaries)

    # 3. Pure orchestration (includes LLM explanation generation)
    profile_dict = build_risk_profile(
        user_id=str(current_user.id),
        tolerance_responses=body.tolerance_responses,
        financial_inputs=financial_inputs,
    )

    # 4. Save to MongoDB
    saved_doc = await upsert_risk_profile(current_user.id, profile_dict)
    return RiskProfileOut(**saved_doc)


@router.get(
    "/me",
    response_model=RiskProfileMeResponse,
    summary="Get current user's stored risk profile",
)
async def get_my_risk_profile(
    current_user: UserOut = Depends(get_current_user),
) -> RiskProfileMeResponse:
    """
    Returns the stored risk profile for the current user.
    If the user has not taken the questionnaire yet, returns has_profile=False
    with HTTP 200 (not 404), allowing the UI to show the questionnaire prompt.
    """
    doc = await get_current_risk_profile(current_user.id)
    if not doc:
        return RiskProfileMeResponse(has_profile=False, profile=None)

    return RiskProfileMeResponse(
        has_profile=True,
        profile=RiskProfileOut(**doc),
    )

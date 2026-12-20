"""
Risk Profile API Endpoints.

  GET  /risk-profile/questionnaire  — 3-Part questionnaire schema and display copy
  POST /risk-profile/assess         — Assess risk profile (auth required)
  GET  /risk-profile/me             — Current stored profile or unassessed status (auth required)
"""

from datetime import datetime
from starlette.concurrency import run_in_threadpool
import logging
from statistics import pstdev
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator

from app.core.security import get_current_user
from app.models.user import UserOut, PyObjectId
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import (
    get_current_risk_profile,
    upsert_risk_profile,
)
from app.ml.risk_tolerance_config import (
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    TOLERANCE_QUESTIONS,
    QUESTION_DISPLAY_TEXT,
    VALID_EMPLOYMENT_TYPES,
    VALID_GOAL_TYPES,
)
from app.ml.risk_profiler import (
    RiskToleranceValidationError,
    score_risk_tolerance,
    build_risk_profile,
    generate_risk_explanation,
)
from app.agents.loan_based_recommendation_agent.loan_affordability import MIN_COMPLETE_MONTHS
from app.ml.financial_evidence import recent_statement_months
from math import isfinite

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/risk-profile", tags=["risk-profile"])


# ── Pydantic Models ──────────────────────────────────────────────────────────

class QuestionOptionOut(BaseModel):
    id: str
    text: str


class ToleranceQuestionOut(BaseModel):
    id: str
    text: str
    options: List[QuestionOptionOut]


class SectionASchemaOut(BaseModel):
    employment_types: List[str]
    fields: List[Dict[str, Any]]


class SectionBSchemaOut(BaseModel):
    goal_types: List[str]


class QuestionnaireResponse(BaseModel):
    version: str
    section_a: SectionASchemaOut
    section_b: SectionBSchemaOut
    questions: List[ToleranceQuestionOut]  # Section C


class FinancialDeclarationIn(BaseModel):
    model_config = {"allow_inf_nan": False}
    monthly_income: float = Field(..., gt=0, description="Monthly take-home income in INR")
    employment_type: str = Field(..., description="Employment type (govt, private, business, freelance, student, other)")
    essential_expenses: float = Field(..., ge=0, description="Monthly essential living expenses")
    monthly_emi: float = Field(..., ge=0, description="Current monthly loan/EMI obligations")
    liquid_savings: float = Field(..., ge=0, description="Liquid savings (cash, savings account, FD)")
    existing_investments: Optional[float] = Field(0.0, ge=0, description="Existing investments")
    dependents: int = Field(0, ge=0, le=10, description="Number of financial dependents")
    has_health_insurance: bool = Field(True, description="Whether user has health insurance")
    has_life_insurance: bool = Field(True, description="Whether user has life insurance")
    age: int = Field(25, ge=18, le=100, description="Age in years")

    @model_validator(mode="after")
    def validate_expenses_vs_income(self):
        emp = self.employment_type.lower()
        if emp not in VALID_EMPLOYMENT_TYPES:
            raise ValueError(f"Invalid employment_type '{self.employment_type}'. Must be one of {VALID_EMPLOYMENT_TYPES}.")
        if (self.essential_expenses + self.monthly_emi) > self.monthly_income:
            logger.warning(
                "Declared expenses + EMI (%.2f) exceed income (%.2f)",
                self.essential_expenses + self.monthly_emi,
                self.monthly_income,
            )
        return self


class GoalIn(BaseModel):
    model_config = {"allow_inf_nan": False}
    goal_type: str = Field(..., description="Goal category")
    target_amount: Optional[float] = Field(None, ge=0, description="Target amount in INR")
    horizon_years: float = Field(..., gt=0, description="Time horizon in years")
    may_need_early_withdrawal: bool = Field(False, description="Liquidity need flag")

    @model_validator(mode="after")
    def validate_goal_type(self):
        gt = self.goal_type.lower()
        if gt not in VALID_GOAL_TYPES:
            raise ValueError(f"Invalid goal_type '{self.goal_type}'. Must be one of {VALID_GOAL_TYPES}.")
        return self


class RiskAssessRequest(BaseModel):
    financial_declaration: Optional[FinancialDeclarationIn] = None
    goals: Optional[List[GoalIn]] = Field(default_factory=list)
    tolerance_responses: Optional[Dict[str, str]] = Field(
        default_factory=dict,
        description="Optional map of question_id -> selected option_id",
    )


class FactorBreakdownOut(BaseModel):
    income_stability: str = "insufficient_data"
    expense_ratio: str = "insufficient_data"
    savings_buffer: str = "insufficient_data"
    debt_ratio: str = "insufficient_data"
    # Backward compatibility aliases for legacy clients
    debt_burden: Optional[str] = None
    emergency_fund: Optional[str] = None
    disposable_income: Optional[str] = None


class FactorScoresOut(BaseModel):
    income_stability: Optional[float] = None
    expense_ratio: Optional[float] = None
    savings_buffer: Optional[float] = None
    debt_ratio: Optional[float] = None


class GoalOut(BaseModel):
    goal_type: str
    target_amount: Optional[float] = None
    horizon_years: float
    may_need_early_withdrawal: bool = False
    effective_category: Optional[str] = None


class RiskProfileOut(BaseModel):
    user_id: PyObjectId
    tolerance_responses: Dict[str, str] = Field(default_factory=dict)
    financial_declaration: Optional[Dict[str, Any]] = None
    goals: List[GoalOut] = Field(default_factory=list)
    questionnaire_version: str = RISK_TOLERANCE_QUESTIONNAIRE_VERSION
    # Tolerance scores
    tolerance_raw_score: Optional[int] = None
    tolerance_score: Optional[float] = None
    tolerance_category: Optional[str] = None
    # Capacity scores
    capacity_score: Optional[float] = None
    capacity_category: str = "insufficient_data"
    factor_scores: FactorScoresOut = Field(default_factory=FactorScoresOut)
    factor_breakdown: FactorBreakdownOut = Field(default_factory=FactorBreakdownOut)
    confidence: str = "medium"
    data_source: Dict[str, str] = Field(default_factory=dict)
    declaration_discrepancy: Optional[Dict[str, Any]] = None
    binding_constraint: str = "none"
    evidence: Dict[str, Any] = Field(default_factory=dict)
    guidance: Dict[str, Any] = Field(default_factory=dict)
    # Blended result
    final_risk_score: Optional[float] = None
    final_category: str = "Moderate"
    mismatch: bool = False
    used_tolerance_only: bool = False
    used_capacity_only: bool = False
    # LLM explanation
    llm_explanation: Optional[str] = ""
    # Timestamps
    computed_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    next_reassessment_due: Optional[datetime] = None
    needs_reassessment: bool = False


class RiskProfileMeResponse(BaseModel):
    has_profile: bool
    profile: Optional[RiskProfileOut] = None


# ── Helper: Extract financial inputs from bank statements ────────────────────

def _extract_financial_inputs(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extracts financial parameters needed for risk capacity scoring from monthly summaries.
    Uses only complete (non-partial) months, matching loan affordability convention.
    """
    complete_months, coverage = recent_statement_months(summaries)

    if len(complete_months) < MIN_COMPLETE_MONTHS:
        return {
            "statement_coverage": coverage,
            "monthly_reliable_income": 0.0,
            "income_stability_cv": 0.0,
            "recurring_obligation": 0.0,
            "essential_expense": 0.0,
            "disposable_income": 0.0,
            "emergency_fund_months": None,
        }

    n = len(complete_months)
    # Variable business receipts are visible in reports but cannot establish stable income.
    monthly_incomes = [float(s.get("total_income", 0.0)) - float(s.get("variable_income") or 0)
                       for s in complete_months]
    avg_income = sum(monthly_incomes) / n

    if avg_income > 0:
        cv = pstdev(monthly_incomes) / avg_income
    else:
        cv = 0.0

    avg_fixed = sum(float(s.get("total_recurring_obligation", 0.0)) for s in complete_months) / n
    avg_essential = sum(float(s.get("total_essential", 0.0)) for s in complete_months) / n
    disposable = avg_income - avg_fixed - avg_essential
    expenses = []
    unclassified = []
    for summary in complete_months:
        try:
            net = float(summary["net"])
            savings = float(summary["total_savings"])
            unknown = float(summary["total_unclassified"]) + float(summary["total_unclassified_cash"])
        except (KeyError, TypeError, ValueError, OverflowError):
            break
        if not all(isfinite(value) and value >= 0 for value in (net, savings, unknown)):
            break
        expenses.append(net + savings)
        unclassified.append(unknown)

    return {
        "statement_coverage": coverage,
        "monthly_cash_surplus": round(avg_income - sum(expenses) / n, 2) if len(expenses) == n else None,
        "unclassified_expense_ratio": sum(unclassified) / sum(expenses) if len(expenses) == n and sum(expenses) else None,
        "monthly_reliable_income": round(avg_income, 2),
        "income_stability_cv": round(cv, 4),
        "recurring_obligation": round(avg_fixed, 2),
        "essential_expense": round(avg_essential, 2),
        "disposable_income": round(disposable, 2),
        # Investment contributions in total_savings do not prove liquid reserves.
        # Capacity scoring uses explicitly declared liquid_savings instead.
        "emergency_fund_months": None,
    }


async def recompute_profile_from_statements(user_id: Any) -> Optional[Dict[str, Any]]:
    """Recomputes Capacity after bank statement ingestion.

    Invoked by statements pipeline when new statements/monthly summaries are processed.
    Preserves original tolerance responses and computed_at timestamp, setting updated_at.
    """
    profile = await get_current_risk_profile(user_id)
    if not profile:
        return None

    summaries = await get_monthly_summaries(user_id)
    financial_inputs = _extract_financial_inputs(summaries)

    decl = profile.get("financial_declaration")
    goals = profile.get("goals")
    responses = profile.get("tolerance_responses") or {}
    if responses:
        try:
            score_risk_tolerance(responses)
        except RiskToleranceValidationError:
            # Legacy answers cannot be guessed. Recompute capacity and prompt
            # reassessment while retaining the original document in history.
            responses = {}

    try:
        new_profile_dict = build_risk_profile(
            user_id=str(user_id),
            tolerance_responses=responses,
            financial_inputs=financial_inputs,
            financial_declaration=decl,
            goals=goals,
        )

        explanation = await run_in_threadpool(generate_risk_explanation,
            tolerance_score=new_profile_dict["tolerance_score"],
            capacity_score=new_profile_dict["capacity_score"],
            final_risk_score=new_profile_dict["final_risk_score"],
            risk_category=new_profile_dict["final_category"],
            mismatch=new_profile_dict["mismatch"],
            used_tolerance_only=new_profile_dict["used_tolerance_only"],
            confidence=new_profile_dict.get("confidence", "medium"),
            binding_constraint=new_profile_dict.get("binding_constraint", "none"),
            factor_scores=new_profile_dict.get("factor_scores"),
        )
        new_profile_dict["llm_explanation"] = explanation

        saved = await upsert_risk_profile(user_id, new_profile_dict, is_recomputation=True)
        logger.info("Successfully recomputed risk profile for user %s following statement update", user_id)
        return saved
    except Exception as e:
        logger.warning("Could not recompute risk profile for user %s: %s", user_id, e)
        return None


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get(
    "/questionnaire",
    response_model=QuestionnaireResponse,
    summary="Get the three-part risk questionnaire and display copy",
)
def get_questionnaire() -> QuestionnaireResponse:
    """
    Returns the questionnaire schemas:
      Section A: Financial situation schema & options
      Section B: Financial goals schema & options
      Section C: Seven risk tolerance attitude questions
    """
    section_a = SectionASchemaOut(
        employment_types=VALID_EMPLOYMENT_TYPES,
        fields=[
            {"name": "monthly_income", "type": "currency", "label": "Monthly Take-Home Income (₹)", "required": True},
            {"name": "employment_type", "type": "select", "label": "Employment Type", "options": VALID_EMPLOYMENT_TYPES, "required": True},
            {"name": "essential_expenses", "type": "currency", "label": "Essential Living Expenses (Rent, Food, Utilities) (₹)", "required": True},
            {"name": "monthly_emi", "type": "currency", "label": "Existing Monthly Loan / EMI Payments (₹)", "required": True},
            {"name": "liquid_savings", "type": "currency", "label": "Total Liquid Savings (Bank, FD) (₹)", "required": True},
            {"name": "existing_investments", "type": "currency", "label": "Existing Investments (MFs, Stocks, PPF) (₹)", "required": False},
            {"name": "dependents", "type": "integer", "label": "Financial Dependents", "min": 0, "max": 10, "required": True},
            {"name": "has_health_insurance", "type": "boolean", "label": "Do you have active health insurance?", "required": True},
            {"name": "has_life_insurance", "type": "boolean", "label": "Do you have active term/life insurance?", "required": True},
            {"name": "age", "type": "integer", "label": "Age", "min": 18, "max": 100, "required": True},
        ],
    )

    section_b = SectionBSchemaOut(
        goal_types=VALID_GOAL_TYPES,
    )

    return QuestionnaireResponse(
        version=RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
        section_a=section_a,
        section_b=section_b,
        questions=[ToleranceQuestionOut(
            id=q["id"], text=QUESTION_DISPLAY_TEXT[q["id"]]["text"],
            options=[QuestionOptionOut(id=option_id, text=QUESTION_DISPLAY_TEXT[q["id"]]["options"][option_id])
                     for option_id, _ in q["options"]],
        ) for q in TOLERANCE_QUESTIONS],
    )


@router.post(
    "/assess",
    response_model=RiskProfileOut,
    summary="Compute risk tolerance, financial capacity, and a blended risk profile",
)
async def assess_risk_profile(
    body: RiskAssessRequest,
    current_user: UserOut = Depends(get_current_user),
) -> RiskProfileOut:
    """
    Evaluates financial situation and goals, extracts verified statement data,
    computes capacity, generates explanation, and persists the risk profile.
    """
    # 1. Optional questionnaire validation if responses provided
    if body.tolerance_responses:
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

    decl_dict = body.financial_declaration.model_dump() if body.financial_declaration else None
    goals_list = [g.model_dump() for g in body.goals] if body.goals else []

    # 3. Pure orchestration
    profile_dict = build_risk_profile(
        user_id=str(current_user.id),
        tolerance_responses=body.tolerance_responses,
        financial_inputs=financial_inputs,
        financial_declaration=decl_dict,
        goals=goals_list,
    )

    # 4. Generate LLM explanation
    explanation = await run_in_threadpool(generate_risk_explanation,
        tolerance_score=profile_dict["tolerance_score"],
        capacity_score=profile_dict["capacity_score"],
        final_risk_score=profile_dict["final_risk_score"],
        risk_category=profile_dict["final_category"],
        mismatch=profile_dict["mismatch"],
        used_tolerance_only=profile_dict["used_tolerance_only"],
        confidence=profile_dict.get("confidence", "medium"),
        binding_constraint=profile_dict.get("binding_constraint", "none"),
        factor_scores=profile_dict.get("factor_scores"),
    )
    profile_dict["llm_explanation"] = explanation

    # 5. Save to MongoDB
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
    If the user has not completed assessment, returns has_profile=False with HTTP 200.
    """
    try:
        doc = await get_current_risk_profile(current_user.id)
        if not doc:
            return RiskProfileMeResponse(has_profile=False, profile=None)

        return RiskProfileMeResponse(
            has_profile=True,
            profile=RiskProfileOut(**doc),
        )
    except Exception as exc:
        logger.exception("Error serializing risk profile for user %s: %s", current_user.id, exc)
        return RiskProfileMeResponse(has_profile=False, profile=None)

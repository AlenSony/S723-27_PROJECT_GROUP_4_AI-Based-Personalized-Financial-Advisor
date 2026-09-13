"""
Loan Recommendation API Endpoints.

  POST /loan-recommendation/assess    — Assess affordability of a specific loan
  GET  /loan-recommendation/capacity  — Show general borrowing capacity

Both endpoints are protected by ``get_current_user`` and return
``insufficient_data`` gracefully (HTTP 200, not 500) when the user has
fewer than MIN_COMPLETE_MONTHS complete months of financial data.

This system assesses AFFORDABILITY and FEASIBILITY against user-supplied
hypotheticals — it never recommends specific lenders, products, or rates.
"""

from typing import Optional, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.security import get_current_user
from app.models.user import UserOut
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.agents.loan_based_recommendation_agent.loan_affordability import (
    compute_emi,
    assess_loan_affordability,
    max_safe_loan_amount,
    MIN_COMPLETE_MONTHS,
    ILLUSTRATIVE_ANNUAL_RATE,
    ILLUSTRATIVE_TENURES,
)
from app.ml.risk_framing import get_loan_verdict_framing

import logging

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/loan-recommendation", tags=["loan-recommendation"])

DISCLAIMER = (
    "This is an affordability estimate based on your own transaction history, "
    "not a loan offer or approval. Actual eligibility depends on your credit "
    "score and the specific lender's criteria."
)


# ── Pydantic models ──────────────────────────────────────────────────────────

class LoanAssessRequest(BaseModel):
    loan_amount: float = Field(..., gt=0, description="Loan principal amount")
    annual_interest_rate: float = Field(
        ..., ge=0, description="Annual interest rate as percentage (e.g. 10.0)"
    )
    tenure_months: int = Field(
        ..., gt=0, description="Loan tenure in months"
    )


class EvidenceOut(BaseModel):
    monthly_reliable_income: float
    existing_fixed_obligations: float
    hypothetical_emi: float
    essential_expense: float
    foir: Optional[float] = None
    disposable_income_after_loan: float


class FramingOut(BaseModel):
    """Risk-aware tonal framing for a loan verdict.

    This is a narration hint — it controls HOW a verdict is
    communicated, never WHAT the verdict is."""
    framing_hint: str
    risk_category_used: str
    risk_profile_available: bool


class LoanAssessResponse(BaseModel):
    emi: float
    foir: Optional[float] = None
    disposable_income_after_loan: float
    verdict: str
    evidence: EvidenceOut
    disclaimer: str
    framing: Optional[FramingOut] = None


class CapacityScenario(BaseModel):
    tenure_months: int
    annual_interest_rate: float
    max_safe_emi: float
    max_safe_principal: float
    foir_at_this_level: Optional[float] = None
    rate_label: str = "illustrative"


class LoanCapacityResponse(BaseModel):
    scenarios: List[CapacityScenario]
    disclaimer: str
    insufficient_data: bool = False


class InsufficientDataResponse(BaseModel):
    verdict: str = "insufficient_data"
    message: str
    disclaimer: str
    complete_months_found: int
    required_months: int = MIN_COMPLETE_MONTHS


# ── Helper: extract user financial data from monthly summaries ───────────────

def _extract_user_financials(summaries: list[dict]) -> dict:
    """Extract reliable income, fixed obligations, and essential expenses
    from the user's monthly summary documents.

    Uses only complete (non-partial) months for averaging, consistent with
    how partial months are flagged throughout the project.

    Returns
    -------
    dict with keys:
        monthly_reliable_income, existing_fixed_obligations,
        essential_expense, complete_month_count
    """
    complete_months = [
        s for s in summaries
        if not s.get("is_partial_month", False)
    ]

    n = len(complete_months)
    if n == 0:
        return {
            "monthly_reliable_income": 0.0,
            "existing_fixed_obligations": 0.0,
            "essential_expense": 0.0,
            "complete_month_count": 0,
        }

    # Reliable income: total_income from complete months (this includes
    # salary_income + recurring income from transfers, which is the
    # reliable/recurring portion). The monthly_summaries store total_income
    # computed by financial_planning.py which counts only credit-side
    # Income + Recurring Income (Transfer) buckets.
    avg_income = sum(
        float(s.get("total_income", 0.0)) for s in complete_months
    ) / n

    # Existing fixed obligations: Loan/EMI + Rent + Insurance are mapped
    # to either Essential or Recurring Obligation buckets. The monthly
    # summary stores total_recurring_obligation (Loan/EMI transfers) and
    # total_essential (includes Rent, Insurance, etc.).
    # For FOIR purposes, we need: existing EMIs + Rent + Insurance
    # total_recurring_obligation captures existing Loan/EMI category spend
    # Rent and Insurance are within total_essential but we don't have them
    # broken out separately in the summary.
    # Best available: use total_recurring_obligation as the fixed obligations
    # since the Essential bucket also includes non-fixed items like groceries.
    avg_fixed = sum(
        float(s.get("total_recurring_obligation", 0.0)) for s in complete_months
    ) / n

    # Essential expenses (separate from fixed obligations for the
    # disposable income calculation)
    avg_essential = sum(
        float(s.get("total_essential", 0.0)) for s in complete_months
    ) / n

    return {
        "monthly_reliable_income": round(avg_income, 2),
        "existing_fixed_obligations": round(avg_fixed, 2),
        "essential_expense": round(avg_essential, 2),
        "complete_month_count": n,
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post(
    "/assess",
    response_model=LoanAssessResponse | InsufficientDataResponse,
    summary="Assess affordability of a specific loan"
)
async def assess_loan(
    body: LoanAssessRequest,
    current_user: UserOut = Depends(get_current_user),
):
    """Compute the EMI for the given loan parameters and assess
    affordability against the user's financial data.

    Returns the full evidence dict so nothing in the verdict is a black
    box, plus a plain-language disclaimer that is ALWAYS included.
    """
    summaries = await get_monthly_summaries(current_user.id)
    financials = _extract_user_financials(summaries)

    if financials["complete_month_count"] < MIN_COMPLETE_MONTHS:
        return InsufficientDataResponse(
            message=(
                f"You need at least {MIN_COMPLETE_MONTHS} complete months of "
                f"financial data for a reliable affordability assessment. "
                f"You currently have {financials['complete_month_count']}."
            ),
            disclaimer=DISCLAIMER,
            complete_months_found=financials["complete_month_count"],
        )

    emi = compute_emi(body.loan_amount, body.annual_interest_rate, body.tenure_months)
    result = assess_loan_affordability(
        monthly_reliable_income=financials["monthly_reliable_income"],
        existing_fixed_obligations=financials["existing_fixed_obligations"],
        hypothetical_emi=emi,
        essential_expense=financials["essential_expense"],
    )

    # ── Risk-aware framing (narration layer only) ────────────────────────
    # Fetch the user's risk profile to determine framing tone.
    # If no profile exists, get_loan_verdict_framing handles the fallback.
    risk_category = None
    try:
        from app.db.risk_profile_repository import get_current_risk_profile
        profile = await get_current_risk_profile(current_user.id)
        if profile:
            risk_category = profile.get("final_category")
    except Exception:
        logger.debug("Could not fetch risk profile for framing; using default")

    framing_result = get_loan_verdict_framing(result["verdict"], risk_category)
    framing = FramingOut(**framing_result)

    return LoanAssessResponse(
        emi=emi,
        foir=result["foir"],
        disposable_income_after_loan=result["disposable_income_after_loan"],
        verdict=result["verdict"],
        evidence=EvidenceOut(**result["evidence"]),
        disclaimer=DISCLAIMER,
        framing=framing,
    )


@router.get(
    "/capacity",
    response_model=LoanCapacityResponse | InsufficientDataResponse,
    summary="Show general borrowing capacity"
)
async def get_loan_capacity(
    current_user: UserOut = Depends(get_current_user),
):
    """Show the user's general borrowing capacity across a small set of
    illustrative tenure/rate scenarios.

    The rates used are clearly labeled as illustrative, not an offer.
    """
    summaries = await get_monthly_summaries(current_user.id)
    financials = _extract_user_financials(summaries)

    if financials["complete_month_count"] < MIN_COMPLETE_MONTHS:
        return InsufficientDataResponse(
            message=(
                f"You need at least {MIN_COMPLETE_MONTHS} complete months of "
                f"financial data to see borrowing capacity estimates. "
                f"You currently have {financials['complete_month_count']}."
            ),
            disclaimer=DISCLAIMER,
            complete_months_found=financials["complete_month_count"],
        )

    scenarios: list[CapacityScenario] = []
    for tenure in ILLUSTRATIVE_TENURES:
        result = max_safe_loan_amount(
            monthly_reliable_income=financials["monthly_reliable_income"],
            existing_fixed_obligations=financials["existing_fixed_obligations"],
            essential_expense=financials["essential_expense"],
            annual_interest_rate=ILLUSTRATIVE_ANNUAL_RATE,
            tenure_months=tenure,
        )
        scenarios.append(CapacityScenario(
            tenure_months=tenure,
            annual_interest_rate=ILLUSTRATIVE_ANNUAL_RATE,
            max_safe_emi=result["max_safe_emi"],
            max_safe_principal=result["max_safe_principal"],
            foir_at_this_level=result["foir_at_this_level"],
            rate_label="illustrative",
        ))

    return LoanCapacityResponse(
        scenarios=scenarios,
        disclaimer=DISCLAIMER,
    )

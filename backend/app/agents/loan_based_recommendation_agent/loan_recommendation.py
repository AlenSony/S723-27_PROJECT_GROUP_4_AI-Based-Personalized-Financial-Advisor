"""
Loan Recommendation API Endpoints.

  POST /loan-recommendation/assess    — Assess affordability of a specific loan
  GET  /loan-recommendation/capacity  — Show general borrowing capacity

Both endpoints are protected by ``get_current_user`` and return
``insufficient_data`` gracefully (HTTP 200, not 500) when the user has
fewer than MIN_COMPLETE_MONTHS complete months of financial data.

Scheme endpoints share a deterministic affordability gate with the chat tool.
Only recommended verdicts are eligible for ranked indicative comparisons;
missing parameters/history and caution/negative verdicts return empty lists.
"""

from typing import Optional, List
from starlette.concurrency import run_in_threadpool
from math import isfinite

from fastapi import APIRouter, Depends, Query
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
from app.ml.financial_evidence import recent_statement_months
from .scheme_eligibility import affordable_schemes, loan_type_query, scheme_disclaimer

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
    emergency_fund_priority: Optional[bool] = False
    high_debt_warning: Optional[bool] = False
    confidence: Optional[str] = "medium"
    binding_constraint: Optional[str] = "none"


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

class SchemeRecommendationRequest(BaseModel):
    model_config = {"allow_inf_nan": False}
    loan_type: str = Field(..., description="Type of loan, e.g., 'home', 'personal', 'gold'")
    loan_amount: float = Field(..., gt=0)
    tenure_months: int = Field(..., gt=0)

class RecommendedScheme(BaseModel):
    institution: str
    product_name: str
    interest_rate: float
    interest_rate_min: Optional[float] = None
    interest_rate_max: Optional[float] = None
    rate_type: Optional[str] = "floating"
    processing_fee: Optional[str] = None
    min_credit_score: Optional[int] = None
    min_income_monthly: Optional[float] = None
    prepayment_charges: Optional[str] = None
    emi: float
    total_cost: float
    special_features: List[str] = []
    source_url: Optional[str] = None
    last_verified_date: Optional[str] = None
    reason_for_recommendation: Optional[str] = None
    affordability: Optional[dict] = None

class SchemeRecommendationResponse(BaseModel):
    schemes: List[RecommendedScheme]
    synthesis: str
    disclaimer: str
    verdict: str = "recommended"


class CatalogueScheme(BaseModel):
    institution: str
    product_name: str
    loan_type: str
    interest_rate: Optional[float] = None
    special_features: List[str] = Field(default_factory=list)
    source_url: Optional[str] = None
    last_verified_date: Optional[str] = None


class SchemeCatalogueResponse(BaseModel):
    schemes: List[CatalogueScheme]
    synthesis: str
    disclaimer: str
    verdict: str = "catalogue"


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
    complete_months, coverage = recent_statement_months(summaries)

    n = len(complete_months)
    if n == 0:
        return {
            "monthly_reliable_income": 0.0,
            "existing_fixed_obligations": 0.0,
            "essential_expense": 0.0,
            "complete_month_count": 0,
            "statement_coverage": coverage,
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
        "statement_coverage": coverage,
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
                f"financial data within the last six completed calendar months for an affordability assessment. "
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
    risk_ctx = None
    try:
        from app.db.risk_profile_repository import get_current_risk_profile
        from app.ml.risk_framing import RiskContext
        profile = await get_current_risk_profile(current_user.id)
        risk_ctx = RiskContext.from_profile_doc(profile)
    except Exception:
        logger.debug("Could not fetch risk profile for framing; using default")

    framing_result = get_loan_verdict_framing(result["verdict"], risk_ctx)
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
                f"financial data within the last six completed calendar months for borrowing capacity estimates. "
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

async def _get_affordable_scheme_result(user_id: str, loan_type: str, loan_amount: float | None, tenure_months: int | None) -> tuple[dict, dict]:
    from app.db.mongo import get_database
    summaries = await get_monthly_summaries(user_id)
    financials = _extract_user_financials(summaries)
    # Evaluate missing parameters/history before loading the catalogue.
    preliminary = affordable_schemes([], financials, loan_amount, tenure_months)
    if preliminary["verdict"] in {"parameters_required", "invalid_parameters", "insufficient_data"}:
        return preliminary, financials
    schemes = await get_database().loan_schemes.find(loan_type_query(loan_type)).to_list(length=100)
    return affordable_schemes(schemes, financials, loan_amount, tenure_months), financials


@router.post("/schemes", response_model=SchemeRecommendationResponse, summary="Recommend schemes that pass affordability checks")
async def get_loan_schemes(body: SchemeRecommendationRequest, current_user: UserOut = Depends(get_current_user)):
    from app.agents.loan_based_recommendation_agent.scheme_synthesis import synthesize_loan_schemes
    from app.db.risk_profile_repository import get_current_risk_profile

    result, financials = await _get_affordable_scheme_result(current_user.id, body.loan_type, body.loan_amount, body.tenure_months)
    top_schemes = result["schemes"][:5]
    synthesis = result["message"]
    if top_schemes:
        profile = await get_current_risk_profile(current_user.id)
        risk_category = "Unknown"
        if profile and profile.get("guidance", {}).get("status") not in {None, "verify_finances"}:
            risk_category = profile.get("final_category") or "Unknown"
        synthesis, top_schemes = await run_in_threadpool(synthesize_loan_schemes,
            schemes=top_schemes, risk_profile=risk_category,
            monthly_income=financials["monthly_reliable_income"],
            existing_emi=financials["existing_fixed_obligations"], loan_purpose=body.loan_type,
        )
    return SchemeRecommendationResponse(schemes=[RecommendedScheme(**s) for s in top_schemes],
        synthesis=synthesis, disclaimer=scheme_disclaimer(top_schemes), verdict=result["verdict"])


@router.get("/catalogue", response_model=SchemeCatalogueResponse, summary="Browse stored loan products without a personal recommendation")
async def get_scheme_catalogue(
    loan_type: str = Query("all"),
    current_user: UserOut = Depends(get_current_user),
):
    from app.db.mongo import get_database

    records = await get_database().loan_schemes.find(loan_type_query(loan_type)).sort(
        [("institution", 1), ("product_name", 1)]
    ).to_list(length=None)
    schemes = []
    for record in records:
        rates = []
        for key in ("interest_rate_min", "interest_rate_max"):
            try:
                rate = float(record.get(key))
                if isfinite(rate) and rate >= 0:
                    rates.append(rate)
            except (TypeError, ValueError):
                pass
        schemes.append(CatalogueScheme(
            institution=record.get("institution") or "Unknown",
            product_name=record.get("product_name") or "Unknown",
            loan_type=record.get("loan_type") or "Unknown",
            interest_rate=max(rates) if rates else None,
            special_features=record.get("special_features") or [],
            source_url=record.get("source_url"), last_verified_date=record.get("last_verified_date"),
        ))
    return SchemeCatalogueResponse(schemes=schemes,
        synthesis="Published loan products. Affordability has not been assessed. Choose an amount and tenure to check personalized recommendations." if schemes else "No loan products are stored for this loan type.",
        disclaimer=scheme_disclaimer(records))


@router.get("/all-schemes", response_model=SchemeRecommendationResponse, summary="List all schemes that pass affordability checks")
async def get_all_loan_schemes(
    loan_type: str = Query("all"),
    loan_amount: Optional[float] = Query(None, gt=0, allow_inf_nan=False),
    tenure_months: Optional[int] = Query(None, gt=0),
    current_user: UserOut = Depends(get_current_user),
):
    result, _ = await _get_affordable_scheme_result(current_user.id, loan_type, loan_amount, tenure_months)
    return SchemeRecommendationResponse(schemes=[RecommendedScheme(**s) for s in result["schemes"]],
        synthesis=result["message"], disclaimer=scheme_disclaimer(result["schemes"]), verdict=result["verdict"])

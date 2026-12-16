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

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator

from app.core.security import get_current_user
from app.models.user import UserOut
from app.db.monthly_summaries_repository import get_loan_monthly_summaries
from app.agents.loan_based_recommendation_agent.loan_affordability import (
    estimate_emis,
    additional_emi_capacity,
    FOIR_CAUTION_THRESHOLD,
    FOIR_HIGH_RISK_THRESHOLD,
    assess_loan_affordability,
    max_safe_loan_amount,
    MIN_COMPLETE_MONTHS,
    ILLUSTRATIVE_ANNUAL_RATE,
    ILLUSTRATIVE_TENURES,
)
from app.ml.risk_framing import get_loan_verdict_framing
from app.ml.financial_evidence import recent_statement_months
from .scheme_eligibility import affordable_schemes, loan_type_query, matches_loan_terms, published_rates, scheme_disclaimer

import logging

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/loan-recommendation", tags=["loan-recommendation"])

DISCLAIMER = (
    "This is an affordability estimate based on your own transaction history, "
    "not a loan offer or approval. Actual eligibility depends on your credit "
    "score and the specific lender's criteria."
)
NO_RELIABLE_INCOME_MESSAGE = "No confirmed salary or recurring income was found in the recent complete months."


# ── Pydantic models ──────────────────────────────────────────────────────────

class LoanAssessRequest(BaseModel):
    model_config = {"allow_inf_nan": False}
    loan_amount: float = Field(..., gt=0, description="Loan principal amount")
    annual_interest_rate: float = Field(
        ..., ge=0, description="Annual interest rate as percentage (e.g. 10.0)"
    )
    tenure_months: int = Field(
        ..., gt=0, description="Loan tenure in months"
    )
    annual_interest_rate_min: Optional[float] = Field(None, ge=0)

    @model_validator(mode="after")
    def validate_rate_range(self):
        if self.annual_interest_rate_min is not None and self.annual_interest_rate_min > self.annual_interest_rate:
            raise ValueError("The minimum rate exceeds the assessment rate.")
        return self


class CapacityCalculation(BaseModel):
    months: list[str]
    income: float | None
    existing_emi: float | None
    fixed_obligations: float | None
    essential_expense: float | None
    recorded_credits: float | None
    recorded_debits: float | None
    spending_debits: float | None
    own_transfer_credits: float | None
    own_transfer_debits: float | None
    target_foir: float
    additional_capacity: float | None


class EvidenceOut(BaseModel):
    monthly_reliable_income: float
    existing_fixed_obligations: float
    hypothetical_emi: float
    essential_expense: float
    foir: Optional[float] = None
    caution_foir_limit: float = FOIR_HIGH_RISK_THRESHOLD
    disposable_income_after_loan: float
    total_monthly_emi: float | None = None
    remaining_additional_capacity: float | None = None
    cash_after_recorded_outflows_and_emi: float | None = None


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
    calculation: CapacityCalculation
    emi: float
    emi_at_min_rate: Optional[float] = None
    foir: Optional[float] = None
    disposable_income_after_loan: float
    verdict: str
    evidence: EvidenceOut
    disclaimer: str
    framing: Optional[FramingOut] = None
    message: Optional[str] = None


class CapacityScenario(BaseModel):
    tenure_months: int
    annual_interest_rate: float
    max_safe_emi: float
    max_safe_principal: float
    foir_at_this_level: Optional[float] = None
    rate_label: str = "illustrative"


class LoanCapacityResponse(BaseModel):
    calculation: CapacityCalculation
    scenarios: List[CapacityScenario]
    disclaimer: str
    insufficient_data: bool = False


class InsufficientDataResponse(BaseModel):
    calculation: CapacityCalculation
    verdict: str = "insufficient_data"
    message: str
    disclaimer: str
    complete_months_found: int
    required_months: int = MIN_COMPLETE_MONTHS


class LoanAssessInsufficientData(InsufficientDataResponse):
    emi: float
    emi_at_min_rate: Optional[float] = None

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
    rate_type: Optional[str] = None
    processing_fee: Optional[str] = None
    processing_fee_amount: Optional[float] = None
    processing_fee_missing: bool = False
    min_credit_score: Optional[int] = None
    min_income_monthly: Optional[float] = None
    prepayment_charges: Optional[str] = None
    emi: float
    emi_at_min_rate: Optional[float] = None
    repayment_before_fees: Optional[float] = None
    total_cost: Optional[float] = None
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
    interest_rate_min: Optional[float] = None
    interest_rate_max: Optional[float] = None
    emi: Optional[float] = None
    emi_at_min_rate: Optional[float] = None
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

    def average(key: str) -> float | None:
        if not n or any(s.get(key) is None for s in complete_months):
            return None
        return round(sum(float(s[key]) for s in complete_months) / n, 2)

    income = average("loan_reliable_income")
    fixed = average("loan_fixed_obligations")
    essential = average("loan_essential_expense")
    capacity = None
    if n >= MIN_COMPLETE_MONTHS and income is not None and income > 0 and fixed is not None:
        capacity = additional_emi_capacity(income, fixed, FOIR_CAUTION_THRESHOLD)
    calculation = CapacityCalculation(
        months=coverage["months"], income=income, existing_emi=average("loan_existing_emi"),
        fixed_obligations=fixed, essential_expense=essential, target_foir=FOIR_CAUTION_THRESHOLD,
        additional_capacity=capacity, recorded_credits=average("recorded_credits"),
        recorded_debits=average("recorded_debits"), spending_debits=average("spending_debits"),
        own_transfer_debits=average("own_transfer_debits"),
        own_transfer_credits=average("own_transfer_credits"),
    )

    return {
        "monthly_reliable_income": income or 0.0,
        "existing_fixed_obligations": fixed or 0.0,
        "essential_expense": essential or 0.0,
        "calculation": calculation,
        "complete_month_count": n,
        "statement_coverage": coverage,
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post(
    "/assess",
    response_model=LoanAssessResponse | LoanAssessInsufficientData,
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
    summaries = await get_loan_monthly_summaries(current_user.id)
    financials = _extract_user_financials(summaries)

    emi, emi_at_min = estimate_emis(body.loan_amount, body.tenure_months,
                                    body.annual_interest_rate, body.annual_interest_rate_min)
    calculation = financials["calculation"]
    if financials["complete_month_count"] < MIN_COMPLETE_MONTHS or calculation.fixed_obligations is None or calculation.essential_expense is None:
        return LoanAssessInsufficientData(
            calculation=calculation,
            emi=emi, emi_at_min_rate=emi_at_min,
            message=(
                f"You need at least {MIN_COMPLETE_MONTHS} complete months of "
                f"financial data within the last six completed calendar months for an affordability assessment. "
                f"Complete months found: {financials['complete_month_count']}. Check that their transaction details are available."
            ),
            disclaimer=DISCLAIMER,
            complete_months_found=financials["complete_month_count"],
        )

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

    # The observed debit total already includes every imported EMI payment.
    evidence = EvidenceOut(**result["evidence"],
        total_monthly_emi=round(calculation.existing_emi + emi, 2) if calculation.existing_emi is not None else None,
        remaining_additional_capacity=round(calculation.additional_capacity - emi, 2) if calculation.additional_capacity is not None else None,
        cash_after_recorded_outflows_and_emi=round(calculation.recorded_credits - calculation.recorded_debits - emi, 2)
        if calculation.recorded_credits is not None and calculation.recorded_debits is not None else None,
    )
    return LoanAssessResponse(
        calculation=calculation,
        emi=emi, emi_at_min_rate=emi_at_min,
        foir=result["foir"],
        disposable_income_after_loan=result["disposable_income_after_loan"],
        verdict=result["verdict"],
        evidence=evidence,
        disclaimer=DISCLAIMER,
        framing=framing,
        message=NO_RELIABLE_INCOME_MESSAGE if result["verdict"] == "insufficient_data" else None,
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
    summaries = await get_loan_monthly_summaries(current_user.id)
    financials = _extract_user_financials(summaries)

    calculation = financials["calculation"]
    if financials["complete_month_count"] < MIN_COMPLETE_MONTHS or calculation.fixed_obligations is None:
        return InsufficientDataResponse(
            calculation=calculation,
            message=(
                f"You need at least {MIN_COMPLETE_MONTHS} complete months of "
                f"financial data within the last six completed calendar months for borrowing capacity estimates. "
                f"Complete months found: {financials['complete_month_count']}. Check that their transaction details are available."
            ),
            disclaimer=DISCLAIMER,
            complete_months_found=financials["complete_month_count"],
        )

    if financials["monthly_reliable_income"] <= 0:
        return InsufficientDataResponse(
            calculation=calculation,
            message=NO_RELIABLE_INCOME_MESSAGE,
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
        calculation=calculation,
        scenarios=scenarios,
        disclaimer=DISCLAIMER,
    )

async def _get_affordable_scheme_result(user_id: str, loan_type: str, loan_amount: float | None, tenure_months: int | None) -> tuple[dict, dict]:
    from app.db.mongo import get_database
    summaries = await get_loan_monthly_summaries(user_id)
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


@router.get("/catalogue", response_model=SchemeCatalogueResponse, response_model_exclude_unset=True,
            summary="Browse stored loan products without a personal recommendation")
async def get_scheme_catalogue(
    loan_type: str = Query("all"),
    loan_amount: Optional[float] = Query(None, gt=0, allow_inf_nan=False),
    tenure_months: Optional[int] = Query(None, gt=0),
    current_user: UserOut = Depends(get_current_user),
):
    from app.db.mongo import get_database

    records = await get_database().loan_schemes.find(loan_type_query(loan_type)).sort(
        [("institution", 1), ("product_name", 1)]
    ).to_list(length=None)
    schemes = []
    for record in records:
        minimum, maximum = published_rates(record)
        rate = maximum if maximum is not None else minimum
        estimates = {}
        if loan_amount is not None and tenure_months is not None:
            if not matches_loan_terms(record, loan_amount, tenure_months):
                continue
            if rate is not None:
                estimates["emi"], estimates["emi_at_min_rate"] = estimate_emis(
                    loan_amount, tenure_months, rate, minimum)
        schemes.append(CatalogueScheme(
            institution=record.get("institution") or "Unknown",
            product_name=record.get("product_name") or "Unknown",
            loan_type=record.get("loan_type") or "Unknown",
            interest_rate=rate, **estimates,
            interest_rate_min=minimum, interest_rate_max=maximum,
            special_features=record.get("special_features") or [],
            source_url=record.get("source_url"), last_verified_date=record.get("last_verified_date"),
        ))
    if schemes:
        synthesis = "Published loan products. Affordability has not been assessed."
    elif records:
        synthesis = "No loan products match the selected amount and tenure."
    else:
        synthesis = "No loan products are stored for this loan type."
    return SchemeCatalogueResponse(schemes=schemes, verdict="catalogue", synthesis=synthesis,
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

"""Published loan products, independent of personal affordability."""

from pydantic import BaseModel, Field

from .loan_affordability import estimate_emis
from .scheme_eligibility import loan_type_query, matches_scheme_terms, published_rate_bounds


class CatalogueScheme(BaseModel):
    institution: str
    product_name: str
    loan_type: str
    interest_rate: float | None = None
    interest_rate_min: float | None = None
    interest_rate_max: float | None = None
    emi: float | None = None
    emi_at_min_rate: float | None = None
    special_features: list[str] = Field(default_factory=list)
    source_url: str | None = None
    last_verified_date: str | None = None


class LoanSchemeComparison(CatalogueScheme):
    rate_type: str | None = "floating"
    processing_fee: str | None = None
    processing_fee_amount: float | None = None
    processing_fee_missing: bool = False
    min_credit_score: int | None = None
    min_income_monthly: float | None = None
    prepayment_charges: str | None = None
    repayment_before_fees: float | None = None
    total_cost: float | None = None


async def find_catalogue_schemes(
    loan_type: str, *, terms: tuple[float, int | None] | None = None,
) -> list[CatalogueScheme]:
    from app.db.mongo import get_database

    records = await get_database().loan_schemes.find(loan_type_query(loan_type)).sort(
        [("institution", 1), ("product_name", 1)],
    ).to_list(length=None)
    schemes = []
    for record in records:
        if terms is not None and not matches_scheme_terms(record, *terms):
            continue
        lower, upper = published_rate_bounds(record)
        rate = upper if upper is not None else lower
        estimates = {}
        if terms is not None and terms[1] is not None and rate is not None:
            estimates["emi"], estimates["emi_at_min_rate"] = estimate_emis(terms[0], terms[1], rate, lower)
        schemes.append(CatalogueScheme(
            institution=record.get("institution") or "Unknown",
            product_name=record.get("product_name") or "Unknown",
            loan_type=record.get("loan_type") or "Unknown",
            interest_rate=rate, **estimates,
            interest_rate_min=lower,
            interest_rate_max=upper,
            special_features=record.get("special_features") or [],
            source_url=record.get("source_url"),
            last_verified_date=record.get("last_verified_date"),
        ))
    return schemes

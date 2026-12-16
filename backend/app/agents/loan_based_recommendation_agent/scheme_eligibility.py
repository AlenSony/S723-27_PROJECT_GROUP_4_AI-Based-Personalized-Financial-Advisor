"""Shared deterministic affordability gate for API and chat scheme lists."""

from math import isfinite
import re

from .loan_affordability import MIN_COMPLETE_MONTHS, estimate_emis, assess_loan_affordability


def _nonnegative_number(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if isfinite(result) and result >= 0 else None


def published_rates(scheme: dict) -> tuple[float | None, float | None]:
    minimum = _nonnegative_number(scheme.get("interest_rate_min"))
    maximum = _nonnegative_number(scheme.get("interest_rate_max"))
    if minimum is not None and maximum is not None and minimum > maximum:
        return None, None
    return minimum, maximum


def matches_loan_terms(scheme: dict, amount: float, months: int) -> bool:
    for value, min_key, max_key in (
        (amount, "loan_amount_min", "loan_amount_max"),
        (months, "tenure_min_months", "tenure_max_months"),
    ):
        minimum = _nonnegative_number(scheme.get(min_key))
        maximum = _nonnegative_number(scheme.get(max_key))
        if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
            return False
    return True


def _processing_fee_amount(scheme: dict, principal: float) -> float | None:
    """Calculate the published fee in rupees, or leave it unknown."""
    kind = str(scheme.get("processing_fee_type") or "").strip().lower()
    if kind == "waived":
        return 0.0
    if kind in {"", "not specified"}:
        # Older catalogue entries may give a fixed fee as plain display text.
        # Only accept an explicit rupee amount or waiver, not ranges or terms.
        text = str(scheme.get("processing_fee") or "").strip().lower()
        if text in {"waived", "nil", "no processing fee"}:
            return 0.0
        fixed = re.fullmatch(r"(?:₹|inr|rs\.?)\s*(\d+(?:,\d+)*(?:\.\d{1,2})?)", text)
        return _nonnegative_number(fixed[1].replace(",", "")) if fixed else None
    value = _nonnegative_number(scheme.get("processing_fee_value"))
    if value is None or kind not in {"flat", "percentage"}:
        return None
    minimum = _nonnegative_number(scheme.get("processing_fee_min_amount"))
    maximum = _nonnegative_number(scheme.get("processing_fee_max_amount"))
    if minimum is not None and maximum is not None and minimum > maximum:
        return None
    fee = principal * (value / 100) if kind == "percentage" else value
    if minimum is not None:
        fee = max(fee, minimum)
    if maximum is not None:
        fee = min(fee, maximum)
    return round(fee, 2) if isfinite(fee) else None


def loan_type_query(loan_type: str) -> dict:
    kind = loan_type.strip().lower()
    if kind == "all":
        return {}
    if kind in {"car", "vehicle_four_wheeler"}:
        return {"loan_type": {"$in": ["vehicle_four_wheeler", "car"]}}
    if kind in {"vehicle", "auto"}:
        return {"loan_type": {"$in": ["vehicle_four_wheeler", "vehicle_two_wheeler", "car"]}}
    return {"loan_type": kind}


def affordable_schemes(schemes: list[dict], financials: dict, loan_amount: float | None, tenure_months: int | None) -> dict:
    """Return only schemes with a recommended affordability verdict.

    Check the upper published rate when a range exists. Never invent a rate,
    principal or tenure. Caution is a valid assessment, not a recommendation.
    """
    number = _nonnegative_number

    def empty(verdict, message):
        return {"schemes": [], "verdict": verdict, "message": message}

    if loan_amount is None or tenure_months is None:
        return empty("parameters_required", "Choose a loan amount and tenure before requesting affordable schemes.")
    amount = number(loan_amount)
    if amount is None or amount <= 0 or isinstance(loan_amount, bool) or isinstance(tenure_months, bool) or not isinstance(tenure_months, int) or tenure_months <= 0:
        return empty("invalid_parameters", "Loan amount and tenure must be finite positive values.")
    loan_amount = amount
    income = number(financials.get("monthly_reliable_income"))
    fixed = number(financials.get("existing_fixed_obligations"))
    essential = number(financials.get("essential_expense"))
    if financials.get("complete_month_count", 0) < MIN_COMPLETE_MONTHS or fixed is None or essential is None:
        return empty("insufficient_data", f"At least {MIN_COMPLETE_MONTHS} complete months with reliable income and expense data are required within the last six completed calendar months.")
    if income is None or income <= 0:
        return empty("insufficient_data", "No confirmed salary or recurring income was found in the recent complete months.")

    matches = []
    caution = False
    assessed_count = 0
    for scheme in schemes:
        minimum_income = number(scheme.get("min_income_monthly"))
        if minimum_income is not None and income < minimum_income:
            continue
        if not matches_loan_terms(scheme, loan_amount, tenure_months):
            continue
        minimum, maximum = published_rates(scheme)
        rate = maximum if maximum is not None else minimum
        if rate is None:
            continue
        try:
            emi, emi_at_min = estimate_emis(loan_amount, tenure_months, rate, minimum)
        except (OverflowError, ZeroDivisionError):
            continue
        if not isfinite(emi) or emi <= 0:
            continue
        assessment = assess_loan_affordability(income, fixed, emi, essential)
        assessed_count += 1
        if assessment["verdict"] != "recommended":
            caution |= assessment["verdict"] == "consider_with_caution"
            continue
        repayment = emi * tenure_months
        if not isfinite(repayment):
            continue
        fee = _processing_fee_amount(scheme, loan_amount)
        total_cost = repayment + fee if fee is not None else None
        if total_cost is not None and not isfinite(total_cost):
            continue
        credit_score = number(scheme.get("min_credit_score"))
        matches.append({
            "institution": scheme.get("institution", "Unknown"), "product_name": scheme.get("product_name", "Unknown"),
            "interest_rate": rate, "interest_rate_min": minimum, "interest_rate_max": maximum,
            "rate_type": scheme.get("rate_type"), "emi": emi, "emi_at_min_rate": emi_at_min,
            "processing_fee": str(scheme["processing_fee"]) if scheme.get("processing_fee") is not None else None,
            "processing_fee_amount": fee,
            "processing_fee_missing": fee is None,
            "min_credit_score": int(credit_score) if credit_score is not None and credit_score.is_integer() else None,
            "min_income_monthly": number(scheme.get("min_income_monthly")),
            "prepayment_charges": scheme.get("prepayment_charges"),
            "repayment_before_fees": round(repayment, 2),
            "total_cost": round(total_cost, 2) if total_cost is not None else None,
            "affordability": assessment,
            "special_features": scheme.get("special_features", []), "source_url": scheme.get("source_url"),
            "last_verified_date": scheme.get("last_verified_date"),
        })
    matches.sort(key=lambda s: (
        s["processing_fee_missing"],
        s["repayment_before_fees"] if s["total_cost"] is None else s["total_cost"],
        s["institution"], s["product_name"],
    ))
    if not matches:
        if not assessed_count:
            return empty("no_matching_schemes", "No schemes with usable published rates match the requested amount, tenure, and known eligibility constraints.")
        return empty("consider_with_caution" if caution else "not_recommended",
                     "No schemes passed the recommended affordability threshold for this amount and tenure. Reduce the amount or review your borrowing capacity.")
    message = "These schemes passed the affordability check at their highest available published rate."
    if any(s["processing_fee_missing"] for s in matches):
        message += " Offers with an unknown processing fee are shown after offers with a calculable cost."
    return {"schemes": matches, "verdict": "recommended", "message": message}


def scheme_disclaimer(schemes: list[dict]) -> str:
    dates = sorted({s["last_verified_date"] for s in schemes if s.get("last_verified_date")})
    date_text = ", ".join(dates) if dates else "an unknown verification date"
    return f"Indicative comparisons use published scheme data verified on {date_text}. Verify current rates, fees, credit eligibility and terms directly with the lender; this is not an offer or approval."

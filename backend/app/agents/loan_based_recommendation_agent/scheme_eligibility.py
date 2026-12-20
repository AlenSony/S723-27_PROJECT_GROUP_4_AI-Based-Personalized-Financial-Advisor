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


def matches_scheme_terms(scheme: dict, amount: float, tenure: int | None) -> bool:
    bounds = (
        ("loan_amount_min", amount, True), ("loan_amount_max", amount, False),
        ("tenure_min_months", tenure, True), ("tenure_max_months", tenure, False),
    )
    return all(
        value is None or (bound := _nonnegative_number(scheme.get(key))) is None
        or (value >= bound if minimum else value <= bound)
        for key, value, minimum in bounds
    )


def published_rate_bounds(scheme: dict) -> tuple[float | None, float | None]:
    minimum = _nonnegative_number(scheme.get("interest_rate_min"))
    maximum = _nonnegative_number(scheme.get("interest_rate_max"))
    if minimum is not None and maximum is not None and minimum > maximum:
        return None, None
    return minimum, maximum


def _compare_scheme(scheme: dict, amount: float, tenure: int) -> dict:
    lower, upper = published_rate_bounds(scheme)
    rate = max((rate for rate in (lower, upper) if rate is not None), default=None)
    emi = emi_at_min = None
    repayment = None
    if rate is not None:
        try:
            payment, lower_payment = estimate_emis(amount, tenure, rate, lower)
            total = payment * tenure
            if isfinite(total) and payment > 0:
                emi, emi_at_min = payment, lower_payment
                repayment = total
        except (OverflowError, ZeroDivisionError):
            pass
    fee = _processing_fee_amount(scheme, amount)
    total_cost = repayment + fee if repayment is not None and fee is not None else None
    score = _nonnegative_number(scheme.get("min_credit_score"))
    return {
        "institution": scheme.get("institution") or "Unknown",
        "product_name": scheme.get("product_name") or "Unknown",
        "loan_type": scheme.get("loan_type") or "Unknown",
        "interest_rate": rate, "interest_rate_min": lower, "interest_rate_max": upper,
        "rate_type": scheme.get("rate_type", "floating"), "emi": emi, "emi_at_min_rate": emi_at_min,
        "processing_fee": str(scheme["processing_fee"]) if scheme.get("processing_fee") is not None else None,
        "processing_fee_amount": fee,
        "processing_fee_missing": fee is None,
        "min_credit_score": int(score) if score is not None and score.is_integer() else None,
        "min_income_monthly": _nonnegative_number(scheme.get("min_income_monthly")),
        "prepayment_charges": scheme.get("prepayment_charges"),
        "repayment_before_fees": round(repayment, 2) if repayment is not None else None,
        "total_cost": round(total_cost, 2) if total_cost is not None and isfinite(total_cost) else None,
        "special_features": scheme.get("special_features") or [],
        "source_url": scheme.get("source_url"),
        "last_verified_date": scheme.get("last_verified_date"),
    }


def affordable_schemes(schemes: list[dict], financials: dict, loan_amount: float | None, tenure_months: int | None) -> dict:
    """Compare published products and recommend only those that pass affordability."""
    available = []

    def empty(verdict, message):
        return {"available_schemes": available, "schemes": [], "verdict": verdict, "message": message}

    if loan_amount is None or tenure_months is None:
        return empty("parameters_required", "Choose a loan amount and tenure before requesting affordable schemes.")
    amount = _nonnegative_number(loan_amount)
    if amount is None or amount <= 0 or isinstance(loan_amount, bool) or isinstance(tenure_months, bool) or not isinstance(tenure_months, int) or tenure_months <= 0:
        return empty("invalid_parameters", "Loan amount and tenure must be finite positive values.")

    available = [
        _compare_scheme(scheme, amount, tenure_months)
        for scheme in schemes if matches_scheme_terms(scheme, amount, tenure_months)
    ]
    available.sort(key=lambda scheme: (
        scheme["total_cost"] is None,
        scheme["total_cost"] or scheme["repayment_before_fees"] or float("inf"),
        scheme["institution"], scheme["product_name"],
    ))
    income = _nonnegative_number(financials.get("monthly_reliable_income"))
    fixed = _nonnegative_number(financials.get("existing_fixed_obligations"))
    essential = _nonnegative_number(financials.get("essential_expense"))
    if financials.get("complete_month_count", 0) < MIN_COMPLETE_MONTHS or fixed is None or essential is None:
        return empty("insufficient_data", f"At least {MIN_COMPLETE_MONTHS} complete months with reliable income and expense data are required within the last six completed calendar months.")
    if income is None or income <= 0:
        return empty("insufficient_data", "No confirmed salary or recurring income was found in the recent complete months.")

    matches = []
    caution = False
    below_income_minimum = False
    assessed = False
    for scheme in available:
        minimum_income = scheme["min_income_monthly"]
        if minimum_income is not None and income < minimum_income:
            below_income_minimum = True
            continue
        if scheme["emi"] is None:
            continue
        assessment = assess_loan_affordability(income, fixed, scheme["emi"], essential)
        assessed = True
        if assessment["verdict"] != "recommended":
            caution |= assessment["verdict"] == "consider_with_caution"
            continue
        matches.append({**scheme, "affordability": assessment})

    if not matches:
        if assessed:
            return empty("consider_with_caution" if caution else "not_recommended",
                         "No schemes passed the recommended affordability threshold for this amount and tenure. Your monthly repayments could strain your budget.")
        if below_income_minimum:
            return empty("not_recommended", "Your verified monthly income is below a published lender minimum, and no other matching options could be recommended.")
        return empty("no_matching_schemes",
                     "No matching products have usable pricing for an affordability check." if available
                     else "No published products match the requested loan type, amount and tenure.")
    return {
        "available_schemes": available, "schemes": matches, "verdict": "recommended",
        "message": "The options named below passed the affordability check at their highest published rates.",
    }


def scheme_disclaimer(schemes: list[dict]) -> str:
    dates = sorted({s["last_verified_date"] for s in schemes if s.get("last_verified_date")})
    date_text = ", ".join(dates) if dates else "an unknown verification date"
    return f"Indicative comparisons use published scheme data verified on {date_text}. Verify current rates, fees, credit eligibility and terms directly with the lender; this is not an offer or approval."

"""Answer amount-specific loan requests using the catalogue and affordability gate."""

from dataclasses import dataclass
import logging
import re

from app.agents.loan_based_recommendation_agent.loan_affordability import ILLUSTRATIVE_ANNUAL_RATE
from app.agents.loan_based_recommendation_agent.scheme_catalogue import find_catalogue_schemes
from app.agents.loan_based_recommendation_agent.scheme_eligibility import scheme_disclaimer
from app.ml.chat_response_schema import (
    ChatResponseStructure, LoanOptionsAttachment, LoanScenarioAttachment, get_minimal_safe_structure,
)
from app.ml.chat_tools import get_loan_schemes_tool
from app.utils.currency import format_inr

logger = logging.getLogger(__name__)

_TYPE = re.compile(r"\b(car|auto|home|housing|personal|gold|education|student|business|vehicle|two[- ]wheeler)\s+loans?\b", re.I)
_PURPOSE = re.compile(
    r"\bloans?\b[^!?\n]{0,100}?\b(?:for|to)\s+(?:(?:buy(?:ing)?|purchase|purchasing|"
    r"finance|financing)\s+)?(?:an?\s+|my\s+)?(?:new\s+|used\s+)?"
    r"(car|home|house|vehicle|bike|motorcycle|studies|education|business)\b",
    re.I,
)
_TYPES = {
    "auto": "car", "housing": "home", "house": "home", "student": "education",
    "studies": "education", "bike": "vehicle_two_wheeler", "motorcycle": "vehicle_two_wheeler",
    "two-wheeler": "vehicle_two_wheeler", "two wheeler": "vehicle_two_wheeler",
}
_CURRENCY = r"(?:₹|rs\.?|inr)"
_NUMBER = r"(?:\d+(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\d,]|\.\d)"
_UNIT = r"crores?|lakhs?|lacs?|l|k"
_AMOUNT = rf"(?:{_CURRENCY}\s*)?(?P<amount>{_NUMBER})(?:\s*(?P<unit>{_UNIT})\b)?"
_TERM_UNIT = r"years?|yrs?|months?|mos?"
_AFTER_LOAN = re.compile(
    rf"\bloans?\s+(?:(?:of|for|worth|amount(?:\s+of)?)\s+)?{_AMOUNT}"
    rf"(?!\s*(?:%|{_TERM_UNIT}\b))", re.I,
)
_BEFORE_LOAN = re.compile(
    rf"(?<![-$\w.,]){_AMOUNT}(?:\s+for(?:\s+an?)?)?"
    r"(?:\s+(?:car|auto|home|housing|personal|gold|education|student|business|vehicle|two[- ]wheeler))?"
    r"\s+loans?\b", re.I,
)
_AFTER_PURPOSE = re.compile(
    rf"\s+(?:for|of|worth)\s+{_AMOUNT}(?!\s*(?:%|{_TERM_UNIT}\b))", re.I,
)
_TENURE = re.compile(rf"\b(\d+(?:\.\d+)?)\s*[- ]?\s*({_TERM_UNIT})\b", re.I)
_RATE = re.compile(r"(?<![-\d.])(\d+(?:\.\d+)?)\s*(?:%|percent\b)(?:\s*(per month|monthly)\b)?", re.I)
_MULTIPLIERS = dict.fromkeys(("lakh", "lakhs", "lac", "lacs", "l"), 100_000) | {
    "crore": 10_000_000, "crores": 10_000_000, "k": 1_000,
}
_DEFAULT_TENURE_MONTHS = 60


@dataclass(frozen=True)
class LoanChatRequest:
    loan_type: str
    amount: float
    tenure: int | None
    rate: float | None


def parse_loan_request(message: str) -> LoanChatRequest | None:
    purpose = _PURPOSE.search(message)
    kind = _TYPE.search(message) or purpose
    if not kind:
        return None
    amount_match = _AFTER_LOAN.search(message) or _BEFORE_LOAN.search(message)
    if not amount_match and purpose:
        amount_match = _AFTER_PURPOSE.match(message, purpose.end())
    if not amount_match:
        return None
    amount = float(amount_match["amount"].replace(",", "")) * _MULTIPLIERS.get(
        (amount_match["unit"] or "").lower(), 1,
    )
    tenure_match = _TENURE.search(message)
    months = None
    if tenure_match:
        months = float(tenure_match[1]) * (12 if tenure_match[2].lower().startswith("y") else 1)
        if not months.is_integer() or not 1 <= months <= 480:
            return None
    rate_match = _RATE.search(message)
    rate = float(rate_match[1]) * (12 if rate_match[2] else 1) if rate_match else None
    if not 1 <= amount <= 10_000_000_000 or (rate is not None and not 0 <= rate <= 100):
        return None
    loan_type = kind[1].lower()
    return LoanChatRequest(_TYPES.get(loan_type, loan_type), amount, int(months) if months else None, rate)


async def build_loan_chat_response(
    user_id: str, request: LoanChatRequest,
) -> tuple[ChatResponseStructure, LoanScenarioAttachment, LoanOptionsAttachment]:
    tenure = request.tenure or _DEFAULT_TENURE_MONTHS
    rate = request.rate if request.rate is not None else ILLUSTRATIVE_ANNUAL_RATE
    rate_label = f"{rate:g}% annual interest"
    if request.rate is None:
        rate_label += " (illustrative)"
    term_label = f"{tenure} months" + (" (assumed)" if request.tenure is None else "")
    type_label = request.loan_type.replace("vehicle_two_wheeler", "two-wheeler")
    amount_label = format_inr(request.amount, include_decimals=request.amount % 1 != 0)
    summary = (
        f"For a ₹{amount_label} {type_label} loan, the simulator starts at "
        f"{term_label} and {rate_label}."
    )

    if request.tenure is not None:
        try:
            result = await get_loan_schemes_tool(user_id, request.loan_type, request.amount, request.tenure)
        except Exception:
            logger.exception("Chat loan comparison failed.")
            result = {
                "available_schemes": [], "recommended_schemes": [],
                "verdict": "assessment_unavailable",
                "reason": "I couldn't load the loan options or check affordability right now.",
            }
    else:
        result = {
            "available_schemes": [], "recommended_schemes": [],
            "verdict": "parameters_required",
            "reason": "Include a loan tenure for a personal affordability check.",
        }
        try:
            catalogue = await find_catalogue_schemes(request.loan_type, terms=(request.amount, None))
            result["available_schemes"] = [product.model_dump() for product in catalogue]
            result["disclaimer"] = scheme_disclaimer(result["available_schemes"])
            if not catalogue:
                summary += " No published products match this loan amount."
        except Exception:
            logger.exception("Chat loan catalogue lookup failed.")
            summary += " I couldn't load published loan products right now."

    reply = get_minimal_safe_structure(summary)
    reply["schemes"] = result["recommended_schemes"] or None
    reply["disclaimer_required"] = True
    scenario = LoanScenarioAttachment(
        loan_amount=request.amount, annual_interest_rate=rate, tenure_months=tenure,
    )
    return reply, scenario, build_loan_options_attachment(result)


def build_loan_options_attachment(result: dict) -> LoanOptionsAttachment:
    return LoanOptionsAttachment(
        available_schemes=result["available_schemes"],
        loan_amount=result.get("loan_amount"),
        tenure_months=result.get("tenure_months"),
        verdict=result["verdict"],
        message=result["reason"],
        disclaimer=result.get("disclaimer", ""),
    )

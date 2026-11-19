import json
import logging
from typing import List, Dict, Any, Tuple
from pydantic import BaseModel, Field

from app.services import llm_gateway

logger = logging.getLogger(__name__)

class SynthesisOutput(BaseModel):
    overall_synthesis: str = Field(
        ..., description="A short overview (2-4 sentences) summarizing the recommendation set as a whole"
    )
    scheme_reasoning: List[str]

SYNTHESIS_PROMPT = """You are a financial advisor explaining loan recommendations to a user.

User profile:
- Risk profile: {risk_profile}
- Monthly income: {monthly_income}
- Existing EMI/debt load: {existing_emi}
- Stated loan purpose (if any): {loan_purpose}

Recommended schemes (in order):
{scheme_list_block}

Write:
1. An overall_synthesis: 2-4 sentences summarizing why this set of schemes suits the user overall
   (e.g. balance of interest rate vs institution reliability vs fit for their risk profile).
2. For EACH scheme, in the same order as listed above, a reason_for_recommendation:
   one short sentence per scheme, in the same order as the input list, on why THAT specific scheme was included for THIS user — reference concrete numbers or profile factors.

Return scheme_reasoning as a flat array of strings in the same order and count as the input scheme list.
Repayment totals include known processing fees only. When a processing fee is
unknown, say that the full cost is unavailable and avoid calling the offer cheaper.

You must respond in pure JSON format matching this schema:
{json_schema}
"""

def build_scheme_list_block(schemes: List[Dict[str, Any]]) -> str:
    lines = []
    for i, s in enumerate(schemes):
        features = s.get('special_features', [])
        cost = (
            f"repayment before fees: {s.get('repayment_before_fees')} | processing fee unknown"
            if s.get("processing_fee_missing")
            else f"repayment including known processing fee: {s.get('total_cost')}"
        )
        lines.append(
            f"{i}. {s.get('institution')} - {s.get('product_name')} | "
            f"rate: {s.get('interest_rate')}% | EMI: {s.get('emi')} | {cost} | "
            f"features: {features}"
        )
    return "\n".join(lines)

def _call_llm_synthesis(prompt: str) -> SynthesisOutput:
    # Use max_tokens=2048 and reasoning_effort="low" as it's a reasoning model
    last_err = None
    for _ in range(2):
        try:
            response, used_model = llm_gateway.call_llm_with_fallback(
                messages=[{"role": "system", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=2048,
                reasoning_effort="low"
            )
            content = response.choices[0].message.content
            logger.info("Loan scheme synthesis completed via model '%s'", used_model)
            return SynthesisOutput.model_validate_json(content)
        except Exception as e:
            last_err = e
    raise last_err

def synthesize_loan_schemes(
    schemes: List[Dict[str, Any]],
    risk_profile: str,
    monthly_income: float,
    existing_emi: float,
    loan_purpose: str | None,
) -> Tuple[str, List[Dict[str, Any]]]:
    if not schemes:
        return "Based on your financial profile, we could not find any loan schemes you are currently eligible for.", []

    prompt = SYNTHESIS_PROMPT.format(
        risk_profile=risk_profile,
        monthly_income=monthly_income,
        existing_emi=existing_emi,
        loan_purpose=loan_purpose or "not specified",
        scheme_list_block=build_scheme_list_block(schemes),
        json_schema=json.dumps(SynthesisOutput.model_json_schema(), indent=2)
    )

    try:
        result = _call_llm_synthesis(prompt)

        for i, scheme in enumerate(schemes):
            if i < len(result.scheme_reasoning):
                scheme["reason_for_recommendation"] = result.scheme_reasoning[i]
            else:
                scheme["reason_for_recommendation"] = "Selected based on your financial profile."

        return result.overall_synthesis, schemes

    except Exception as e:
        logger.error(f"Error during LLM synthesis: {e}")
        # Fallback
        for i, scheme in enumerate(schemes):
            scheme["reason_for_recommendation"] = "Selected based on your financial profile."
        return "Recommendations are based on your risk profile and current financial summary.", schemes

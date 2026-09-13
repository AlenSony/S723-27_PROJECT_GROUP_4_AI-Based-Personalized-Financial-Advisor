from datetime import datetime
import logging
from typing import Optional, Dict, Any, List
import inspect

from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.transactions_repository import get_user_transactions
from app.db.risk_profile_repository import get_current_risk_profile
from app.ml.income_detection import build_monthly_report
from app.ml.risk_framing import get_loan_verdict_framing
from app.agents.loan_based_recommendation_agent.loan_affordability import (
    assess_loan_affordability,
    max_safe_loan_amount
)
from app.agents.loan_based_recommendation_agent.loan_recommendation import _extract_user_financials

logger = logging.getLogger(__name__)

def strip_user_id_from_schema(schema: dict) -> dict:
    """
    Structurally enforce that `user_id` is never exposed to the LLM
    as a fillable field. Takes the full JSON schema dict and removes
    `user_id` from properties and required list.
    """
    new_schema = schema.copy()
    if "function" in new_schema and "parameters" in new_schema["function"]:
        func = new_schema["function"].copy()
        params = func["parameters"].copy()
        func["parameters"] = params
        new_schema["function"] = func
        
        if "properties" in params:
            props = params["properties"].copy()
            if "user_id" in props:
                del props["user_id"]
            params["properties"] = props
            
        if "required" in params:
            required = list(params["required"])
            if "user_id" in required:
                required.remove("user_id")
            params["required"] = required
            
    return new_schema


# ---------------------------------------------------------------------------
# Tool: get_monthly_summary
# ---------------------------------------------------------------------------

async def get_monthly_summary(user_id: str, month: Optional[str] = None) -> dict:
    """Fetch the user's financial bucket summary (income, savings, essential, discretionary)."""
    summaries = await get_monthly_summaries(user_id)
    if not summaries:
        return {"insufficient_data": True, "reason": "No monthly summaries found for this user."}
        
    if month:
        filtered = [s for s in summaries if s.get("month") == month]
        if not filtered:
            return {"insufficient_data": True, "reason": f"No data found for the requested month: {month}."}
        return {"monthly": filtered}
    
    # If no month specified, return the most recent up to 6 months
    return {"monthly": summaries[-6:]}

GET_MONTHLY_SUMMARY_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_monthly_summary",
        "description": "Fetch the user's financial bucket summary (income, savings, essential, discretionary).",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "month": {
                    "type": "string",
                    "description": "Optional calendar month in YYYY-MM format (e.g., '2026-05'). If omitted, returns recent months."
                }
            },
            "required": ["user_id"]
        }
    }
}


# ---------------------------------------------------------------------------
# Tool: get_category_trend
# ---------------------------------------------------------------------------

async def get_category_trend(user_id: str, category: str) -> dict:
    """Fetch the user's expenditure trend for a specific category over time."""
    transactions = await get_user_transactions(user_id)
    if not transactions:
        return {"insufficient_data": True, "reason": "No transactions found to compute trend."}
        
    report = build_monthly_report(transactions)
    monthly_data = report.get("monthly", [])
    
    if not monthly_data:
        return {"insufficient_data": True, "reason": "Not enough data to compute monthly trends."}
        
    trend = []
    for m in monthly_data:
        exp_by_cat = m.get("expenditure_by_category", {})
        # Look for exact or case-insensitive match
        amount = 0.0
        for k, v in exp_by_cat.items():
            if k.lower() == category.lower():
                amount = v
                break
        
        trend.append({
            "month": m.get("month"),
            "amount": amount,
            "is_partial_month": m.get("is_partial_month", False)
        })
        
    return {"category": category, "trend": trend}

GET_CATEGORY_TREND_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_category_trend",
        "description": "Fetch the user's expenditure trend for a specific category over time.",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "category": {
                    "type": "string",
                    "description": "The exact transaction category name (e.g., 'Food & Dining', 'Rent')."
                }
            },
            "required": ["user_id", "category"]
        }
    }
}


# ---------------------------------------------------------------------------
# Tool: assess_loan_affordability_tool
# ---------------------------------------------------------------------------

async def assess_loan_affordability_tool(
    user_id: str, 
    loan_amount: float, 
    annual_interest_rate: float, 
    tenure_months: int
) -> dict:
    """Assess whether a hypothetical loan is affordable given the user's income and obligations."""
    summaries = await get_monthly_summaries(user_id)
    financials = _extract_user_financials(summaries)
    
    if financials["complete_month_count"] < 3: # MIN_COMPLETE_MONTHS
        return {
            "insufficient_data": True, 
            "reason": f"Need at least 3 complete months of data for a reliable affordability assessment. Found {financials['complete_month_count']}."
        }
        
    from app.agents.loan_based_recommendation_agent.loan_affordability import compute_emi
    emi = compute_emi(loan_amount, annual_interest_rate, tenure_months)
    
    result = assess_loan_affordability(
        monthly_reliable_income=financials["monthly_reliable_income"],
        existing_fixed_obligations=financials["existing_fixed_obligations"],
        hypothetical_emi=emi,
        essential_expense=financials["essential_expense"],
    )
    result["hypothetical_emi_calculated"] = emi

    # ── Risk-aware framing (narration layer only) ────────────────────────
    risk_category = None
    try:
        profile = await get_current_risk_profile(user_id)
        if profile:
            risk_category = profile.get("final_category")
    except Exception:
        logger.debug("Could not fetch risk profile for chat framing; using default")
    result["framing"] = get_loan_verdict_framing(result["verdict"], risk_category)

    return result

ASSESS_LOAN_AFFORDABILITY_SCHEMA = {
    "type": "function",
    "function": {
        "name": "assess_loan_affordability_tool",
        "description": "Assess whether a hypothetical loan is affordable given the user's income and obligations.",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "loan_amount": {"type": "number", "description": "Loan principal amount"},
                "annual_interest_rate": {"type": "number", "description": "Annual interest rate as a percentage (e.g. 10.0)"},
                "tenure_months": {"type": "integer", "description": "Loan tenure in months"}
            },
            "required": ["user_id", "loan_amount", "annual_interest_rate", "tenure_months"]
        }
    }
}


# ---------------------------------------------------------------------------
# Tool: get_max_safe_loan
# ---------------------------------------------------------------------------

async def get_max_safe_loan(user_id: str, annual_interest_rate: float, tenure_months: int) -> dict:
    """Compute the maximum loan principal that keeps the user's FOIR at a safe level."""
    summaries = await get_monthly_summaries(user_id)
    financials = _extract_user_financials(summaries)
    
    if financials["complete_month_count"] < 3: # MIN_COMPLETE_MONTHS
        return {
            "insufficient_data": True, 
            "reason": f"Need at least 3 complete months of data for borrowing capacity estimates. Found {financials['complete_month_count']}."
        }
        
    result = max_safe_loan_amount(
        monthly_reliable_income=financials["monthly_reliable_income"],
        existing_fixed_obligations=financials["existing_fixed_obligations"],
        essential_expense=financials["essential_expense"],
        annual_interest_rate=annual_interest_rate,
        tenure_months=tenure_months,
    )
    return result

GET_MAX_SAFE_LOAN_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_max_safe_loan",
        "description": "Compute the maximum loan principal that keeps the user's FOIR at a safe level.",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "annual_interest_rate": {"type": "number", "description": "Annual interest rate as a percentage (e.g. 10.0)"},
                "tenure_months": {"type": "integer", "description": "Loan tenure in months"}
            },
            "required": ["user_id", "annual_interest_rate", "tenure_months"]
        }
    }
}


# ---------------------------------------------------------------------------
# Tool: get_risk_profile
# ---------------------------------------------------------------------------

async def get_risk_profile(user_id: str) -> dict:
    """Fetch the user's current risk assessment profile (tolerance, capacity, final category)."""
    profile = await get_current_risk_profile(user_id)
    if not profile:
        return {
            "insufficient_data": True,
            "reason": "No risk profile found for this user. The user has not completed the risk assessment questionnaire.",
        }

    next_due = profile.get("next_reassessment_due")
    next_due_str = next_due.isoformat() if isinstance(next_due, datetime) else str(next_due) if next_due else None

    return {
        "final_category": profile.get("final_category"),
        "tolerance_category": profile.get("tolerance_category"),
        "tolerance_score": profile.get("tolerance_score"),
        "capacity_category": profile.get("capacity_category"),
        "factor_breakdown": profile.get("factor_breakdown", {}),
        "mismatch": profile.get("mismatch", False),
        "used_tolerance_only": profile.get("used_tolerance_only", False),
        "next_reassessment_due": next_due_str,
    }

GET_RISK_PROFILE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_risk_profile",
        "description": "Fetch the user's current personalized risk assessment profile (risk tolerance, financial risk capacity, final category, and mismatch).",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"}
            },
            "required": ["user_id"]
        }
    }
}

# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

# Dictionary of available tool functions by name
TOOL_FUNCTIONS = {
    "get_monthly_summary": get_monthly_summary,
    "get_category_trend": get_category_trend,
    "assess_loan_affordability_tool": assess_loan_affordability_tool,
    "get_max_safe_loan": get_max_safe_loan,
    "get_risk_profile": get_risk_profile,
}

# The LLM-facing schemas (with user_id stripped out)
TOOL_SCHEMAS = [
    strip_user_id_from_schema(GET_MONTHLY_SUMMARY_SCHEMA),
    strip_user_id_from_schema(GET_CATEGORY_TREND_SCHEMA),
    strip_user_id_from_schema(ASSESS_LOAN_AFFORDABILITY_SCHEMA),
    strip_user_id_from_schema(GET_MAX_SAFE_LOAN_SCHEMA),
    strip_user_id_from_schema(GET_RISK_PROFILE_SCHEMA),
]


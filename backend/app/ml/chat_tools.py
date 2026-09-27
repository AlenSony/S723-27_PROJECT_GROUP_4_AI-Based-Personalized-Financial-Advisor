from datetime import datetime, date, timedelta
import logging
from typing import Optional, Dict, Any, List
import inspect
import re

from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.transactions_repository import get_user_transactions
from app.db.risk_profile_repository import get_current_risk_profile
from app.db.spending_analysis_repository import get_user_budget_caps
from app.ml.income_detection import build_monthly_report
from app.ml.risk_framing import get_loan_verdict_framing
from app.ml.spending_analyzer import aggregate_monthly, analyze_spending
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

async def get_max_safe_loan(user_id: str, annual_interest_rate: float, tenure_months: int, target_foir: Optional[float] = None) -> dict:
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
        target_foir=target_foir,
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
                "annual_interest_rate": {"type": "number", "description": "Annual interest rate as a percentage (e.g., 10.5 for 10.5%)"},
                "tenure_months": {"type": "integer", "description": "Loan tenure in months (e.g., 3 years -> 36)"},
                "target_foir": {"type": "number", "description": "Optional target Fixed Obligation to Income Ratio (FOIR) as a decimal (e.g., 40% -> 0.40). Use ONLY if the user explicitly specifies a FOIR override."}
            },
            "required": ["user_id", "annual_interest_rate", "tenure_months"]
        }
    }
}


# ---------------------------------------------------------------------------
# Tool: get_loan_schemes_tool
# ---------------------------------------------------------------------------

async def get_loan_schemes_tool(user_id: str, loan_type: str, loan_amount: float, tenure_months: int) -> dict:
    """Get ranked real-world loan scheme recommendations based on user eligibility."""
    summaries = await get_monthly_summaries(user_id)
    financials = _extract_user_financials(summaries)
    
    if financials["complete_month_count"] < 3:
        return {"insufficient_data": True, "reason": "Need at least 3 complete months of data for loan recommendations."}
        
    from app.db.mongo import get_database
    from app.agents.loan_based_recommendation_agent.loan_affordability import compute_emi
    db = get_database()
    cursor = db.loan_schemes.find({"loan_type": loan_type.lower()})
    schemes = await cursor.to_list(length=100)
    
    valid_schemes = []
    last_verified = "Unknown"
    for s in schemes:
        if s.get("min_income_monthly") is not None and financials["monthly_reliable_income"] < float(s["min_income_monthly"]):
            continue
        if s.get("loan_amount_min") is not None and loan_amount < float(s["loan_amount_min"]):
            continue
        if s.get("loan_amount_max") is not None and loan_amount > float(s["loan_amount_max"]):
            continue
        if s.get("tenure_min_months") is not None and tenure_months < int(s["tenure_min_months"]):
            continue
        if s.get("tenure_max_months") is not None and tenure_months > int(s["tenure_max_months"]):
            continue
            
        rate = s.get("interest_rate_min") or s.get("interest_rate_max") or 10.0
        emi = compute_emi(loan_amount, float(rate), tenure_months)
        
        if "last_verified_date" in s and s["last_verified_date"]:
            last_verified = s["last_verified_date"]
            
        valid_schemes.append({
            "institution": s.get("institution", "Unknown"),
            "product_name": s.get("product_name", "Unknown"),
            "interest_rate": float(rate),
            "interest_rate_min": s.get("interest_rate_min"),
            "interest_rate_max": s.get("interest_rate_max"),
            "rate_type": s.get("rate_type", "floating"),
            "processing_fee": s.get("processing_fee"),
            "min_credit_score": s.get("min_credit_score"),
            "min_income_monthly": s.get("min_income_monthly"),
            "prepayment_charges": s.get("prepayment_charges"),
            "source_url": s.get("source_url"),
            "last_verified_date": s.get("last_verified_date"),
            "emi": round(emi, 2),
            "total_cost": round(emi * tenure_months, 2),
            "special_features": s.get("special_features", [])
        })
        
    valid_schemes.sort(key=lambda x: x["total_cost"])
    top_schemes = valid_schemes[:5]
    
    disclaimer = f"Loan comparisons below are based on publicly available scheme data as of {last_verified} and are for informational purposes — always verify final rates and terms directly with the lender before applying."
    
    return {
        "recommended_schemes": top_schemes,
        "disclaimer": disclaimer
    }

GET_LOAN_SCHEMES_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_loan_schemes_tool",
        "description": "Get real bank/NBFC loan scheme recommendations tailored to the user's eligibility and requested loan amount/tenure. Call this AFTER checking FOIR/capacity if the loan is affordable.",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "loan_type": {"type": "string", "description": "Type of loan, e.g., 'personal', 'home', 'gold'"},
                "loan_amount": {"type": "number"},
                "tenure_months": {"type": "integer"}
            },
            "required": ["user_id", "loan_type", "loan_amount", "tenure_months"]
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
# Helper: Resolve relative month references
# ---------------------------------------------------------------------------

def _resolve_month(month_ref: Optional[str]) -> str:
    """Resolve a month reference to a YYYY-MM string.

    Supports:
      - None / "this month" / "current" → current month
      - "last month" / "previous" / "previous month" → previous month
      - "YYYY-MM" → passed through as-is
      - "N months ago" → N months back from today
    """
    today = date.today()
    current_month = today.strftime("%Y-%m")

    if month_ref is None:
        return current_month

    normalized = month_ref.strip().lower()

    if normalized in ("", "this month", "current", "current month"):
        return current_month

    if normalized in ("last month", "previous", "previous month", "last"):
        first_of_month = today.replace(day=1)
        prev = first_of_month - timedelta(days=1)
        return prev.strftime("%Y-%m")

    # "N months ago" pattern
    ago_match = re.match(r"(\d+)\s*months?\s*ago", normalized)
    if ago_match:
        n = int(ago_match.group(1))
        target = today
        for _ in range(n):
            target = target.replace(day=1) - timedelta(days=1)
        return target.strftime("%Y-%m")

    # YYYY-MM format — pass through
    if re.match(r"^\d{4}-\d{2}$", normalized):
        return normalized

    # Unrecognized — default to current month
    logger.warning("Unrecognized month reference '%s', defaulting to current month.", month_ref)
    return current_month


# ---------------------------------------------------------------------------
# Tool: get_spending_analysis
# ---------------------------------------------------------------------------

async def get_spending_analysis(
    user_id: str,
    month: Optional[str] = None,
    category: Optional[str] = None,
) -> dict:
    """Analyze spending patterns, detect overspending, and compare against
    the user's own historical baseline.

    Calls the deterministic spending analyzer in-process — the LLM must only
    synthesize the returned numbers, never recompute them.
    """
    target_month = _resolve_month(month)

    # Fetch all transactions for the user.
    all_txns = await get_user_transactions(user_id)
    if not all_txns:
        return {
            "insufficient_data": True,
            "reason": "No transactions found for this user.",
        }

    # Build monthly aggregation history for baselines.
    months_seen: set[str] = set()
    for txn in all_txns:
        d = txn.get("date", "")
        if isinstance(d, str) and len(d) >= 7:
            months_seen.add(d[:7])

    history = []
    for m in sorted(months_seen):
        if m >= target_month:
            continue
        history.append(aggregate_monthly(all_txns, m))

    # Fetch user budget caps.
    caps = await get_user_budget_caps(user_id)

    # Run analysis.
    payload = analyze_spending(
        user_id=user_id,
        transactions=all_txns,
        monthly_history=history,
        target_month=target_month,
        budget_caps=caps,
    )

    # Filter to a single category if requested.
    if category:
        cat_lower = category.lower()
        matched = [
            c for c in payload.get("categories", [])
            if c["category"].lower() == cat_lower
        ]
        if not matched:
            return {
                "insufficient_data": True,
                "reason": f"No spending data found for category '{category}' in {target_month}.",
                "month": target_month,
            }
        payload["categories"] = matched
        payload["summary"] = (
            f"Spending analysis for {category} in {target_month}: "
            + (
                f"flagged as {matched[0]['severity']} ({matched[0]['percent_change']}% above baseline)"
                if matched[0].get("flagged")
                else "within normal range"
            )
        )

    # Mark insufficient history on individual categories for LLM grounding.
    for cat_entry in payload.get("categories", []):
        if cat_entry.get("baseline_months_used", 0) < 2:
            cat_entry["insufficient_history"] = True

    # Add a no_flags marker for clear positive confirmation.
    flagged_cats = [c for c in payload.get("categories", []) if c.get("flagged")]
    payload["no_flags"] = len(flagged_cats) == 0

    return payload


GET_SPENDING_ANALYSIS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_spending_analysis",
        "description": (
            "Analyze the user's spending patterns, detect overspending, and compare "
            "against their historical baseline. Use for questions like: 'How did I spend "
            "this month?', 'Did I overspend anywhere?', 'Am I on budget for travel?', "
            "'Compare my spending to last month'. Returns flagged categories with "
            "severity levels and percent changes — synthesize these numbers, never "
            "recompute them."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "month": {
                    "type": "string",
                    "description": (
                        "Month to analyze. Supports YYYY-MM format, 'this month', "
                        "'last month', 'previous', or 'N months ago'. Defaults to current month."
                    ),
                },
                "category": {
                    "type": "string",
                    "description": (
                        "Optional: filter to a specific category (e.g., 'Food & Delivery', "
                        "'Transport', 'Shopping'). If omitted, returns all categories."
                    ),
                },
            },
            "required": ["user_id"],
        },
    },
}


# ---------------------------------------------------------------------------
# Tool: get_category_transactions
# ---------------------------------------------------------------------------

async def get_category_transactions(
    user_id: str,
    category: str,
    month: Optional[str] = None,
    limit: int = 20,
) -> dict:
    """Fetch individual transactions for a specific category and month.

    Use this ONLY for drill-down requests — when the user asks "why?",
    "show me the transactions", or "what drove the increase?" after a
    spending analysis.
    """
    target_month = _resolve_month(month)

    all_txns = await get_user_transactions(user_id)
    if not all_txns:
        return {
            "insufficient_data": True,
            "reason": "No transactions found for this user.",
        }

    # Filter by month and category.
    cat_lower = category.lower()
    matched = []
    for txn in all_txns:
        d = txn.get("date", "")
        cat = txn.get("category", "")
        if (
            isinstance(d, str)
            and len(d) >= 7
            and d[:7] == target_month
            and cat.lower() == cat_lower
        ):
            matched.append({
                "date": d,
                "description": txn.get("description", ""),
                "amount": float(txn.get("amount", 0)),
                "is_expense": txn.get("is_expense", True),
            })

        if len(matched) >= limit:
            break
            
    if not matched:
        return {
            "insufficient_data": True,
            "reason": f"No transactions found for '{category}' in {target_month}.",
            "month": target_month,
            "category": category,
        }

    # Sort by date descending, limit for context window.
    matched.sort(key=lambda t: t["date"], reverse=True)
    truncated = len(matched) > limit
    displayed = matched[:limit]

    total_spent = sum(
        t["amount"] for t in matched if t["is_expense"]
    ) - sum(
        t["amount"] for t in matched if not t["is_expense"]
    )

    return {
        "category": category,
        "month": target_month,
        "transaction_count": len(matched),
        "total_spent": round(total_spent, 2),
        "showing": len(displayed),
        "truncated": truncated,
        "transactions": displayed,
    }


GET_CATEGORY_TRANSACTIONS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_category_transactions",
        "description": (
            "Fetch individual transactions for a specific category and month. "
            "Use ONLY when the user asks for details, breakdown, or 'why' after "
            "a spending analysis — e.g., 'Why is my food spending high?', "
            "'Show me my shopping transactions', 'What did I spend on travel?'"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "category": {
                    "type": "string",
                    "description": "The transaction category to fetch (e.g., 'Food & Delivery', 'Shopping').",
                },
                "month": {
                    "type": "string",
                    "description": (
                        "Month in YYYY-MM format, 'this month', 'last month', etc. "
                        "Defaults to current month."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "description": "Max transactions to return (default 20).",
                },
            },
            "required": ["user_id", "category"],
        },
    },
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
    "get_loan_schemes_tool": get_loan_schemes_tool,
    "get_risk_profile": get_risk_profile,
    "get_spending_analysis": get_spending_analysis,
    "get_category_transactions": get_category_transactions,
}

# The LLM-facing schemas (with user_id stripped out)
TOOL_SCHEMAS = [
    strip_user_id_from_schema(GET_MONTHLY_SUMMARY_SCHEMA),
    strip_user_id_from_schema(GET_CATEGORY_TREND_SCHEMA),
    strip_user_id_from_schema(ASSESS_LOAN_AFFORDABILITY_SCHEMA),
    strip_user_id_from_schema(GET_MAX_SAFE_LOAN_SCHEMA),
    strip_user_id_from_schema(GET_LOAN_SCHEMES_SCHEMA),
    strip_user_id_from_schema(GET_RISK_PROFILE_SCHEMA),
    strip_user_id_from_schema(GET_SPENDING_ANALYSIS_SCHEMA),
    strip_user_id_from_schema(GET_CATEGORY_TRANSACTIONS_SCHEMA),
]


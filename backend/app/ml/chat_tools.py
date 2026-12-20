from datetime import datetime, date, timedelta
import logging
from typing import Optional, Dict, Any, List
import inspect
import re

from app.db.monthly_summaries_repository import get_loan_monthly_summaries, get_monthly_summaries
from app.db.transactions_repository import get_user_transactions
from app.db.risk_profile_repository import get_current_risk_profile
from app.db.spending_analysis_repository import get_user_budget_caps
from app.ml.income_detection import build_monthly_report
from app.ml.risk_framing import get_loan_verdict_framing
from app.ml.spending_analyzer import aggregate_monthly, analyze_spending, group_transactions_by_month
from app.agents.loan_based_recommendation_agent.loan_affordability import (
    assess_loan_affordability,
    max_safe_loan_amount
)
from app.agents.loan_based_recommendation_agent.loan_recommendation import _extract_user_financials

logger = logging.getLogger(__name__)


async def register_loan(user_id: str, conversation_id: str | None = None, **terms) -> dict:
    """Internal confirmation flow. Keep writes out of the LLM tool registry."""
    from bson import ObjectId
    from pydantic import ValidationError
    from app.db.mongo import get_database
    from app.services.loan_repayments import LoanCreate, create_tracked_loan

    try:
        data = LoanCreate.model_validate(terms)
    except ValidationError as exc:
        missing = [e["loc"][0] for e in exc.errors() if e["type"] == "missing"]
        if missing:
            return {"status": "missing_fields", "missing": missing}
        return {"status": "invalid_parameters"}
    if not conversation_id:
        return {"status": "conversation_required"}

    conversations = get_database().chat_conversations
    owner = {"_id": conversation_id, "user_id": ObjectId(user_id)}
    action = {"tool": "register_loan", "params": data.model_dump(mode="json")}
    # Only a repeat of the same terms in this owner's conversation can
    # consume the pending action. Concurrent confirmations cannot reuse it.
    result = await conversations.update_one(
        {**owner, "pending_action": action}, {"$unset": {"pending_action": ""}}
    )
    if not result.matched_count:
        pending = await conversations.update_one(owner, {"$set": {"pending_action": action}})
        return {"status": "pending_confirmation" if pending.matched_count else "conversation_not_found"}
    created = await create_tracked_loan(user_id, data)
    return {"status": "success", "loan_id": created["loan"]["loan_id"]}


async def get_loan_status(user_id: str, loan_identifier: str) -> dict:
    from app.db.mongo import get_database
    from app.ml.loan_tracking import get_loan_progress_summary

    loans = await get_database().user_loans.find(
        {"user_id": user_id, "$or": [{"loan_id": loan_identifier}, {"bank_name": loan_identifier}]},
        {"_id": 0},
    ).to_list(length=None)
    if not loans:
        return {"insufficient_data": True}
    if len(loans) > 1:
        return {"status": "disambiguation_required", "matches": loans}
    return {"loan": loans[0], "progress": await get_loan_progress_summary(loans[0]["loan_id"], user_id)}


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
    summaries = await get_loan_monthly_summaries(user_id)
    financials = _extract_user_financials(summaries)
    
    if financials["complete_month_count"] < 3: # MIN_COMPLETE_MONTHS
        return {
            "insufficient_data": True, 
            "reason": f"Need at least 3 usable complete months within the last six completed calendar months for an affordability assessment. Found {financials['complete_month_count']}."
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
    risk_ctx = None
    try:
        from app.ml.risk_framing import RiskContext
        profile = await get_current_risk_profile(user_id)
        risk_ctx = RiskContext.from_profile_doc(profile)
    except Exception:
        logger.debug("Could not fetch risk profile for chat framing; using default")
    result["framing"] = get_loan_verdict_framing(result["verdict"], risk_ctx)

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
    summaries = await get_loan_monthly_summaries(user_id)
    financials = _extract_user_financials(summaries)
    
    if financials["complete_month_count"] < 3: # MIN_COMPLETE_MONTHS
        return {
            "insufficient_data": True, 
            "reason": f"Need at least 3 usable complete months within the last six completed calendar months for borrowing capacity estimates. Found {financials['complete_month_count']}."
        }
        
    if financials["monthly_reliable_income"] <= 0:
        return {
            "insufficient_data": True,
            "reason": "No confirmed salary or recurring income was found in the recent complete months.",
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
    """Enforce affordability in code, independent of the model's tool ordering."""
    from app.agents.loan_based_recommendation_agent.loan_recommendation import _get_affordable_scheme_result
    from app.agents.loan_based_recommendation_agent.scheme_eligibility import scheme_disclaimer
    result, _ = await _get_affordable_scheme_result(user_id, loan_type, loan_amount, tenure_months)
    available = result["available_schemes"]
    return {"recommended_schemes": result["schemes"][:5], "available_schemes": available,
            "loan_amount": loan_amount if available else None, "tenure_months": tenure_months if available else None,
            "verdict": result["verdict"],
            "reason": result["message"], "insufficient_data": result["verdict"] == "insufficient_data",
            "disclaimer": scheme_disclaimer(available)}

GET_LOAN_SCHEMES_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_loan_schemes_tool",
        "description": "Compare published loans for the requested amount and tenure. Only recommended_schemes passed the affordability check. Keep published offers visible and use the tool verdict and reason for the affordability outcome.",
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

    from app.ml.risk_framing import RiskContext
    ctx = RiskContext.from_profile_doc(profile)

    return {
        "final_category": profile.get("final_category"),
        "final_score": profile.get("final_risk_score"),
        "tolerance_category": profile.get("tolerance_category"),
        "tolerance_score": profile.get("tolerance_score"),
        "capacity_category": profile.get("capacity_category"),
        "capacity_score": profile.get("capacity_score"),
        "confidence": profile.get("confidence", "medium"),
        "binding_constraint": profile.get("binding_constraint", "none"),
        "factor_breakdown": profile.get("factor_breakdown", {}),
        "mismatch": profile.get("mismatch", False),
        "used_tolerance_only": profile.get("used_tolerance_only", False),
        "next_reassessment_due": next_due_str,
        "emergency_fund_priority": (ctx.buffer_months is not None and ctx.buffer_months < 3.0),
        "high_debt_burden": (ctx.debt_ratio is not None and ctx.debt_ratio >= 0.40),
        "goals": ctx.to_sanitized_prompt_dict().get("goals_summary", []),
        "guidance": profile.get("guidance") or {},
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
# Helper: Resolve relative month references (data-aware)
# ---------------------------------------------------------------------------

def _resolve_month(
    month_ref: Optional[str],
    latest_data_month: Optional[str] = None,
) -> str:
    """Resolve a month reference to a YYYY-MM string.

    When *latest_data_month* is provided, relative phrases like
    ``"right now"``, ``"this month"``, and ``None`` resolve against the
    latest month that has transaction data — not the system clock.

    Supports:
      - None / "this month" / "right now" → latest data month (or today)
      - "last month" / "previous" → month before latest data month
      - "YYYY-MM" → passed through as-is
      - "N months ago" → N months back from latest data month
      - Named months ("June") → resolved via intent_router
    """
    from app.ml.intent_router import resolve_month_name

    if month_ref is None:
        if latest_data_month:
            return latest_data_month
        return date.today().strftime("%Y-%m")

    # Delegate to the data-aware resolver
    resolved = resolve_month_name(month_ref, latest_data_month)
    if resolved:
        return resolved

    # Unrecognized — default to latest data month or current month
    logger.warning(
        "Unrecognized month reference '%s', defaulting to latest data month.",
        month_ref,
    )
    return latest_data_month or date.today().strftime("%Y-%m")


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
    by_month = group_transactions_by_month(all_txns)

    history = []
    for m in sorted(by_month):
        if m >= target_month:
            continue
        history.append(aggregate_monthly(by_month[m], m))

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
# Tool: compare_months_spending
# ---------------------------------------------------------------------------

async def compare_months_spending(
    user_id: str,
    month_a: str,
    month_b: str,
) -> dict:
    """Compare spending between two months with per-category deltas.

    Returns totals for both months, overall difference, and the top
    categories that moved the most.
    """
    from app.ml.intent_router import get_latest_data_month, format_month_label

    all_txns = await get_user_transactions(user_id)
    if not all_txns:
        return {"insufficient_data": True, "reason": "No transactions found."}

    latest = get_latest_data_month(all_txns)
    resolved_a = _resolve_month(month_a, latest)
    resolved_b = _resolve_month(month_b, latest)

    agg_a = aggregate_monthly(all_txns, resolved_a)
    agg_b = aggregate_monthly(all_txns, resolved_b)

    cats_a = agg_a.get("categories", {})
    cats_b = agg_b.get("categories", {})

    # Check for empty months
    if not cats_a and not cats_b:
        return {
            "insufficient_data": True,
            "reason": f"No transactions found for either {resolved_a} or {resolved_b}.",
            "latest_data_month": latest,
        }
    if not cats_a:
        return {
            "insufficient_data": True,
            "reason": f"No transactions found for {format_month_label(resolved_a)}. Latest data is {format_month_label(latest)}.",
            "latest_data_month": latest,
        }
    if not cats_b:
        return {
            "insufficient_data": True,
            "reason": f"No transactions found for {format_month_label(resolved_b)}. Latest data is {format_month_label(latest)}.",
            "latest_data_month": latest,
        }

    total_a = sum(c["total_spent"] for c in cats_a.values())
    total_b = sum(c["total_spent"] for c in cats_b.values())
    overall_diff = round(total_b - total_a, 2)
    overall_pct = round((overall_diff / total_a * 100), 1) if total_a > 0 else 0.0

    all_categories = sorted(set(list(cats_a.keys()) + list(cats_b.keys())))
    category_deltas = []
    for cat in all_categories:
        spent_a = cats_a.get(cat, {}).get("total_spent", 0.0)
        spent_b = cats_b.get(cat, {}).get("total_spent", 0.0)
        diff = round(spent_b - spent_a, 2)
        pct = round((diff / spent_a * 100), 1) if spent_a > 0 else (100.0 if spent_b > 0 else 0.0)
        category_deltas.append({
            "category": cat,
            f"spent_{resolved_a}": round(spent_a, 2),
            f"spent_{resolved_b}": round(spent_b, 2),
            "difference": diff,
            "percent_change": pct,
        })

    # Sort by absolute difference descending
    category_deltas.sort(key=lambda x: abs(x["difference"]), reverse=True)

    return {
        "month_a": resolved_a,
        "month_b": resolved_b,
        "total_a": round(total_a, 2),
        "total_b": round(total_b, 2),
        "overall_difference": overall_diff,
        "overall_percent_change": overall_pct,
        "top_movers": category_deltas[:5],
        "all_categories": category_deltas,
    }


COMPARE_MONTHS_SPENDING_SCHEMA = {
    "type": "function",
    "function": {
        "name": "compare_months_spending",
        "description": (
            "Compare spending between two months. Returns totals for both "
            "months, overall difference, and the top categories that changed "
            "the most. Use for 'how does X compare to Y' or 'X vs Y' queries."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "month_a": {
                    "type": "string",
                    "description": "First month (earlier) in YYYY-MM format.",
                },
                "month_b": {
                    "type": "string",
                    "description": "Second month (later) in YYYY-MM format.",
                },
            },
            "required": ["user_id", "month_a", "month_b"],
        },
    },
}


# ---------------------------------------------------------------------------
# Tool: average_monthly_spending
# ---------------------------------------------------------------------------

async def average_monthly_spending(
    user_id: str,
    months: Optional[List[str]] = None,
) -> dict:
    """Compute average monthly spending across multiple months.

    Returns per-month totals, per-category averages, and the overall
    monthly average.
    """
    from app.ml.intent_router import get_latest_data_month, format_month_label

    all_txns = await get_user_transactions(user_id)
    if not all_txns:
        return {"insufficient_data": True, "reason": "No transactions found."}

    latest = get_latest_data_month(all_txns)

    if not months:
        # Default to last 3 months from latest data
        if not latest:
            return {"insufficient_data": True, "reason": "No transaction data available."}
        resolved_months = []
        cursor = latest
        for _ in range(3):
            resolved_months.append(cursor)
            y, m = int(cursor[:4]), int(cursor[5:7])
            m -= 1
            if m == 0:
                m = 12
                y -= 1
            cursor = f"{y}-{m:02d}"
        resolved_months.reverse()
    else:
        resolved_months = [_resolve_month(m, latest) for m in months]

    per_month = []
    cat_totals: Dict[str, float] = {}
    cat_counts: Dict[str, int] = {}
    months_with_data = []

    by_month = group_transactions_by_month(all_txns)
    for m in resolved_months:
        agg = aggregate_monthly(by_month.get(m, []), m)
        cats = agg.get("categories", {})
        month_total = sum(c["total_spent"] for c in cats.values())

        if not cats:
            per_month.append({
                "month": m,
                "total_spent": 0.0,
                "has_data": False,
            })
            continue

        months_with_data.append(m)
        per_month.append({
            "month": m,
            "total_spent": round(month_total, 2),
            "has_data": True,
            "category_count": len(cats),
        })

        for cat, data in cats.items():
            cat_totals[cat] = cat_totals.get(cat, 0.0) + data["total_spent"]
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

    if not months_with_data:
        return {
            "insufficient_data": True,
            "reason": f"No transactions found for any of the requested months: {', '.join(resolved_months)}.",
            "latest_data_month": latest,
        }

    grand_total = sum(p["total_spent"] for p in per_month)
    avg_monthly = round(grand_total / len(months_with_data), 2)

    cat_averages = []
    for cat in sorted(cat_totals.keys()):
        cat_averages.append({
            "category": cat,
            "total_across_months": round(cat_totals[cat], 2),
            "average": round(cat_totals[cat] / cat_counts[cat], 2),
            "months_present": cat_counts[cat],
        })
    cat_averages.sort(key=lambda x: x["total_across_months"], reverse=True)

    return {
        "months_requested": resolved_months,
        "months_with_data": months_with_data,
        "per_month": per_month,
        "average_monthly_total": avg_monthly,
        "grand_total": round(grand_total, 2),
        "category_averages": cat_averages[:10],
    }


AVERAGE_MONTHLY_SPENDING_SCHEMA = {
    "type": "function",
    "function": {
        "name": "average_monthly_spending",
        "description": (
            "Compute average monthly spending across multiple months. Returns "
            "per-month totals, category-level averages, and the overall monthly "
            "average. Use for 'average spend across X months' queries."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "months": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "List of months in YYYY-MM format. "
                        "If omitted, defaults to the latest 3 months with data."
                    ),
                },
            },
            "required": ["user_id"],
        },
    },
}


# ---------------------------------------------------------------------------
# Tool: get_top_category_transactions
# ---------------------------------------------------------------------------

async def get_top_category_transactions(
    user_id: str,
    month: Optional[str] = None,
    limit: int = 10,
) -> dict:
    """Find the top spending category for a month and return its transactions.

    Eliminates the fragile two-hop LLM chain (spending_analysis → find top
    category → category_transactions) by doing both steps deterministically.
    """
    from app.ml.intent_router import get_latest_data_month, format_month_label

    all_txns = await get_user_transactions(user_id)
    if not all_txns:
        return {"insufficient_data": True, "reason": "No transactions found."}

    latest = get_latest_data_month(all_txns)
    target_month = _resolve_month(month, latest)

    agg = aggregate_monthly(all_txns, target_month)
    cats = agg.get("categories", {})

    if not cats:
        return {
            "insufficient_data": True,
            "reason": f"No transactions found for {format_month_label(target_month)}.",
            "latest_data_month": latest,
            "month": target_month,
        }

    # Find top spending category
    top_cat = max(cats.keys(), key=lambda c: cats[c]["total_spent"])
    top_spent = cats[top_cat]["total_spent"]
    if top_spent <= 0:
        return {
            "insufficient_data": True,
            "reason": f"No categories had positive net spending in {format_month_label(target_month)}.",
        }

    # Fetch individual transactions for that category
    cat_lower = top_cat.lower()
    matched = []
    for txn in all_txns:
        d = txn.get("date", "")
        cat = txn.get("category", "")
        if (
            isinstance(d, str)
            and len(d) >= 7
            and d[:7] == target_month
            and cat.lower() == cat_lower
            and not txn.get("is_internal_transfer")
            and not (txn.get("needs_review") and txn.get("is_expense") is False)
        ):
            matched.append({
                "date": d,
                "description": txn.get("description") or "",
                "amount": abs(float(txn.get("amount", 0))),
                "is_expense": txn.get("is_expense", True),
            })

    # Sort by amount descending
    matched.sort(key=lambda t: t["amount"], reverse=True)
    truncated = len(matched) > limit
    displayed = matched[:limit]

    return {
        "month": target_month,
        "top_category": top_cat,
        "top_category_total": round(top_spent, 2),
        "transaction_count": len(matched),
        "showing": len(displayed),
        "truncated": truncated,
        "transactions": displayed,
    }


GET_TOP_CATEGORY_TRANSACTIONS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_top_category_transactions",
        "description": (
            "Find the highest-spending category for a given month and return "
            "its individual transactions sorted by amount. Use when the user "
            "asks for transactions behind their top spending category."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "month": {
                    "type": "string",
                    "description": "Month in YYYY-MM format. Defaults to latest data month.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Max transactions to return (default 10).",
                },
            },
            "required": ["user_id"],
        },
    },
}


# ---------------------------------------------------------------------------
# Tool: get_investment_recommendations
# ---------------------------------------------------------------------------

async def get_investment_recommendations(
    user_id: str, symbols: Optional[List[str]] = None, query: Optional[str] = None,
    sector: Optional[str] = None, asset_class: Optional[str] = None,
    risk_level: Optional[str] = None, limit: int = 5,
) -> dict:
    """Narrow the shared risk-aware recommendation result to the user's request."""
    from pydantic import ValidationError
    from app.services.investment_chat import InvestmentFilters, build_investment_tool_result
    try:
        filters = InvestmentFilters(symbols=symbols, query=query, sector=sector,
                                    asset_class=asset_class, risk_level=risk_level, limit=limit)
    except ValidationError:
        return {"recommendation_status": "invalid_request", "reason": "Use up to 10 ticker symbols, a supported asset class, and a result limit from 1 to 10."}
    try:
        from app.agents.investment_agent import run_investment_agent
        result = await run_investment_agent(user_id)
        return build_investment_tool_result(result, filters)
    except Exception:
        logger.exception("Investment recommendations unavailable")
        return {"recommendation_status": "unavailable", "insufficient_data": True,
                "reason": "I couldn't verify your risk profile and current market data. Please try again shortly."}

GET_INVESTMENT_RECOMMENDATIONS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_investment_recommendations",
        "description": (
            "Fetch personalized investment strategy, target asset allocation, "
            "and ranked stock recommendations based on the user's risk profile, "
            "financial surplus, and current market conditions. "
            "Use when the user asks about investments, portfolio allocation, "
            "stocks to invest in, or how to invest their surplus."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "symbols": {"type": "array", "items": {"type": "string"}, "maxItems": 10,
                            "description": "Only tickers explicitly requested by the user, e.g. TCS.NS. Never invent symbols."},
                "query": {"type": "string", "maxLength": 100,
                          "description": "Company name or ticker text to search, e.g. Tata Motors. Omit for general picks."},
                "sector": {"type": "string", "maxLength": 80,
                           "description": "Requested sector, e.g. Information Technology or Financial Services."},
                "asset_class": {"type": "string", "enum": ["Large-Cap Equity", "Mid/Small-Cap Equity", "Debt/Fixed Income", "Gold/Commodity"]},
                "risk_level": {"type": "string", "enum": ["low", "moderate", "high", "very_high"],
                               "description": "Requested instrument risk level; never overrides profile suitability."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 10,
                          "description": "Number of requested results; defaults to 5."},
            },
            "required": ["user_id"],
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
    "compare_months_spending": compare_months_spending,
    "average_monthly_spending": average_monthly_spending,
    "get_top_category_transactions": get_top_category_transactions,
    "get_investment_recommendations": get_investment_recommendations,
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
    strip_user_id_from_schema(COMPARE_MONTHS_SPENDING_SCHEMA),
    strip_user_id_from_schema(AVERAGE_MONTHLY_SPENDING_SCHEMA),
    strip_user_id_from_schema(GET_TOP_CATEGORY_TRANSACTIONS_SCHEMA),
    strip_user_id_from_schema(GET_INVESTMENT_RECOMMENDATIONS_SCHEMA),
]

"""
Spending Analytics API Endpoints.

  GET  /analytics/spending-summary          — Compute/fetch spending analysis for a month
  GET  /analytics/spending-summary/history  — Recent months of analysis results
  PUT  /analytics/budget-cap                — Set per-category budget cap
  GET  /analytics/budget-caps               — List all budget caps
  DELETE /analytics/budget-cap              — Remove a budget cap
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.core.security import get_current_user
from app.models.user import UserOut
from app.db.transactions_repository import get_user_transactions
from app.db.spending_analysis_repository import (
    get_spending_analysis,
    get_spending_analysis_history,
    upsert_spending_analysis,
    get_user_budget_caps,
    set_user_budget_cap,
    delete_user_budget_cap,
)
from app.ml.spending_analyzer import (
    aggregate_monthly,
    analyze_spending,
    SpendingAnalyzerConfig,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ── Pydantic Models ──────────────────────────────────────────────────────────

class CategoryAnalysis(BaseModel):
    category: str
    total_spent: float
    transaction_count: int
    avg_transaction_size: float
    baseline_avg: float
    baseline_std: float
    baseline_months_used: int
    percent_change: float
    flagged: bool
    severity: Optional[str] = None
    reason: str
    rule_used: str
    budget_cap: Optional[float] = None
    excluded_amount: Optional[float] = None
    effective_spent: Optional[float] = None


class SpendingSummaryResponse(BaseModel):
    user_id: str
    month: str
    is_partial: bool
    categories: List[CategoryAnalysis]
    summary: str


class SpendingHistoryResponse(BaseModel):
    summaries: List[SpendingSummaryResponse]


class BudgetCapRequest(BaseModel):
    category: str = Field(..., description="Category name, e.g. 'Food & Delivery'")
    amount: float = Field(..., gt=0, description="Budget cap in INR")


class BudgetCapOut(BaseModel):
    category: str
    amount: float


class BudgetCapsResponse(BaseModel):
    caps: List[BudgetCapOut]


class BudgetCapDeleteRequest(BaseModel):
    category: str = Field(..., description="Category name to remove cap for")


class SankeyNode(BaseModel):
    id: str

class SankeyLink(BaseModel):
    source: str
    target: str
    value: float

class SankeyResponse(BaseModel):
    nodes: List[SankeyNode]
    links: List[SankeyLink]


# ── Helper: Build monthly history ────────────────────────────────────────────

def _build_monthly_history(
    all_transactions: list[dict],
    target_month: str,
) -> list[dict]:
    """Build monthly aggregation history from all user transactions.

    Aggregates each month's transactions BEFORE the target month, used
    as baseline input for the analyzer.
    """
    # Collect all distinct months from transaction dates.
    months: set[str] = set()
    for txn in all_transactions:
        date_str = txn.get("date", "")
        if isinstance(date_str, str) and len(date_str) >= 7:
            months.add(date_str[:7])

    # Aggregate each month.
    history = []
    for month in sorted(months):
        if month >= target_month:
            continue
        agg = aggregate_monthly(all_transactions, month)
        history.append(agg)

    return history


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get(
    "/spending-summary",
    response_model=SpendingSummaryResponse,
    summary="Get spending analysis for a specific month",
)
async def get_spending_summary(
    month: Optional[str] = Query(
        None,
        description="Month to analyze in YYYY-MM format. Defaults to current month.",
        pattern=r"^\d{4}-\d{2}$",
    ),
    force_recompute: bool = Query(
        False,
        description="Force recomputation even if a cached result exists.",
    ),
    current_user: UserOut = Depends(get_current_user),
) -> SpendingSummaryResponse:
    """Compute or retrieve a spending analysis for the authenticated user.

    If a cached result exists and ``force_recompute`` is False, returns
    the cached version.  Otherwise, fetches all transactions, computes
    baselines, detects overspending, and caches the result.
    """
    from datetime import date as _date
    if month is None:
        month = _date.today().strftime("%Y-%m")

    user_id = str(current_user.id)

    # Check cache (unless forced recompute).
    if not force_recompute:
        cached = await get_spending_analysis(user_id, month)
        if cached is not None:
            return SpendingSummaryResponse(**cached)

    # Fetch all user transactions.
    all_txns = await get_user_transactions(user_id)

    if not all_txns:
        # Return empty result for users with no transactions.
        payload = {
            "user_id": user_id,
            "month": month,
            "is_partial": True,
            "categories": [],
            "summary": "No transactions found for analysis.",
        }
        return SpendingSummaryResponse(**payload)

    # Build monthly history for baselines.
    history = _build_monthly_history(all_txns, month)

    # Fetch user budget caps.
    caps = await get_user_budget_caps(user_id)

    # Run analysis.
    payload = analyze_spending(
        user_id=user_id,
        transactions=all_txns,
        monthly_history=history,
        target_month=month,
        budget_caps=caps,
    )

    # Cache result.
    await upsert_spending_analysis(user_id, month, payload)

    return SpendingSummaryResponse(**payload)


@router.get(
    "/spending-summary/history",
    response_model=SpendingHistoryResponse,
    summary="Get recent months of spending analysis history",
)
async def get_spending_history(
    months: int = Query(6, ge=1, le=24, description="Number of months to return"),
    current_user: UserOut = Depends(get_current_user),
) -> SpendingHistoryResponse:
    """Return the most recent cached spending analyses for trend display."""
    user_id = str(current_user.id)
    docs = await get_spending_analysis_history(user_id, limit=months)

    summaries = []
    for doc in docs:
        try:
            summaries.append(SpendingSummaryResponse(**doc))
        except Exception:
            continue  # Skip malformed cached documents

    return SpendingHistoryResponse(summaries=summaries)


@router.put(
    "/budget-cap",
    response_model=BudgetCapOut,
    summary="Set or update a per-category budget cap",
)
async def put_budget_cap(
    body: BudgetCapRequest,
    current_user: UserOut = Depends(get_current_user),
) -> BudgetCapOut:
    """Set a budget cap for a specific spending category.

    If a cap already exists for this category, it is updated.
    """
    user_id = str(current_user.id)
    await set_user_budget_cap(user_id, body.category, body.amount)
    return BudgetCapOut(category=body.category, amount=body.amount)


@router.get(
    "/budget-caps",
    response_model=BudgetCapsResponse,
    summary="List all budget caps for the current user",
)
async def get_budget_caps(
    current_user: UserOut = Depends(get_current_user),
) -> BudgetCapsResponse:
    """Return all per-category budget caps set by the current user."""
    user_id = str(current_user.id)
    caps = await get_user_budget_caps(user_id)
    return BudgetCapsResponse(
        caps=[BudgetCapOut(category=cat, amount=amt) for cat, amt in caps.items()],
    )


@router.delete(
    "/budget-cap",
    summary="Remove a budget cap for a category",
)
async def remove_budget_cap(
    body: BudgetCapDeleteRequest,
    current_user: UserOut = Depends(get_current_user),
) -> dict:
    """Delete a per-category budget cap."""
    user_id = str(current_user.id)
    deleted = await delete_user_budget_cap(user_id, body.category)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No budget cap found for category '{body.category}'",
        )
    return {"detail": f"Budget cap for '{body.category}' removed"}
@router.get(
    "/sankey",
    response_model=SankeyResponse,
    summary="Get Sankey cashflow data for a specific month",
)
async def get_sankey(
    month: Optional[str] = Query(
        None,
        description="Month to analyze in YYYY-MM format. Defaults to current month.",
        pattern=r"^\d{4}-\d{2}$",
    ),
    current_user: UserOut = Depends(get_current_user),
) -> SankeyResponse:
    from datetime import date as _date
    from app.db.transactions_repository import get_sankey_data
    
    if month is None:
        month = _date.today().strftime("%Y-%m")

    user_id = str(current_user.id)
    raw_data = await get_sankey_data(user_id, month)
    
    total_income = 0.0
    total_expense = 0.0
    
    nodes_set = set()
    links = []
    
    # We will aggregate all income into "Total Income" node, or individual source nodes?
    # The prompt says: "Income sources (from transaction income tags ...) become source nodes."
    # So each income category becomes a source node, and links directly to expenses? 
    # Sankey normally flows: Source -> Total Income -> Expenses -> Surplus
    # Let's link Income Sources -> "Income Pool". Then "Income Pool" -> Expense Categories.
    # Actually, the prompt says:
    # "Income sources become source nodes. Spending categories become intermediate nodes.
    # Whatever is left over becomes a link into a Surplus/Deficit terminal node."
    
    # To keep it simple: 
    # Source Node for all Income: we can just use the income categories, but if we link them 
    # directly to expenses, we don't know which income pays for which expense. 
    # Usually, we route all income to a central node, e.g. "Budget" or "Available Funds", 
    # then from "Available Funds" to Expenses.
    # Or, the user just wants: "Salary" -> "Rent". But wait, "Salary" to "Rent" means we assume 
    # Salary pays for Rent. If there are multiple incomes, it's complex.
    # Let's route all income to a central "Income" node, then from "Income" to all expenses.
    # Then "Income" -> "Surplus".
    
    income_categories = []
    expense_categories = []
    
    for row in raw_data["data"]:
        cat = row["_id"]["category"]
        is_expense = row["_id"]["is_expense"]
        total = float(row["total"])
        
        if total <= 0:
            continue
            
        if not is_expense:
            total_income += total
            income_categories.append((cat, total))
        else:
            total_expense += total
            expense_categories.append((cat, total))
            
    nodes_set.add("Available Funds")
    
    for cat, total in income_categories:
        nodes_set.add(cat)
        links.append(SankeyLink(source=cat, target="Available Funds", value=total))
        
    for cat, total in expense_categories:
        nodes_set.add(cat)
        links.append(SankeyLink(source="Available Funds", target=cat, value=total))
        
    surplus = total_income - total_expense
    if surplus > 0:
        nodes_set.add("Surplus")
        links.append(SankeyLink(source="Available Funds", target="Surplus", value=surplus))
    elif surplus < 0:
        nodes_set.add("Deficit")
        # Deficit means expenses exceeded income. So funds came from Deficit to Available Funds?
        # Or Available Funds -> Deficit? Usually, we link "Deficit" -> "Available Funds" to balance.
        links.append(SankeyLink(source="Deficit", target="Available Funds", value=abs(surplus)))
        
    return SankeyResponse(
        nodes=[SankeyNode(id=n) for n in nodes_set],
        links=links
    )


from typing import Union, Optional

class RunwayResponse(BaseModel):
    monthly_burn_rate: float
    cash_reserves: Optional[float] = None
    runway_months: Union[float, str, None] = None

@router.get(
    '/runway',
    response_model=RunwayResponse,
    summary='Calculate cash runway based on burn rate and reserves',
)
async def get_runway(
    n_months: int = Query(3, ge=1, le=12, description='Number of months to average for burn rate'),
    current_user: UserOut = Depends(get_current_user),
):
    from app.db.mongo import get_database
    from bson import ObjectId
    db = get_database()
    
    cursor = db.monthly_summaries.find(
        {'user_id': ObjectId(current_user.id), 'is_partial_month': False}
    ).sort('month', -1).limit(n_months)
    summaries = await cursor.to_list(length=n_months)
    
    if not summaries:
        cursor = db.monthly_summaries.find(
            {'user_id': ObjectId(current_user.id)}
        ).sort('month', -1).limit(n_months)
        summaries = await cursor.to_list(length=n_months)
        
    total_net_outflow = 0.0
    for s in summaries:
        spend = s.get('net', 0.0) + s.get('total_savings', 0.0)
        income = s.get('total_income', 0.0)
        total_net_outflow += (spend - income)
        
    monthly_burn_rate = (total_net_outflow / len(summaries)) if summaries else 0.0
    
    cash_reserves = None
    if getattr(current_user, 'current_balance_override', None) is not None:
        cash_reserves = current_user.current_balance_override
    else:
        latest_stmt = await db.statements.find_one(
            {'user_id': ObjectId(current_user.id), 'closing_balance': {'$ne': None}},
            sort=[('created_at', -1)]
        )
        if latest_stmt and latest_stmt.get('closing_balance') is not None:
            cash_reserves = latest_stmt['closing_balance']
            
    if monthly_burn_rate > 0 and cash_reserves is not None:
        runway_months = round(cash_reserves / monthly_burn_rate, 1)
    elif monthly_burn_rate <= 0:
        runway_months = 'stable'
    else:
        runway_months = None
        
    return {
        'monthly_burn_rate': round(monthly_burn_rate, 2),
        'cash_reserves': round(cash_reserves, 2) if cash_reserves is not None else None,
        'runway_months': runway_months
    }


class SpendTypeBreakdown(BaseModel):
    discretionary: float
    non_discretionary: float
    total: float

@router.get(
    '/spend-type-breakdown',
    response_model=SpendTypeBreakdown,
    summary='Get discretionary vs non-discretionary spend for a month',
)
async def get_spend_type_breakdown(
    month: Optional[str] = Query(None, pattern=r'^\d{4}-\d{2}$'),
    current_user: UserOut = Depends(get_current_user),
):
    from app.db.transactions_repository import get_user_transactions
    from datetime import date as _date
    if month is None:
        month = _date.today().strftime('%Y-%m')
    all_txns = await get_user_transactions(str(current_user.id))
    month_txns = [t for t in all_txns if t.get('date', '').startswith(month) and t.get('is_expense', True)]
    disc = 0.0
    non_disc = 0.0
    for t in month_txns:
        st = t.get('spend_type', '')
        amt = abs(t.get('amount', 0.0))
        if st == 'discretionary':
            disc += amt
        elif st == 'non_discretionary':
            non_disc += amt
    return {'discretionary': disc, 'non_discretionary': non_disc, 'total': disc + non_disc}

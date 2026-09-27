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

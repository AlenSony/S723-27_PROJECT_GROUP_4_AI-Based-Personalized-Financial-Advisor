"""
Dashboard v2 API Routes:
  - GET /api/v1/dashboard/summary?month=YYYY-MM
  - GET /api/v1/dashboard/cashflow?month=YYYY-MM
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import get_current_risk_profile
from app.services.spending_analysis_service import get_or_compute_spending_analysis
from app.db.transactions_repository import get_user_transactions, get_month_transactions
from app.db.transaction_read_scope import transaction_read_scope
from app.models.user import UserOut
from app.schemas.dashboard import (
    DashboardCashflowResponse,
    DashboardSummaryResponse,
)
from app.services.dashboard_service import (
    calculate_alerts,
    calculate_cashflow_sankey,
    calculate_category_vs_average,
    calculate_debt_load,
    calculate_emergency_fund,
    calculate_monthly_snapshot,
    calculate_risk_summary,
    calculate_safe_to_spend,
    calculate_savings_opportunities,
    calculate_trend,
    calculate_upcoming_payments,
    to_decimal,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard-v2"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    month: Optional[str] = Query(
        None,
        description="Target statement month in YYYY-MM format. Defaults to current month.",
        pattern=r"^\d{4}-\d{2}$",
    ),
    current_user: UserOut = Depends(get_current_user),
) -> DashboardSummaryResponse:
    with transaction_read_scope():
        return await _get_dashboard_summary(month, current_user)


async def _get_dashboard_summary(month, current_user) -> DashboardSummaryResponse:
    """Fetch 10 decision-focused dashboard widgets for the target month."""
    if month is None:
        month = date.today().strftime("%Y-%m")

    user_id_str = str(current_user.id)
    user_obj_id = ObjectId(user_id_str)
    db = get_database()

    # 1. Concurrently fetch all necessary data sources
    summaries_future = get_monthly_summaries(user_obj_id)
    # The analysis must capture its cache revision before loading the shared
    # snapshot. Otherwise an upload between those reads could cache old inputs
    # under a new revision.
    async def analysis_and_transactions():
        analysis = await get_or_compute_spending_analysis(user_id_str, month)
        return analysis, await get_user_transactions(user_obj_id)
    risk_future = get_current_risk_profile(user_obj_id)
    spending_analysis_future = analysis_and_transactions()
    latest_stmt_future = db.statements.find_one(
        {"user_id": {"$in": [user_obj_id, user_id_str]}, "status": "done",
         "closing_balance": {"$gte": 0}, "statement_period_end": {"$lte": month + "-31"}},
        sort=[("statement_period_end", -1), ("created_at", -1)],
    )

    (
        monthly_summaries,
        risk_profile_doc,
        analysis_and_txns,
        latest_stmt,
    ) = await asyncio.gather(
        summaries_future,
        risk_future,
        spending_analysis_future,
        latest_stmt_future,
        return_exceptions=False,
    )
    spending_analysis_doc, all_transactions = analysis_and_txns

    # 2. Filter transactions for target month and historical months
    current_month_txns: List[Dict[str, Any]] = []
    historical_txns: List[Dict[str, Any]] = []

    for t in all_transactions:
        d_str = str(t.get("date", t.get("transaction_date", "")))
        if len(d_str) >= 7:
            if d_str[:7] == month:
                current_month_txns.append(t)
            elif d_str[:7] < month:
                historical_txns.append(t)

    # 3. Locate monthly summaries for current and previous month
    current_summary = next(
        (s for s in monthly_summaries if str(s.get("month", "")) == month), None
    )

    # Prior month key
    try:
        y, m = map(int, month.split("-"))
        prev_date = date(y, m, 1) - asyncio.subprocess.timedelta(days=1) if hasattr(asyncio.subprocess, 'timedelta') else None
    except Exception:
        prev_date = None

    # Fallback to sorting if string math
    sorted_summaries = sorted(monthly_summaries, key=lambda s: str(s.get("month", "")))
    prev_summary = None
    if current_summary in sorted_summaries:
        idx = sorted_summaries.index(current_summary)
        if idx > 0:
            prev_summary = sorted_summaries[idx - 1]
    elif sorted_summaries:
        prior_candidates = [s for s in sorted_summaries if str(s.get("month", "")) < month]
        if prior_candidates:
            prev_summary = prior_candidates[-1]

    # Cash reserves from statement closing balance or user override
    cash_reserves = None
    reserve_basis = "Liquid reserves have not been provided."
    if getattr(current_user, "current_balance_override", None) is not None:
        cash_reserves = to_decimal(current_user.current_balance_override)
        reserve_basis = "Cash source: your manual liquid-balance override."
    elif risk_profile_doc and (risk_profile_doc.get("financial_declaration") or {}).get("liquid_savings") is not None:
        cash_reserves = to_decimal(risk_profile_doc["financial_declaration"]["liquid_savings"])
        reserve_basis = "Cash source: declared liquid savings in your risk assessment."
    elif latest_stmt and latest_stmt.get("closing_balance") is not None:
        cash_reserves = to_decimal(latest_stmt["closing_balance"])
        reserve_basis = f"Cash source: one statement closing balance dated {latest_stmt.get('statement_period_end', 'unknown')}; other account balances are not included."

    # Income stability CV from risk profile if available
    income_stability_cv = None
    if risk_profile_doc:
        income_stability_cv = risk_profile_doc.get("income_stability_cv")

    # Flagged categories from spending analyzer
    flags = None
    if spending_analysis_doc and "categories" in spending_analysis_doc:
        flags = spending_analysis_doc["categories"]

    # Target as-of date
    today = date.today()
    try:
        y, m_int = map(int, month.split("-"))
        if today.year == y and today.month == m_int:
            as_of = today
        else:
            as_of = date(y, m_int, 15)
    except Exception:
        as_of = today

    # 4. Compute all 10 widgets deterministically
    snapshot_widget = calculate_monthly_snapshot(current_summary, prev_summary)
    safe_to_spend_widget = calculate_safe_to_spend(current_summary, as_of)
    emergency_fund_widget = calculate_emergency_fund(
        cash_reserves=cash_reserves,
        recent_monthly_summaries=[s for s in sorted_summaries if str(s.get("month", "")) <= month],
        income_stability_cv=income_stability_cv,
    )
    emergency_fund_widget.basis = f"{emergency_fund_widget.basis} {reserve_basis}"
    category_vs_avg_widget = calculate_category_vs_average(
        current_txns=current_month_txns,
        historical_txns=historical_txns,
        target_month=month,
    )
    alerts_widget = calculate_alerts(
        current_txns=current_month_txns,
        spending_analysis_flags=flags,
    )
    trend_widget = calculate_trend(
        monthly_summaries=sorted_summaries,
        limit=6,
    )
    savings_widget = calculate_savings_opportunities(
        current_txns=current_month_txns,
        historical_txns=historical_txns,
        target_month=month,
    )
    debt_load_widget = calculate_debt_load(
        current_txns=current_month_txns,
        monthly_income=snapshot_widget.total_income,
    )
    risk_summary_widget = calculate_risk_summary(risk_profile_doc)
    upcoming_payments_widget = calculate_upcoming_payments(
        all_transactions=all_transactions,
        as_of_date=as_of,
        window_days=14,
    )

    return DashboardSummaryResponse(
        user_id=user_id_str,
        month=month,
        generated_at=datetime.now(timezone.utc).isoformat(),
        snapshot=snapshot_widget,
        safe_to_spend=safe_to_spend_widget,
        emergency_fund=emergency_fund_widget,
        category_vs_average=category_vs_avg_widget,
        alerts=alerts_widget,
        trend=trend_widget,
        savings=savings_widget,
        debt_load=debt_load_widget,
        risk_summary=risk_summary_widget,
        upcoming_payments=upcoming_payments_widget,
    )


@router.get("/cashflow", response_model=DashboardCashflowResponse)
async def get_dashboard_cashflow(
    month: Optional[str] = Query(
        None,
        description="Target statement month in YYYY-MM format. Defaults to current month.",
        pattern=r"^\d{4}-\d{2}$",
    ),
    current_user: UserOut = Depends(get_current_user),
) -> DashboardCashflowResponse:
    """Fetch Cash Flow Sankey nodes and links for the target month."""
    if month is None:
        month = date.today().strftime("%Y-%m")

    user_id_str = str(current_user.id)
    user_obj_id = ObjectId(user_id_str)

    try:
        month_txns = await get_month_transactions(user_obj_id, month)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid calendar month")

    return calculate_cashflow_sankey(
        month_txns=month_txns,
        user_id=user_id_str,
        target_month=month,
    )

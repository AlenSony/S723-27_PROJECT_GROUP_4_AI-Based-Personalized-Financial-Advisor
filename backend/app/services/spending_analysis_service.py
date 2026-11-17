"""Shared lazy cache rebuilding for analytics and dashboard consumers."""

from datetime import date

from app.db.transactions_repository import get_user_transactions
from app.db.spending_analysis_repository import (
    get_spending_analysis, get_spending_analysis_revision, get_user_budget_caps,
    upsert_spending_analysis,
)
from app.ml.spending_analyzer import aggregate_monthly, analyze_spending, group_transactions_by_month


async def get_or_compute_spending_analysis(user_id: str, month: str, *, force_recompute: bool = False) -> dict:
    if not force_recompute:
        cached = await get_spending_analysis(user_id, month)
        if cached is not None:
            return cached
    # Capture BEFORE reading inputs. A concurrent mutation makes this write
    # ineligible for subsequent cache reads rather than reviving stale results.
    revision = await get_spending_analysis_revision(user_id)
    calendar_month = date.today().strftime("%Y-%m")
    transactions = await get_user_transactions(user_id)
    caps = await get_user_budget_caps(user_id)
    if transactions:
        by_month = group_transactions_by_month(transactions)
        history = [aggregate_monthly(by_month[m], m) for m in sorted(by_month) if m < month]
        payload = analyze_spending(user_id=user_id, transactions=transactions,
                                  monthly_history=history, target_month=month, budget_caps=caps)
    else:
        payload = {"user_id": user_id, "month": month, "is_partial": True,
                   "categories": [], "summary": "No transactions found for analysis."}
    await upsert_spending_analysis(user_id, month, payload, data_revision=revision, calendar_month=calendar_month)
    return payload

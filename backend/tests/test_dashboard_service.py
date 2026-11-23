"""
Unit tests for Dashboard v2 pure deterministic calculators in dashboard_service.py.
"""

from datetime import date
from decimal import Decimal
import pytest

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
    transaction_amounts,
)


def test_to_decimal():
    assert to_decimal(100) == Decimal("100.00")
    assert to_decimal(45.678) == Decimal("45.68")
    assert to_decimal(None) == Decimal("0.00")
    assert to_decimal("invalid") == Decimal("0.00")


def test_calculate_monthly_snapshot_normal():
    curr = {
        "total_income": 100000.0,
        "net": 60000.0,
        "savings_rate": 40.0,
        "is_partial_month": False,
    }
    prev = {
        "total_income": 80000.0,
        "net": 50000.0,
    }
    widget = calculate_monthly_snapshot(curr, prev)
    assert widget.status == "ok"
    assert widget.total_income == Decimal("100000.00")
    assert widget.total_expense == Decimal("60000.00")
    assert widget.net_savings == Decimal("40000.00")
    assert widget.savings_rate == 40.0
    assert widget.income_delta_pct == 25.0
    assert widget.expense_delta_pct == 20.0
    assert widget.is_partial_month is False


def test_calculate_monthly_snapshot_insufficient_data():
    widget = calculate_monthly_snapshot(None)
    assert widget.status == "insufficient_data"
    assert widget.total_income == Decimal("0.00")


def test_calculate_safe_to_spend_normal():
    curr = {
        "total_income": 100000.0,
        "net": 40000.0, # spent so far
    }
    # 15th of a 30-day month -> 16 days remaining
    as_of = date(2026, 11, 15)
    widget = calculate_safe_to_spend(curr, as_of, buffer_percentage=15.0)
    assert widget.status == "ok"
    # Income 100k, 15% buffer = 15k, spent 40k -> 45k remaining pool
    assert widget.safe_to_spend_amount == Decimal("45000.00")
    assert widget.days_remaining == 16
    assert widget.daily_rate == Decimal("2812.50")


def test_calculate_safe_to_spend_zero_income():
    curr = {"total_income": 0.0, "net": 0.0}
    widget = calculate_safe_to_spend(curr, date(2026, 11, 15))
    assert widget.status == "insufficient_data"


def test_calculate_emergency_fund():
    # Healthy case: 6+ months runway
    summaries = [
        {"net": 50000.0},
        {"net": 50000.0},
        {"net": 50000.0},
    ]
    reserves = Decimal("350000.00")
    widget = calculate_emergency_fund(reserves, summaries, income_stability_cv=0.15)
    assert widget.status == "ok"
    assert widget.monthly_burn_rate == Decimal("50000.00")
    assert widget.runway_months == 7.0
    assert widget.health_status == "healthy"
    assert widget.is_burn_rate_highlighted is False

    # High variability highlights burn rate
    widget_var = calculate_emergency_fund(reserves, summaries, income_stability_cv=0.45)
    assert widget_var.is_burn_rate_highlighted is True


def test_emergency_fund_uses_complete_month_essentials_and_debt():
    summaries = [
        {"total_essential": 20000, "total_recurring_obligation": 10000, "net": 90000},
        {"total_essential": 1000000, "total_recurring_obligation": 1000000, "is_partial_month": True},
    ]
    widget = calculate_emergency_fund(Decimal("180000"), summaries)
    assert widget.monthly_burn_rate == Decimal("30000")
    assert widget.runway_months == 6
    assert calculate_emergency_fund(Decimal("0"), summaries).runway_months == 0
    assert calculate_emergency_fund(Decimal("0"), summaries).health_status == "critical"
    assert calculate_emergency_fund(None, summaries).status == "insufficient_data"
    assert calculate_emergency_fund(Decimal("100000"), [{"net": 0}]).status == "insufficient_data"
    assert calculate_emergency_fund(Decimal("100000"), [summaries[1]]).status == "insufficient_data"


def test_calculate_category_vs_average():
    current_txns = [
        {"category": "Dining Out", "debit_amount": 15000.0},
        {"category": "Groceries", "debit_amount": 8000.0},
    ]
    historical_txns = [
        {"category": "Dining Out", "debit_amount": 8000.0, "date": "2026-10-10"},
        {"category": "Dining Out", "debit_amount": 8000.0, "date": "2026-09-10"},
        {"category": "Groceries", "debit_amount": 8000.0, "date": "2026-10-12"},
        {"category": "Groceries", "debit_amount": 8000.0, "date": "2026-09-12"},
    ]
    widget = calculate_category_vs_average(current_txns, historical_txns, "2026-11")
    assert widget.status == "ok"
    dining = next(c for c in widget.categories if c.category == "Dining Out")
    assert dining.amount == Decimal("15000.00")
    assert dining.avg_amount_3m == Decimal("8000.00")
    assert dining.delta_pct > 80.0
    assert dining.is_overspent is True


def test_calculate_alerts():
    txns = [
        {"_id": "t1", "description": "Luxury Watch", "debit_amount": 35000.0, "category": "Shopping", "date": "2026-11-05"},
    ]
    flags = [
        {"flagged": True, "category": "Travel", "total_spent": 12000.0, "baseline_avg": 2000.0, "percent_change": 500, "severity": "high", "reason": "Unusual trip"}
    ]
    widget = calculate_alerts(txns, flags)
    assert widget.status == "ok"
    assert len(widget.alerts) >= 2
    assert any(a.category == "Travel" for a in widget.alerts)
    assert any(a.amount == Decimal("35000.00") for a in widget.alerts)


def test_calculate_trend():
    summaries = [
        {"month": "2026-06", "total_income": 80000.0, "net": 50000.0, "savings_rate": 37.5},
        {"month": "2026-07", "total_income": 85000.0, "net": 52000.0, "savings_rate": 38.8},
        {"month": "2026-08", "total_income": 90000.0, "net": 55000.0, "savings_rate": 38.9},
    ]
    widget = calculate_trend(summaries, limit=6)
    assert widget.status == "ok"
    assert len(widget.history) == 3
    assert widget.history[0].month == "2026-06"
    assert widget.history[0].net_savings == Decimal("30000.00")


def test_calculate_trend_with_none_savings_rate():
    summaries = [
        {"month": "2026-06", "total_income": 80000.0, "net": 50000.0, "savings_rate": None},
        {"month": "2026-07", "total_income": 0.0, "net": 0.0, "savings_rate": None},
    ]
    widget = calculate_trend(summaries, limit=6)
    assert widget.status == "ok"
    assert len(widget.history) == 2
    assert widget.history[0].savings_rate == 37.5
    assert widget.history[1].savings_rate == 0.0


def test_calculate_debt_load():
    txns = [
        {"category": "EMI", "debit_amount": 18000.0, "description": "HDFC Home Loan"},
        {"category": "Shopping", "debit_amount": 3000.0, "description": "Clothing"},
    ]
    income = Decimal("100000.00")
    widget = calculate_debt_load(txns, income)
    assert widget.status == "ok"
    assert widget.total_monthly_emi == Decimal("18000.00")
    assert widget.emi_to_income_ratio == 18.0
    assert widget.active_debt_count == 1
    assert widget.debt_status == "healthy"


def test_calculate_risk_summary():
    doc = {
        "capacity_score": 78.4,
        "capacity_category": "Moderate",
        "confidence": "High",
        "factors": {"income_stability": 80, "debt_burden": 90},
    }
    widget = calculate_risk_summary(doc)
    assert widget.status == "ok"
    assert widget.capacity_score == 78.4
    assert widget.capacity_category == "Moderate"
    assert widget.confidence == "High"


def test_calculate_upcoming_payments():
    # 2 repeated payments on the 10th of the month
    all_txns = [
        {"payee_id": "NETFLIX", "debit_amount": 649.0, "date": "2026-09-10", "category": "Subscription"},
        {"payee_id": "NETFLIX", "debit_amount": 649.0, "date": "2026-10-10", "category": "Subscription"},
    ]
    # As of Nov 1st -> window to Nov 15th includes the 10th
    as_of = date(2026, 11, 1)
    widget = calculate_upcoming_payments(all_txns, as_of, window_days=14)
    assert widget.status == "ok"
    assert len(widget.payments) == 1
    assert widget.payments[0].payee == "NETFLIX"
    assert widget.payments[0].day_of_month == 10
    assert widget.payments[0].estimated_amount == Decimal("649.00")


def test_calculate_cashflow_sankey():
    month_txns = [
        {"category": "Salary", "credit_amount": 120000.0},
        {"category": "Rent", "debit_amount": 30000.0},
        {"category": "Groceries", "debit_amount": 15000.0},
    ]
    resp = calculate_cashflow_sankey(month_txns, "user_123", "2026-11")
    assert resp.status == "ok"
    assert resp.total_inflow == Decimal("120000.00")
    assert resp.total_outflow == Decimal("45000.00")
    assert resp.net_flow == Decimal("75000.00")
    # Must have links for Income -> Total Inflow, Total Inflow -> Rent, Groceries, and Surplus
    node_ids = {n.id for n in resp.nodes}
    assert "Total Inflow" in node_ids
    assert "Salary" in node_ids
    assert "Rent" in node_ids
    assert "Surplus / Savings" in node_ids


@pytest.mark.parametrize("txn,expected", [
    ({"amount": 123.45, "is_expense": True}, ("123.45", "0.00")),
    ({"amount": 123.45, "is_expense": False}, ("0.00", "123.45")),
    ({"debit_amount": 20, "credit_amount": 0}, ("20.00", "0.00")),
    ({"debit_amount": 0, "credit_amount": 20}, ("0.00", "20.00")),
    # Stored fields are authoritative even if stale split fields also exist.
    ({"amount": 20, "is_expense": False, "debit_amount": 999}, ("0.00", "20.00")),
    ({"amount": 20}, ("0.00", "0.00")),
    ({"amount": float("nan"), "is_expense": True}, ("0.00", "0.00")),
])
def test_transaction_amounts_respects_direction_and_legacy_inputs(txn, expected):
    assert transaction_amounts(txn) == tuple(Decimal(value) for value in expected)


def test_credits_cannot_become_spending_alerts_or_debt():
    credits = [
        {"amount": 80000, "is_expense": False, "category": "Salary/Income", "description": "Salary"},
        {"amount": 12000, "is_expense": False, "category": "Shopping", "description": "Refund"},
        {"amount": 25000, "is_expense": False, "category": "Loan/EMI", "description": "Loan refund"},
    ]
    debit = {"amount": 6000, "is_expense": True, "category": "Shopping",
             "date": "2026-11-02", "description": "Purchase", "transaction_id": "stored-id"}
    rows = credits + [debit]
    categories = calculate_category_vs_average(rows, credits, "2026-11").categories
    assert [(c.category, c.amount) for c in categories] == [("Shopping", Decimal("6000"))]
    alerts = calculate_alerts(rows).alerts
    assert len(alerts) == 1
    assert alerts[0].id == "high_val_stored-id"
    assert alerts[0].amount == Decimal("6000")
    debt = calculate_debt_load(rows, Decimal("80000"))
    assert debt.total_monthly_emi == 0
    assert debt.active_debt_count == 0


def test_stored_transactions_populate_cashflow_and_recurring_payments():
    debits = [
        {"amount": 649, "is_expense": True, "date": f"2026-{month}-10",
         "category": "Subscriptions", "payee_id": "NETFLIX"}
        for month in ("09", "10")
    ]
    credits = [
        {"amount": 9000, "is_expense": False, "date": f"2026-{month}-11",
         "category": "Shopping", "payee_id": "refund"}
        for month in ("09", "10")
    ]
    upcoming = calculate_upcoming_payments(debits + credits, date(2026, 11, 1))
    assert [p.payee for p in upcoming.payments] == ["NETFLIX"]
    assert upcoming.total_upcoming_14d == Decimal("649")
    cashflow = calculate_cashflow_sankey([debits[0], credits[0]], "owner", "2026-09")
    assert cashflow.total_inflow == Decimal("9000")
    assert cashflow.total_outflow == Decimal("649")
    assert cashflow.net_flow == Decimal("8351")

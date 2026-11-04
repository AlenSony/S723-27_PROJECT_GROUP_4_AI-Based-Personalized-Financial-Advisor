"""
Integration and contract tests for Dashboard v2 API endpoints:
  - GET /api/v1/dashboard/summary
  - GET /api/v1/dashboard/cashflow
"""

from datetime import datetime, timezone
from bson import ObjectId
import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_dashboard_summary_unauthenticated(client):
    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code == 401


def test_dashboard_cashflow_unauthenticated(client):
    response = client.get("/api/v1/dashboard/cashflow")
    assert response.status_code == 401


def test_dashboard_summary_authenticated_empty(client, auth_headers):
    response = client.get("/api/v1/dashboard/summary?month=2026-11", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()

    assert data["month"] == "2026-11"
    assert "snapshot" in data
    assert "safe_to_spend" in data
    assert "emergency_fund" in data
    assert "category_vs_average" in data
    assert "alerts" in data
    assert "trend" in data
    assert "savings" in data
    assert "debt_load" in data
    assert "risk_summary" in data
    assert "upcoming_payments" in data

    # When no statement data exists, widgets gracefully return insufficient_data or ok defaults
    assert data["snapshot"]["status"] == "insufficient_data"
    assert data["safe_to_spend"]["status"] == "insufficient_data"


def test_dashboard_cashflow_authenticated_empty(client, auth_headers):
    response = client.get("/api/v1/dashboard/cashflow?month=2026-11", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()

    assert data["month"] == "2026-11"
    assert data["status"] == "insufficient_data"
    assert data["nodes"] == []
    assert data["links"] == []


@pytest.mark.anyio
async def test_dashboard_summary_with_mocked_data(
    client, auth_headers, registered_user, mongo_db
):
    user_id = registered_user[0]["id"]
    user_oid = ObjectId(user_id)

    # 1. Insert monthly summary
    summary_doc = {
        "user_id": user_oid,
        "month": "2026-11",
        "is_partial_month": False,
        "total_income": 125000.0,
        "net": 75000.0,
        "total_savings": 50000.0,
        "savings_rate": 40.0,
        "recomputed_at": datetime.now(timezone.utc),
    }
    await mongo_db.monthly_summaries.insert_one(summary_doc)

    # 2. Insert statement with closing balance
    stmt_doc = {
        "user_id": user_oid,
        "status": "done",
        "statement_period_end": "2026-11-30",
        "closing_balance": 450000.0,
        "created_at": datetime.now(timezone.utc),
    }
    await mongo_db.statements.insert_one(stmt_doc)

    # 3. Insert transactions
    txns = [
        {
            "user_id": user_oid,
            "date": "2026-11-02",
            "category": "Salary",
            "credit_amount": 125000.0,
            "debit_amount": 0.0,
            "description": "Monthly Salary",
        },
        {
            "user_id": user_oid,
            "date": "2026-11-05",
            "category": "Loan",
            "credit_amount": 0.0,
            "debit_amount": 25000.0,
            "description": "HDFC Home Loan EMI",
        },
        {
            "user_id": user_oid,
            "date": "2026-11-08",
            "category": "Groceries",
            "credit_amount": 0.0,
            "debit_amount": 12000.0,
            "description": "Supermarket",
        },
    ]
    await mongo_db.transactions.insert_many(txns)

    # Call summary
    response = client.get("/api/v1/dashboard/summary?month=2026-11", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()

    assert data["snapshot"]["status"] == "ok"
    assert data["snapshot"]["total_income"] == "125000.00"
    assert data["snapshot"]["total_expense"] == "75000.00"
    assert data["snapshot"]["net_savings"] == "50000.00"
    assert data["snapshot"]["savings_rate"] == 40.0

    assert data["safe_to_spend"]["status"] == "ok"

    assert data["emergency_fund"]["status"] == "ok"
    assert data["emergency_fund"]["runway_months"] == 6.0
    assert data["emergency_fund"]["health_status"] == "healthy"

    assert data["debt_load"]["status"] == "ok"
    assert data["debt_load"]["active_debt_count"] == 1
    assert data["debt_load"]["emi_to_income_ratio"] == 20.0
    assert data["debt_load"]["debt_status"] == "healthy"

    # Call cashflow
    cashflow_resp = client.get("/api/v1/dashboard/cashflow?month=2026-11", headers=auth_headers)
    assert cashflow_resp.status_code == 200
    cf_data = cashflow_resp.json()
    assert cf_data["status"] == "ok"
    assert cf_data["total_inflow"] == "125000.00"
    assert cf_data["total_outflow"] == "37000.00"
    assert cf_data["net_flow"] == "88000.00"
    assert len(cf_data["nodes"]) > 0
    assert len(cf_data["links"]) > 0

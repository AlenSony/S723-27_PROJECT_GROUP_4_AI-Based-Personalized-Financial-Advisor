import pytest
from httpx import AsyncClient
from datetime import datetime, timezone

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.mark.anyio
async def test_runway_api_stable(client, auth_headers, registered_user, mongo_db):
    user_id = registered_user[0]["id"]
    from bson import ObjectId
    user_oid = ObjectId(user_id)
    
    # Insert some monthly summaries with negative net outflow (income > spend)
    summaries = [
        {
            "user_id": user_oid,
            "month": "2026-08",
            "is_partial_month": False,
            "total_income": 10000.0,
            "net": 4000.0, # net expense
            "total_savings": 1000.0,
            # total spend = 5000. net outflow = 5000 - 10000 = -5000
        },
        {
            "user_id": user_oid,
            "month": "2026-09",
            "is_partial_month": False,
            "total_income": 10000.0,
            "net": 5000.0,
            "total_savings": 0.0,
            # total spend = 5000. net outflow = 5000 - 10000 = -5000
        }
    ]
    await mongo_db.monthly_summaries.insert_many(summaries)
    
    # Insert a statement job to provide closing balance
    stmt = {
        "user_id": user_oid,
        "status": "done",
        "statement_period_end": "2026-09-30",
        "closing_balance": 25000.0,
        "created_at": datetime.now(tz=timezone.utc),
    }
    await mongo_db.statements.insert_one(stmt)
    
    response = client.get("/analytics/runway?n_months=2", headers=auth_headers)
    assert response.status_code == 200
    
    data = response.json()
    assert data["monthly_burn_rate"] == -5000.0
    assert data["cash_reserves"] == 25000.0
    assert data["runway_months"] == "stable"
    
@pytest.mark.anyio
async def test_runway_api_burn(client, auth_headers, registered_user, mongo_db):
    user_id = registered_user[0]["id"]
    from bson import ObjectId
    user_oid = ObjectId(user_id)
    
    # Override current balance
    await mongo_db.users.update_one(
        {"_id": user_oid},
        {"$set": {"current_balance_override": 12000.0}}
    )
    
    # Insert some monthly summaries with positive net outflow
    summaries = [
        {
            "user_id": user_oid,
            "month": "2026-08",
            "is_partial_month": False,
            "total_income": 5000.0,
            "net": 6000.0,
            "total_savings": 1000.0,
            # total spend = 7000. net outflow = 7000 - 5000 = 2000
        },
        {
            "user_id": user_oid,
            "month": "2026-09",
            "is_partial_month": False,
            "total_income": 5000.0,
            "net": 7000.0,
            "total_savings": 0.0,
            # total spend = 7000. net outflow = 7000 - 5000 = 2000
        }
    ]
    await mongo_db.monthly_summaries.insert_many(summaries)
    
    response = client.get("/analytics/runway?n_months=2", headers=auth_headers)
    assert response.status_code == 200
    
    data = response.json()
    assert data["monthly_burn_rate"] == 2000.0
    assert data["cash_reserves"] == 12000.0
    assert data["runway_months"] == 6.0

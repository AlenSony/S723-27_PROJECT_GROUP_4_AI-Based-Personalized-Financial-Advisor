import pytest
from httpx import AsyncClient

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.mark.anyio
async def test_sankey_api(client, auth_headers, registered_user, mongo_db):
    user_id = registered_user[0]["id"]
    
    from bson import ObjectId
    user_oid = ObjectId(user_id)
    
    # 1. Insert fixture transactions directly into mock mongo DB
    transactions = [
        # Income (Salary: 15000, Interest: 2000)
        {"user_id": user_oid, "date": "2026-09-01", "amount": 15000, "category": "Salary/Income", "is_expense": False},
        {"user_id": user_oid, "date": "2026-09-02", "amount": 2000, "category": "Interest & Cashback", "is_expense": False},
        
        # Expenses (Rent: 5000, Groceries: 3000, Shopping: 1000)
        {"user_id": user_oid, "date": "2026-09-03", "amount": 5000, "category": "Rent", "is_expense": True},
        {"user_id": user_oid, "date": "2026-09-04", "amount": 3000, "category": "Groceries", "is_expense": True},
        {"user_id": user_oid, "date": "2026-09-05", "amount": 1000, "category": "Shopping", "is_expense": True},
    ]
    
    # The mongomock doesn't support bulk_write easily in some older versions but insert_many works
    await mongo_db.transactions.insert_many(transactions)
    
    # 2. Call the Sankey API
    response = client.get("/analytics/sankey?month=2026-09", headers=auth_headers)
    assert response.status_code == 200
    
    data = response.json()
    
    # nodes should include: Salary/Income, Interest & Cashback, Available Funds, Rent, Groceries, Shopping, Surplus
    node_ids = {node["id"] for node in data["nodes"]}
    assert "Salary/Income" in node_ids
    assert "Available Funds" in node_ids
    assert "Surplus" in node_ids
    assert "Rent" in node_ids
    
    # links should include Income -> Available Funds
    salary_link = next(l for l in data["links"] if l["source"] == "Salary/Income")
    assert salary_link["target"] == "Available Funds"
    assert salary_link["value"] == 15000
    
    interest_link = next(l for l in data["links"] if l["source"] == "Interest & Cashback")
    assert interest_link["value"] == 2000
    
    # links should include Available Funds -> Expenses
    rent_link = next(l for l in data["links"] if l["target"] == "Rent")
    assert rent_link["source"] == "Available Funds"
    assert rent_link["value"] == 5000
    
    # Surplus: Total Income (17000) - Total Expense (9000) = 8000
    surplus_link = next(l for l in data["links"] if l["target"] == "Surplus")
    assert surplus_link["source"] == "Available Funds"
    assert surplus_link["value"] == 8000
    
    # Check deficit handling
    # Add a huge expense in October
    transactions_oct = [
        {"user_id": user_oid, "date": "2026-10-01", "amount": 5000, "category": "Salary/Income", "is_expense": False},
        {"user_id": user_oid, "date": "2026-10-02", "amount": 8000, "category": "Shopping", "is_expense": True},
    ]
    await mongo_db.transactions.insert_many(transactions_oct)
    
    response_oct = client.get("/analytics/sankey?month=2026-10", headers=auth_headers)
    assert response_oct.status_code == 200
    data_oct = response_oct.json()
    
    node_ids_oct = {node["id"] for node in data_oct["nodes"]}
    assert "Deficit" in node_ids_oct
    
    # Deficit should link TO Available Funds
    deficit_link = next(l for l in data_oct["links"] if l["source"] == "Deficit")
    assert deficit_link["target"] == "Available Funds"
    # Deficit amount = 3000
    assert deficit_link["value"] == 3000

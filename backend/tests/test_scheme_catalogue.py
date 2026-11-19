"""Browsing the stored catalogue must not require recommendation eligibility."""

from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_catalogue_requires_authentication(client):
    assert client.get("/loan-recommendation/catalogue").status_code == 401


@pytest.mark.anyio
async def test_catalogue_loads_database_products_without_terms_or_history(client, auth_headers, mongo_db, monkeypatch):
    forbidden = AsyncMock(side_effect=AssertionError("Browsing does not assess personal finances"))
    monkeypatch.setattr("app.agents.loan_based_recommendation_agent.loan_recommendation.get_loan_monthly_summaries", forbidden)
    await mongo_db.loan_schemes.insert_many([
        {"institution": "Database Bank", "product_name": "Personal Zero", "loan_type": "personal",
         "interest_rate_min": 0, "interest_rate_max": 0},
        {"institution": "Database Bank", "product_name": "Home Range", "loan_type": "home",
         "interest_rate_min": 8, "interest_rate_max": 10, "last_verified_date": "2026-09-27"},
        {"institution": "Database Bank", "product_name": "Unknown Rate", "loan_type": "gold",
         "interest_rate_min": "not specified", "interest_rate_max": None},
    ])
    response = client.get("/loan-recommendation/catalogue", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"] == "catalogue"
    schemes = {s["product_name"]: s for s in data["schemes"]}
    assert set(schemes) == {"Personal Zero", "Home Range", "Unknown Rate"}
    assert schemes["Personal Zero"]["interest_rate"] == 0
    assert schemes["Home Range"]["interest_rate"] == 10
    assert schemes["Unknown Rate"]["interest_rate"] is None
    assert all("emi" not in s and "affordability" not in s for s in data["schemes"])
    assert "not been assessed" in data["synthesis"]
    forbidden.assert_not_awaited()


@pytest.mark.anyio
async def test_catalogue_type_filter_reads_all_matching_records(client, auth_headers, mongo_db):
    await mongo_db.loan_schemes.insert_many([
        {"institution": "Bank", "product_name": f"Car {i:03}", "loan_type": "vehicle_four_wheeler"}
        for i in range(101)
    ] + [{"institution": "Other Bank", "product_name": "Personal", "loan_type": "personal"},
         {"institution": "Bike Bank", "product_name": "Bike", "loan_type": "vehicle_two_wheeler"}])
    data = client.get("/loan-recommendation/catalogue?loan_type=car", headers=auth_headers).json()
    assert len(data["schemes"]) == 101
    assert all(s["loan_type"] == "vehicle_four_wheeler" for s in data["schemes"])
    bikes = client.get("/loan-recommendation/catalogue?loan_type=vehicle_two_wheeler", headers=auth_headers).json()
    assert [s["product_name"] for s in bikes["schemes"]] == ["Bike"]
    vehicles = client.get("/loan-recommendation/catalogue?loan_type=vehicle", headers=auth_headers).json()
    assert len(vehicles["schemes"]) == 102
    empty = client.get("/loan-recommendation/catalogue?loan_type=gold", headers=auth_headers).json()
    assert empty["schemes"] == []
    assert "No loan products are stored" in empty["synthesis"]

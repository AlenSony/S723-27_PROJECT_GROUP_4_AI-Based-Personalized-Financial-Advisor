"""Product recommendations must pass the same gate through every entry point."""

from bson import ObjectId
import pytest

from app.agents.loan_based_recommendation_agent.scheme_eligibility import affordable_schemes
from app.ml.chat_tools import get_loan_schemes_tool


@pytest.fixture
def anyio_backend():
    return "asyncio"


def scheme(**changes):
    return {"loan_type": "personal", "institution": "Test Bank", "product_name": "Personal",
            "interest_rate_min": 0, "interest_rate_max": 0, **changes}


def financials(**changes):
    return {"monthly_reliable_income": 10000, "existing_fixed_obligations": 0,
            "essential_expense": 1000, "complete_month_count": 3, **changes}


@pytest.mark.parametrize("amount,fixed,essential,verdict", [
    (72000, 0, 1000, "not_recommended"),  # 60% FOIR
    (24000, 3000, 1000, "consider_with_caution"),  # 50% FOIR
    (30000, 0, 8000, "not_recommended"),  # FOIR low, disposable income negative
])
def test_unsafe_and_caution_schemes_are_not_recommended(amount, fixed, essential, verdict):
    result = affordable_schemes([scheme()], financials(existing_fixed_obligations=fixed, essential_expense=essential), amount, 12)
    assert result["schemes"] == []
    assert result["verdict"] == verdict


def test_zero_interest_is_real_and_upper_published_rate_controls_gate():
    result = affordable_schemes([scheme(product_name="Free"), scheme(product_name="Range", interest_rate_max=30)], financials(), 48000, 12)
    assert [s["product_name"] for s in result["schemes"]] == ["Free"]
    approved = result["schemes"][0]
    assert approved["interest_rate"] == 0
    assert approved["emi"] == 4000
    assert approved["affordability"]["foir"] == 0.4
    assert approved["affordability"]["verdict"] == "recommended"


def test_missing_rates_and_missing_inputs_are_not_invented():
    assert affordable_schemes([scheme(interest_rate_min=None, interest_rate_max=None)], financials(), 10000, 12)["schemes"] == []
    assert affordable_schemes([scheme()], financials(), None, 12)["verdict"] == "parameters_required"
    assert affordable_schemes([scheme()], financials(), 10000, None)["verdict"] == "parameters_required"
    assert affordable_schemes([scheme()], financials(complete_month_count=2), 10000, 12)["verdict"] == "insufficient_data"
    assert affordable_schemes([scheme()], financials(monthly_reliable_income=0), 10000, 12)["verdict"] == "insufficient_data"


@pytest.mark.anyio
@pytest.mark.parametrize("amount,essential,expected", [(12000, 1000, "recommended"), (72000, 1000, "not_recommended"), (30000, 8000, "not_recommended")])
async def test_api_catalog_and_direct_chat_tool_share_affordability_gate(client, auth_headers, registered_user, mongo_db, monkeypatch, recent_complete_months, amount, essential, expected):
    owner = registered_user[0]["id"]
    await mongo_db.monthly_summaries.insert_many([
        {"user_id": ObjectId(owner), "month": month, "is_partial_month": False,
         "total_income": 10000, "total_recurring_obligation": 0, "total_essential": essential}
        for month in recent_complete_months[-3:]
    ])
    await mongo_db.loan_schemes.insert_one(scheme())
    await mongo_db.user_risk_profiles.insert_one({"user_id": ObjectId(owner), "final_category": "Aggressive"})
    narrations = []
    def synthesize(**kwargs):
        narrations.append(kwargs["schemes"])
        return "Passed affordability", kwargs["schemes"]
    monkeypatch.setattr("app.agents.loan_based_recommendation_agent.scheme_synthesis.synthesize_loan_schemes", synthesize)

    response = client.post("/loan-recommendation/schemes", headers=auth_headers,
                           json={"loan_type": "personal", "loan_amount": amount, "tenure_months": 12})
    assert response.status_code == 200, response.text
    catalog = client.get(f"/loan-recommendation/all-schemes?loan_type=personal&loan_amount={amount}&tenure_months=12", headers=auth_headers)
    assert catalog.status_code == 200, catalog.text
    # No prior assess_loan call: tool order chosen by an LLM cannot bypass this check.
    chat = await get_loan_schemes_tool(owner, "personal", amount, 12)
    assert response.json()["verdict"] == catalog.json()["verdict"] == chat["verdict"] == expected
    for schemes in (response.json()["schemes"], catalog.json()["schemes"], chat["recommended_schemes"]):
        assert bool(schemes) == (expected == "recommended")
        for s in schemes:
            assert s["affordability"]["verdict"] == "recommended"
            assert s["affordability"]["disposable_income_after_loan"] >= 0
    assert len(narrations) == (1 if expected == "recommended" else 0)


@pytest.mark.anyio
async def test_insufficient_history_and_catalog_missing_terms_do_not_recommend(client, auth_headers, registered_user, mongo_db, monkeypatch):
    await mongo_db.loan_schemes.insert_one(scheme())
    def forbidden(**kwargs):
        pytest.fail("LLM synthesis must not run before an affordability check passes")
    monkeypatch.setattr("app.agents.loan_based_recommendation_agent.scheme_synthesis.synthesize_loan_schemes", forbidden)
    # Another user's complete history cannot qualify this user.
    await mongo_db.monthly_summaries.insert_many([
        {"user_id": ObjectId(), "month": month, "total_income": 999999, "is_partial_month": False}
        for month in ("2026-05", "2026-06", "2026-07")
    ])
    response = client.post("/loan-recommendation/schemes", headers=auth_headers, json={"loan_type": "personal", "loan_amount": 10000, "tenure_months": 12})
    assert response.json()["verdict"] == "insufficient_data"
    assert response.json()["schemes"] == []
    assert client.get("/loan-recommendation/all-schemes", headers=auth_headers).json()["verdict"] == "parameters_required"
    assert (await get_loan_schemes_tool(registered_user[0]["id"], "personal", 10000, 12))["recommended_schemes"] == []
    assert client.get("/loan-recommendation/all-schemes").status_code == 401

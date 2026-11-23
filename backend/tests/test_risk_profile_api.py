"""
API tests for 3-part Risk Profile endpoints:
  - GET  /risk-profile/questionnaire (Sections A, B, C)
  - POST /risk-profile/assess (declared facts, goals, tolerance)
  - GET  /risk-profile/me
"""

import asyncio
from datetime import datetime, timezone, timedelta
import pytest
from bson import ObjectId


@pytest.fixture(autouse=True)
def mock_risk_explanation(monkeypatch):
    # API contracts and scores must be deterministic and independent of Groq.
    monkeypatch.setattr("app.api.routes.risk_profile.generate_risk_explanation", lambda **kwargs: "Deterministic assessment explanation.")


VALID_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "equal_chance_5000",
    "gl02_risk_comfort": "totally_comfortable",
    "gl03_investment_experience": "very_experienced",
    "gl04_risk_vs_return": "above_avg_risk_above_avg_return",
    "gl05_investment_knowledge": "extensive",
    "gl06_portfolio_loss_reaction": "buy_more",
    "gl12_speculative_investments": "frequently",
}


# ── Questionnaire Tests ───────────────────────────────────────────────────────

class TestQuestionnaireEndpoint:
    def test_questionnaire_public_shape(self, client):
        resp = client.get("/risk-profile/questionnaire")
        assert resp.status_code == 200
        data = resp.json()
        assert "version" in data
        assert "section_a" in data
        assert "section_b" in data
        assert "questions" in data
        assert len(data["questions"]) == 7  # 7 retained attitude items

        # Section A check
        sec_a = data["section_a"]
        assert "employment_types" in sec_a
        assert "fields" in sec_a
        assert len(sec_a["fields"]) >= 8

        # Section B check
        sec_b = data["section_b"]
        assert "goal_types" in sec_b
        assert "emergency_fund" in sec_b["goal_types"]

        # Section C check
        q = data["questions"][0]
        assert "id" in q
        assert "text" in q
        assert "options" in q
        assert len(q["options"]) > 0

        opt = q["options"][0]
        assert "id" in opt
        assert "text" in opt
        # Ensure point values are not leaked
        assert "points" not in opt
        assert "score" not in opt


# ── Auth Enforcement ──────────────────────────────────────────────────────────

class TestAuthRequired:
    def test_assess_requires_auth(self, client):
        resp = client.post(
            "/risk-profile/assess",
            json={"tolerance_responses": VALID_RESPONSES},
        )
        assert resp.status_code == 401

    def test_me_requires_auth(self, client):
        resp = client.get("/risk-profile/me")
        assert resp.status_code == 401


# ── Validation Tests ──────────────────────────────────────────────────────────

class TestValidation:
    def test_assess_rejects_incomplete_responses(self, client, auth_headers):
        incomplete = dict(VALID_RESPONSES)
        del incomplete["gl01_guaranteed_vs_gamble"]

        resp = client.post(
            "/risk-profile/assess",
            json={"tolerance_responses": incomplete},
            headers=auth_headers,
        )
        assert resp.status_code == 400
        assert "gl01_guaranteed_vs_gamble" in resp.json()["detail"]

    def test_assess_rejects_invalid_option(self, client, auth_headers):
        invalid = dict(VALID_RESPONSES, gl01_guaranteed_vs_gamble="magic_option")
        resp = client.post(
            "/risk-profile/assess",
            json={"tolerance_responses": invalid},
            headers=auth_headers,
        )
        assert resp.status_code == 400
        assert "gl01_guaranteed_vs_gamble" in resp.json()["detail"]


# ── New User Flow (Tolerance Only vs Declared Facts) ──────────────────────────

class TestNewUserFlow:
    def test_me_returns_not_yet_assessed(self, client, auth_headers):
        """New user without profile gets 200 with has_profile=False (not 404)."""
        resp = client.get("/risk-profile/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_profile"] is False
        assert data["profile"] is None

    def test_assess_with_no_declaration_or_statements(self, client, auth_headers):
        """User with no declaration and no statements gets tolerance scored, but capacity is insufficient_data."""
        resp = client.post(
            "/risk-profile/assess",
            json={"tolerance_responses": VALID_RESPONSES},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["tolerance_category"] == "Aggressive"
        assert data["tolerance_responses"] == VALID_RESPONSES
        assert data["tolerance_score"] == 100
        assert data["tolerance_raw_score"] == 27
        assert data["capacity_category"] == "insufficient_data"
        assert data["used_tolerance_only"] is True
        assert data["final_category"] == "Aggressive"
        assert data["mismatch"] is False
        assert "next_reassessment_due" in data

    def test_assess_with_financial_declaration_and_goals(self, client, auth_headers):
        """User submitting declared facts and goals gets a complete capacity assessment without statements."""
        payload = {
            "financial_declaration": {
                "monthly_income": 90000.0,
                "employment_type": "private",
                "essential_expenses": 30000.0,
                "monthly_emi": 10000.0,
                "liquid_savings": 150000.0,
                "existing_investments": 50000.0,
                "dependents": 1,
                "has_health_insurance": True,
                "has_life_insurance": True,
                "age": 28,
            },
            "goals": [
                {
                    "goal_type": "house",
                    "target_amount": 2500000.0,
                    "horizon_years": 2.0,
                    "may_need_early_withdrawal": False,
                },
                {
                    "goal_type": "wealth_growth",
                    "target_amount": 5000000.0,
                    "horizon_years": 10.0,
                    "may_need_early_withdrawal": False,
                },
            ],
            "tolerance_responses": VALID_RESPONSES,
        }
        resp = client.post(
            "/risk-profile/assess",
            json=payload,
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["confidence"] == "low"
        assert data["used_tolerance_only"] is False
        assert data["capacity_score"] is not None
        assert data["financial_declaration"]["monthly_income"] == 90000.0
        assert len(data["goals"]) == 2
        assert data["goals"][0]["effective_category"] == "Conservative"  # 2.0 yr horizon cap
        assert data["goals"][1]["effective_category"] == data["final_category"]

        # GET /me returns full profile with goals and declaration
        me_resp = client.get("/risk-profile/me", headers=auth_headers)
        assert me_resp.status_code == 200
        me_data = me_resp.json()
        assert me_data["has_profile"] is True
        assert me_data["profile"]["financial_declaration"]["monthly_income"] == 90000.0

    def test_me_handles_legacy_profile_without_errors(self, client, auth_headers, mongo_db, registered_user):
        """Legacy profile missing tolerance_raw_score, final_risk_score, llm_explanation is safely loaded."""
        user_data, _ = registered_user
        user_id = ObjectId(user_data["id"])

        legacy_doc = {
            "user_id": user_id,
            "questionnaire_version": "v1",
            "tolerance_score": 17.0,
            "tolerance_category": "Moderate",
            "capacity_category": "Conservative",
            "capacity_score": None,
            "tolerance_raw_score": None,
            "final_risk_score": None,
            "final_category": "Conservative",
            "factor_breakdown": {
                "income_stability": "Conservative",
                "debt_burden": "Conservative",
                "emergency_fund": "Aggressive",
                "disposable_income": "Aggressive",
            },
            "factor_scores": None,
            "evidence": {
                "monthly_reliable_income": 12000.0,
            },
            "llm_explanation": None,
            "computed_at": datetime.now(timezone.utc),
            "next_reassessment_due": datetime.now(timezone.utc) + timedelta(days=182),
            "tolerance_responses": {"age_bracket": "under_30"},
        }

        async def insert_legacy():
            await mongo_db.user_risk_profiles.delete_many({"user_id": user_id})
            await mongo_db.user_risk_profiles.insert_one(legacy_doc)

        asyncio.run(insert_legacy())

        resp = client.get("/risk-profile/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_profile"] is True
        profile = data["profile"]
        assert profile is not None
        assert profile["final_category"] == "Conservative"
        assert profile["needs_reassessment"] is True
        assert profile["tolerance_score"] == 17.0


# ── User With Financial History ───────────────────────────────────────────────

@pytest.fixture
def user_with_financial_history(mongo_db, auth_headers, registered_user, recent_complete_months):
    """Seed 4 complete months of financial data for registered_user."""
    user_data, _ = registered_user
    user_id = ObjectId(user_data["id"])
    now = datetime.now(tz=timezone.utc)

    summaries = []
    # 4 complete months with low obligations and substantial savings
    for month in recent_complete_months:
        summaries.append({
            "user_id": user_id,
            "month": month,
            "is_partial_month": False,
            "total_income": 80_000.0,
            "salary_income": 70_000.0,
            "other_income": 10_000.0,
            "total_essential": 25_000.0,
            "total_discretionary": 15_000.0,
            "total_savings": 30_000.0,
            "total_recurring_obligation": 10_000.0,
            "total_social_transfer": 0.0,
            "total_unclassified_cash": 0.0,
            "total_unclassified": 0.0,
            "net": 50_000.0,
            "savings_rate": 37.5,
            "recomputed_at": now,
        })

    async def insert():
        await mongo_db.monthly_summaries.insert_many(summaries)

    asyncio.run(insert())
    return auth_headers


class TestUserWithFinancialHistory:
    def test_assess_computes_both_scores(self, client, user_with_financial_history):
        cons_responses = {
            "gl01_guaranteed_vs_gamble": "sure_1000",
            "gl02_risk_comfort": "not_comfortable",
            "gl03_investment_experience": "not_at_all",
            "gl04_risk_vs_return": "least_risk_least_return",
            "gl05_investment_knowledge": "nothing",
            "gl06_portfolio_loss_reaction": "sell_all",
            "gl12_speculative_investments": "never",
        }
        resp = client.post(
            "/risk-profile/assess",
            json={"tolerance_responses": cons_responses},
            headers=user_with_financial_history,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["tolerance_category"] == "Conservative"
        assert data["capacity_category"] in ("Moderate", "Aggressive")
        assert data["mismatch"] is True
        assert data["used_tolerance_only"] is False
        assert data["binding_constraint"] in ("tolerance", "capacity")


def test_investment_contributions_are_not_emergency_reserves(client, user_with_financial_history, mongo_db):
    first = client.post("/risk-profile/assess", json={"tolerance_responses": VALID_RESPONSES}, headers=user_with_financial_history)
    assert first.status_code == 200
    data = first.json()
    assert data["factor_scores"]["savings_buffer"] is None
    assert data["data_source"]["savings_buffer"] == "none"
    assert "emergency_fund_months" not in data["evidence"]

    async def inflate_investments():
        await mongo_db.monthly_summaries.update_many({}, {"$set": {"total_savings": 999999999}})
    asyncio.run(inflate_investments())
    again = client.post("/risk-profile/assess", json={"tolerance_responses": VALID_RESPONSES}, headers=user_with_financial_history)
    assert again.status_code == 200
    assert again.json()["capacity_score"] == data["capacity_score"]


@pytest.mark.parametrize("liquid,expected", [(0, 0), (180000, 5.14)])
def test_declared_liquidity_uses_statement_essentials_and_obligations(client, user_with_financial_history, liquid, expected):
    response = client.post("/risk-profile/assess", headers=user_with_financial_history, json={
        "tolerance_responses": VALID_RESPONSES,
        "financial_declaration": {
            "monthly_income": 80000, "employment_type": "private",
            "essential_expenses": 1000, "monthly_emi": 0,
            "liquid_savings": liquid, "existing_investments": 99999999,
        },
    })
    assert response.status_code == 200, response.text
    profile = response.json()
    assert profile["evidence"]["emergency_fund_months"] == expected
    assert profile["evidence"]["emergency_monthly_cost"] == 35000
    assert profile["data_source"]["savings_buffer"] == "declared"
    assert profile["confidence"] == "medium"
    assert profile["guidance"]["status"] == "cash_flow_first"
    assert profile["guidance"]["monthly_cash_surplus"] == 0
    assert profile["guidance"]["statement_coverage"]["status"] == "current"


def test_capacity_only_does_not_invent_tolerance(client, auth_headers):
    response = client.post("/risk-profile/assess", headers=auth_headers, json={
        "financial_declaration": {"monthly_income": 50000, "employment_type": "private",
                                  "essential_expenses": 20000, "monthly_emi": 5000, "liquid_savings": 100000},
    })
    assert response.status_code == 200
    profile = response.json()
    assert profile["tolerance_score"] is None
    assert profile["tolerance_category"] is None
    assert profile["used_capacity_only"] is True
    assert profile["final_risk_score"] == profile["capacity_score"]
    assert profile["needs_reassessment"] is True


def test_recomputation_keeps_attitude_answers_and_reassessment_date(client, user_with_financial_history, registered_user):
    from app.api.routes.risk_profile import recompute_profile_from_statements
    response = client.post("/risk-profile/assess", json={"tolerance_responses": VALID_RESPONSES}, headers=user_with_financial_history)
    assert response.status_code == 200
    original = client.get("/risk-profile/me", headers=user_with_financial_history).json()["profile"]
    recomputed = asyncio.run(recompute_profile_from_statements(registered_user[0]["id"]))
    assert recomputed is not None
    current = client.get("/risk-profile/me", headers=user_with_financial_history).json()["profile"]
    assert current["tolerance_responses"] == VALID_RESPONSES
    assert current["tolerance_score"] == 100
    assert current["computed_at"] == original["computed_at"]
    assert current["next_reassessment_due"] == original["next_reassessment_due"]
    assert current["updated_at"] is not None

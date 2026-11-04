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
def user_with_financial_history(mongo_db, auth_headers, registered_user):
    """Seed 4 complete months of financial data for registered_user."""
    user_data, _ = registered_user
    user_id = ObjectId(user_data["id"])
    now = datetime.now(tz=timezone.utc)

    summaries = []
    # 4 complete months with low obligations and substantial savings
    for month in ["2026-01", "2026-02", "2026-03", "2026-04"]:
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

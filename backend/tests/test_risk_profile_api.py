"""
API tests for Risk Profile endpoints:
  - GET  /risk-profile/questionnaire
  - POST /risk-profile/assess
  - GET  /risk-profile/me
"""

import asyncio
from datetime import datetime, timezone
import pytest
from bson import ObjectId


VALID_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "equal_chance_5000",
    "gl02_risk_comfort": "totally_comfortable",
    "gl03_investment_experience": "very_experienced",
    "gl04_risk_vs_return": "above_avg_risk_above_avg_return",
    "gl05_investment_knowledge": "extensive",
    "gl06_portfolio_loss_reaction": "buy_more",
    "gl07_income_stability": "very_stable",
    "gl08_time_horizon": "over_10_years",
    "gl09_insurance_coverage": "more_than_adequate",
    "gl10_emergency_fund": "over_6_months",
    "gl11_borrow_to_invest": "strongly_agree",
    "gl12_speculative_investments": "frequently",
    "gl13_life_stage": "early_career_no_dependents",
}


# ── Questionnaire Tests ───────────────────────────────────────────────────────

class TestQuestionnaireEndpoint:
    def test_questionnaire_public_shape(self, client):
        resp = client.get("/risk-profile/questionnaire")
        assert resp.status_code == 200
        data = resp.json()
        assert "version" in data
        assert "questions" in data
        assert len(data["questions"]) == 13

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


# ── Insufficient Data (New User with No Statements) ───────────────────────────

class TestNewUserFlow:
    def test_me_returns_not_yet_assessed(self, client, auth_headers):
        """New user without profile gets 200 with has_profile=False (not 404)."""
        resp = client.get("/risk-profile/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_profile"] is False
        assert data["profile"] is None

    def test_assess_with_no_statements_surfaces_insufficient_data(self, client, auth_headers):
        """User with no transaction history gets tolerance scored, but capacity is insufficient_data."""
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

        # Now GET /me returns the created profile
        me_resp = client.get("/risk-profile/me", headers=auth_headers)
        assert me_resp.status_code == 200
        me_data = me_resp.json()
        assert me_data["has_profile"] is True
        assert me_data["profile"]["final_category"] == "Aggressive"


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
        # Conservative tolerance questionnaire answers
        cons_responses = {
            "gl01_guaranteed_vs_gamble": "sure_1000",
            "gl02_risk_comfort": "not_comfortable",
            "gl03_investment_experience": "not_at_all",
            "gl04_risk_vs_return": "least_risk_least_return",
            "gl05_investment_knowledge": "nothing",
            "gl06_portfolio_loss_reaction": "sell_all",
            "gl07_income_stability": "very_unstable",
            "gl08_time_horizon": "under_1_year",
            "gl09_insurance_coverage": "none",
            "gl10_emergency_fund": "none",
            "gl11_borrow_to_invest": "strongly_disagree",
            "gl12_speculative_investments": "never",
            "gl13_life_stage": "near_retirement_dependents",
        }
        resp = client.post(
            "/risk-profile/assess",
            json={"tolerance_responses": cons_responses},
            headers=user_with_financial_history,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["tolerance_category"] == "Conservative"
        # User has high savings (total 120k / 25k = 4.8 months -> Moderate), low debt (10k / 80k = 12.5% -> Aggressive), stable income
        assert data["capacity_category"] in ("Moderate", "Aggressive")
        # Reconciliation: 50/50 blend between 0 (Conservative) and high capacity -> Moderate
        assert data["final_category"] == "Moderate"
        assert data["mismatch"] is True
        assert data["used_tolerance_only"] is False

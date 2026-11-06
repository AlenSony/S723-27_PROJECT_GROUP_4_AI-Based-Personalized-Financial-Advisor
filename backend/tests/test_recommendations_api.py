"""
Integration tests for the Personalized Recommendations API endpoint.

Tests:
  - Authentication requirement (401 without token)
  - Full recommendation generation in demo mode (200 with schema compliance)
  - Caching behavior (repeated requests within TTL)
  - Live suitability patching in GET /market-analysis/tickers/{symbol}
  - Personalized responses when a user completes the risk questionnaire
"""

import pytest


MAX_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "equal_chance_5000",
    "gl02_risk_comfort": "totally_comfortable",
    "gl03_investment_experience": "very_experienced",
    "gl04_risk_vs_return": "above_avg_risk_above_avg_return",
    "gl05_investment_knowledge": "extensive",
    "gl06_portfolio_loss_reaction": "buy_more",
    "gl12_speculative_investments": "frequently",
}

AGGRESSIVE_DECLARATION = {
    "monthly_income": 150000.0,
    "employment_type": "govt",
    "essential_expenses": 25000.0,
    "monthly_emi": 0.0,
    "liquid_savings": 400000.0,
    "existing_investments": 500000.0,
    "dependents": 0,
    "has_health_insurance": True,
    "has_life_insurance": True,
    "age": 27,
}


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    """Ensure tests run in demo mode so no real network requests are made."""
    monkeypatch.setenv("INVESTMENT_ANALYSIS_DEMO_MODE", "true")
    monkeypatch.setenv("MARKET_DATA_DEMO_MODE", "true")
    import app.services.market_data_service as mds
    import app.services.investment_analysis_service as ias

    mds._provider_instance = None
    mds._DEMO_HISTORY_CACHE.clear()
    ias._scan_cache = ias._ScanCache()
    yield
    mds._provider_instance = None
    mds._DEMO_HISTORY_CACHE.clear()
    ias._scan_cache = ias._ScanCache()


class TestRecommendationsAPI:
    def test_recommendations_requires_auth(self, client):
        resp = client.get("/market-analysis/recommendations")
        assert resp.status_code == 401

    def test_recommendations_authenticated_default(self, client, auth_headers):
        resp = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()

        # Validate top-level schema
        assert "user_id" in data
        assert "surplus" in data
        assert "regime" in data
        assert "allocation" in data
        assert "recommendations" in data
        assert "non_equity_guidance" in data
        assert "narrative" in data
        assert "warnings" in data
        assert "disclaimer" in data

        # Validate recommendations structure
        recs = data["recommendations"]
        assert isinstance(recs, list)
        if recs:
            first = recs[0]
            assert "symbol" in first
            assert "name" in first
            assert "personalized_score" in first
            assert "opportunity_score" in first
            assert "rank" in first
            assert first["rank"] == 1

        # Default user has no risk profile -> warnings should mention it
        assert data["has_risk_profile"] is False
        assert any("risk profile" in w.lower() for w in data["warnings"])

    def test_recommendations_caching(self, client, auth_headers):
        resp1 = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert resp1.status_code == 200
        data1 = resp1.json()

        resp2 = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert resp2.status_code == 200
        data2 = resp2.json()

        assert data1["generated_at"] == data2["generated_at"]

    def test_recommendations_with_risk_profile(self, client, auth_headers, registered_user):
        user_data, _ = registered_user
        user_id = user_data["id"]

        # Submit questionnaire + financial declaration to create an Aggressive risk profile
        assess_resp = client.post(
            "/risk-profile/assess",
            json={
                "financial_declaration": AGGRESSIVE_DECLARATION,
                "tolerance_responses": MAX_RESPONSES,
            },
            headers=auth_headers,
        )
        assert assess_resp.status_code == 200

        # Invalidate cache so fresh run uses the profile
        import asyncio
        from app.db.recommendations_repository import invalidate_cache
        asyncio.run(invalidate_cache(user_id))

        resp = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()

        assert data["has_risk_profile"] is True
        assert data["risk_category_used"] == "Aggressive"

        recs = data["recommendations"]
        if recs:
            assert recs[0]["suitability_status"] in ("suitable", "caution", "unsuitable")

    def test_ticker_detail_suitability_patching(self, client, auth_headers):
        # 1. Before questionnaire: suitability_status is 'unavailable'
        resp1 = client.get("/market-analysis/tickers/RELIANCE.NS", headers=auth_headers)
        assert resp1.status_code == 200
        data1 = resp1.json()
        assert data1["suitability_status"] == "unavailable"

        # 2. Complete risk questionnaire
        assess_resp = client.post(
            "/risk-profile/assess",
            json={
                "financial_declaration": AGGRESSIVE_DECLARATION,
                "tolerance_responses": MAX_RESPONSES,
            },
            headers=auth_headers,
        )
        assert assess_resp.status_code == 200

        # 3. After questionnaire: suitability_status is patched to 'assessed'
        resp2 = client.get("/market-analysis/tickers/RELIANCE.NS", headers=auth_headers)
        assert resp2.status_code == 200
        data2 = resp2.json()
        assert data2["suitability_status"] == "assessed"
        assert len(data2["suitability_notes"]) > 0

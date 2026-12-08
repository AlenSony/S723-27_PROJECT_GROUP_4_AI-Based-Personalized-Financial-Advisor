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
    def test_all_profiles_refresh_eligibility_and_allocation(self, client, auth_headers, monkeypatch):
        from unittest.mock import AsyncMock, Mock
        from app.services import personalized_recommendations_service as service
        from app.services import recommendation_engine as engine

        profile = {"final_category": "Conservative", "confidence": "high"}
        monkeypatch.setattr(service, "get_current_risk_profile",
                            AsyncMock(side_effect=lambda _: dict(profile)))
        monkeypatch.setattr(service, "get_monthly_summaries", AsyncMock(return_value=[
            {"month": f"2026-0{month}", "total_income": 100000,
             "total_essential": 20000, "total_recurring_obligation": 10000,
             "total_discretionary": 15000, "total_savings": 30000,
             "is_partial_month": False}
            for month in (7, 8, 9)
        ]))
        monkeypatch.setattr(service, "get_latest_scan_snapshot", AsyncMock(return_value={
            "completed_at": "2026-10-01T00:00:00Z",
            "candidates": [
                {"symbol": level, "name": level, "risk_level": level,
                 "opportunity_score": 80, "bucket": "Large-Cap Equity"}
                for level in ("low", "moderate", "high", "very_high", "unavailable")
            ],
        }))
        provider = Mock()
        provider.get_history.return_value = ([], None)
        monkeypatch.setattr(service, "get_market_data_provider", lambda: provider)
        monkeypatch.setattr(engine, "_generate_narrative", engine._generate_narrative_fallback)

        # Reuse the same authenticated account and scan to exercise cache invalidation.
        cases = [
            ("Conservative", ["low", "moderate"], [25, 5, 60, 10]),
            ("Moderate", ["low", "moderate", "high"], [40, 15, 35, 10]),
            ("Aggressive", ["low", "moderate", "high", "very_high"], [50, 25, 15, 10]),
            ("Conservative", ["low", "moderate"], [25, 5, 60, 10]),
        ]
        for category, levels, weights in cases:
            profile["final_category"] = category
            response = client.get("/market-analysis/recommendations", headers=auth_headers)
            assert response.status_code == 200
            data = response.json()
            assert data["risk_category_used"] == category
            assert data["has_risk_profile"] is True
            recs = data["recommendations"]
            assert [r["symbol"] for r in recs] == levels
            assert [r["rank"] for r in recs] == list(range(1, len(levels) + 1))
            assert recs[-1]["suitability_status"] == "caution"
            assert all(r["suitability_status"] == "suitable" for r in recs[:-1])
            allocation = data["allocation"]
            assert allocation["risk_category_used"] == category
            assert [a["weight_pct"] for a in allocation["allocations"]] == weights
            assert allocation["total_monthly"] > 0
            assert sum(a["monthly_amount"] for a in allocation["allocations"]) == pytest.approx(
                allocation["total_monthly"])
            cached = client.get("/market-analysis/recommendations", headers=auth_headers).json()
            assert cached["generated_at"] == data["generated_at"]
            assert cached["recommendations"] == recs

    def test_cached_result_rechecks_verification_flags(self, client, auth_headers, monkeypatch):
        from unittest.mock import AsyncMock
        profile = {"final_category": "Aggressive", "confidence": "high"}
        reader = AsyncMock(side_effect=lambda _: dict(profile))
        monkeypatch.setattr("app.services.personalized_recommendations_service.get_current_risk_profile", reader)
        first = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert first.status_code == 200
        assert first.json()["recommendations"]

        # Same category; changed financial verification must invalidate the result.
        profile["guidance"] = {"status": "verify_finances", "message": "Verify your income."}
        second = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert second.status_code == 200
        assert second.json()["recommendations"] == []
        assert "Verify your income" in second.json()["narrative"]
        assert second.json()["generated_at"] != first.json()["generated_at"]

        profile["guidance"] = {"status": "plan_goals"}
        recovered = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert recovered.status_code == 200
        assert recovered.json()["recommendations"]
        assert not any("Investment planning paused" in w for w in recovered.json()["warnings"])

    def test_cached_result_respects_changed_goal_with_same_risk_category(self, client, auth_headers, monkeypatch):
        from unittest.mock import AsyncMock
        profile = {"final_category": "Aggressive", "goals": []}
        monkeypatch.setattr("app.services.personalized_recommendations_service.get_current_risk_profile",
                            AsyncMock(side_effect=lambda _: dict(profile)))
        first = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert first.status_code == 200
        assert first.json()["risk_category_used"] == "Aggressive"
        profile["goals"] = [{"horizon_years": 1, "effective_category": "Conservative"}]
        second = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert second.status_code == 200
        assert second.json()["risk_category_used"] == "Conservative"
        assert second.json()["allocation"]["risk_category_used"] == "Conservative"

    def test_profile_read_failure_does_not_serve_cached_advice(self, client, auth_headers, monkeypatch):
        from unittest.mock import AsyncMock
        assert client.get("/market-analysis/recommendations", headers=auth_headers).status_code == 200
        monkeypatch.setattr("app.services.personalized_recommendations_service.get_current_risk_profile",
                            AsyncMock(side_effect=RuntimeError("Database unavailable")))
        assert client.get("/market-analysis/recommendations", headers=auth_headers).status_code == 503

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
        # Warm the cache before the user completes the questionnaire.
        before = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert before.status_code == 200
        assert before.json()["has_risk_profile"] is False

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

        resp = client.get("/market-analysis/recommendations", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()

        assert data["has_risk_profile"] is True
        assert data["risk_category_used"] == "Aggressive"
        assert data["generated_at"] != before.json()["generated_at"]
        # No recent financial evidence: the profile must request verification.
        assert data["allocation"]["total_monthly"] == 0
        assert data["recommendations"] == []
        assert any("Investment planning paused" in w for w in data["warnings"])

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

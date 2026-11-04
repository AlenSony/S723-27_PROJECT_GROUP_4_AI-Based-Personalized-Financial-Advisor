"""
Tests for the Investment Analysis module.

Covers:
- Technical indicator calculations (pure functions, no network)
- Scoring engine (deterministic, no network)
- API endpoints (mongomock, mocked provider)
- Edge cases: insufficient data, missing fundamentals, invalid prices
"""

import math
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

import pytest

# ── Technical analysis tests ─────────────────────────────────────────────────

from app.services.technical_analysis import (
    compute_sma,
    compute_rsi,
    compute_annualised_volatility,
    compute_period_return,
    compute_all_indicators,
)


class TestSMA:
    def test_basic_sma(self):
        prices = [float(i) for i in range(1, 21)]  # 1..20
        result = compute_sma(prices, 20)
        assert result == pytest.approx(10.5, rel=1e-4)

    def test_insufficient_data_returns_none(self):
        prices = [10.0, 11.0, 12.0]
        assert compute_sma(prices, 20) is None

    def test_sma_uses_last_n(self):
        prices = [1.0] * 30 + [100.0] * 20
        result = compute_sma(prices, 20)
        assert result == pytest.approx(100.0, rel=1e-4)

    def test_empty_list_returns_none(self):
        assert compute_sma([], 20) is None

    def test_single_element_period_1(self):
        result = compute_sma([42.0], 1)
        assert result == pytest.approx(42.0)


class TestRSI:
    def _flat_prices(self, n=30, base=100.0):
        """Flat price series → RSI should be 50 (no gains/losses)."""
        return [base] * n

    def _rising_prices(self, n=30, start=100.0, step=1.0):
        return [start + i * step for i in range(n)]

    def test_insufficient_data_returns_none(self):
        assert compute_rsi([100.0] * 10) is None

    def test_flat_prices_rsi_undefined_handled(self):
        # All changes are zero → avg_loss = 0 → RSI should be 100
        prices = self._flat_prices(30)
        result = compute_rsi(prices)
        assert result == pytest.approx(100.0, rel=1e-2)

    def test_rising_prices_high_rsi(self):
        prices = self._rising_prices(30)
        result = compute_rsi(prices)
        assert result is not None
        assert result > 70.0

    def test_falling_prices_low_rsi(self):
        prices = [100.0 - i for i in range(30)]
        result = compute_rsi(prices)
        assert result is not None
        assert result < 30.0

    def test_rsi_in_range(self):
        import random
        rng = random.Random(42)
        prices = [100.0]
        for _ in range(50):
            prices.append(max(1.0, prices[-1] * (1 + rng.gauss(0, 0.02))))
        result = compute_rsi(prices)
        assert result is not None
        assert 0 <= result <= 100


class TestVolatility:
    def test_insufficient_data_returns_none(self):
        assert compute_annualised_volatility([100.0] * 5) is None

    def test_flat_prices_near_zero_volatility(self):
        prices = [100.0] * 60
        result = compute_annualised_volatility(prices)
        assert result is not None
        assert result == pytest.approx(0.0, abs=1e-10)

    def test_volatile_series_returns_positive(self):
        import random
        rng = random.Random(7)
        prices = [100.0]
        for _ in range(60):
            prices.append(max(1.0, prices[-1] * (1 + rng.gauss(0, 0.03))))
        result = compute_annualised_volatility(prices)
        assert result is not None
        assert result > 0

    def test_zero_price_returns_none(self):
        prices = [100.0] * 10 + [0.0] * 50
        result = compute_annualised_volatility(prices)
        assert result is None


class TestPeriodReturn:
    def test_basic_return(self):
        prices = [100.0] * 21
        prices[-1] = 110.0
        result = compute_period_return(prices, 21)
        assert result == pytest.approx(10.0, rel=1e-4)

    def test_insufficient_data_returns_none(self):
        assert compute_period_return([100.0, 110.0], 22) is None

    def test_zero_start_price_returns_none(self):
        prices = [0.0] + [100.0] * 21
        result = compute_period_return(prices, 22)
        assert result is None

    def test_negative_return(self):
        prices = [100.0] * 22
        prices[-1] = 80.0
        result = compute_period_return(prices, 22)
        assert result == pytest.approx(-20.0, rel=1e-4)


class TestComputeAllIndicators:
    def test_empty_input(self):
        result = compute_all_indicators([])
        assert result["observations_used"] == 0
        assert result["sma_20"] is None
        assert result["rsi_14"] is None

    def test_none_filtered_out(self):
        prices = [None, 100.0, None, 110.0, None]
        result = compute_all_indicators(prices)
        assert result["observations_used"] == 2

    def test_non_finite_filtered_out(self):
        prices = [float("nan"), 100.0, float("inf"), 110.0]
        result = compute_all_indicators(prices)
        assert result["observations_used"] == 2

    def test_sufficient_data_computes_indicators(self):
        import random
        rng = random.Random(1)
        prices = [100.0]
        for _ in range(260):
            prices.append(max(1.0, prices[-1] * (1 + rng.gauss(0.0003, 0.012))))
        result = compute_all_indicators(prices)
        assert result["sma_20"] is not None
        assert result["sma_50"] is not None
        assert result["sma_200"] is not None
        assert result["rsi_14"] is not None
        assert result["price_change_3m_pct"] is not None


# ── Scoring engine tests ─────────────────────────────────────────────────────

from app.services.scoring_engine import (
    compute_opportunity_score,
    classify_risk_level,
    MODEL_VERSION,
)


class TestOpportunityScore:
    def test_no_inputs_returns_insufficient(self):
        result = compute_opportunity_score()
        assert result["total_score"] is None
        assert result["sufficient_data"] is False

    def test_two_valid_inputs_produces_score(self):
        result = compute_opportunity_score(rsi_14=50.0, above_sma_50=True)
        assert result["total_score"] is not None
        assert 0 <= result["total_score"] <= 100
        assert result["sufficient_data"] is True

    def test_model_version_present(self):
        result = compute_opportunity_score(rsi_14=50.0)
        assert result["model_version"] == MODEL_VERSION

    def test_negative_pe_scores_zero_component(self):
        result = compute_opportunity_score(
            rsi_14=50.0,
            above_sma_50=True,
            pe_ratio=-5.0,  # loss-making company
        )
        pe_component = next(c for c in result["components"] if c["name"] == "pe_ratio")
        assert pe_component["value"] == 0.0

    def test_overbought_rsi_lower_score(self):
        result_high = compute_opportunity_score(rsi_14=80.0, above_sma_50=True)
        result_low = compute_opportunity_score(rsi_14=25.0, above_sma_50=True)
        # Oversold RSI should yield higher score (contrarian)
        assert result_low["total_score"] > result_high["total_score"]

    def test_all_inputs_present(self):
        result = compute_opportunity_score(
            rsi_14=45.0,
            above_sma_50=True,
            above_sma_200=True,
            price_change_3m_pct=8.0,
            pe_ratio=20.0,
            dividend_yield=0.025,
        )
        assert result["sufficient_data"] is True
        assert result["total_score"] is not None
        assert result["missing_inputs"] == []

    def test_score_clamped_to_100(self):
        result = compute_opportunity_score(
            rsi_14=10.0,       # extreme oversold
            above_sma_50=True,
            above_sma_200=True,
            price_change_3m_pct=50.0,
            pe_ratio=10.0,     # very cheap
            dividend_yield=0.08,  # max yield
        )
        assert result["total_score"] <= 100.0

    def test_missing_inputs_listed(self):
        result = compute_opportunity_score(rsi_14=50.0, above_sma_50=True)
        assert "above_sma_200" in result["missing_inputs"]
        assert "pe_ratio" in result["missing_inputs"]


class TestClassifyRiskLevel:
    def test_none_returns_unavailable(self):
        assert classify_risk_level(None) == "unavailable"

    def test_low_volatility(self):
        assert classify_risk_level(0.10) == "low"

    def test_moderate_volatility(self):
        assert classify_risk_level(0.20) == "moderate"

    def test_high_volatility(self):
        assert classify_risk_level(0.32) == "high"

    def test_very_high_volatility(self):
        assert classify_risk_level(0.50) == "very_high"

    def test_nan_returns_unavailable(self):
        assert classify_risk_level(float("nan")) == "unavailable"


# ── API endpoint tests ────────────────────────────────────────────────────────

@pytest.fixture
def demo_env(monkeypatch):
    """Enable demo mode so tests don't need a network connection."""
    monkeypatch.setenv("MARKET_DATA_DEMO_MODE", "true")
    # Reset the provider singleton so it picks up the new env var
    import app.services.market_data_service as mds
    mds._provider_instance = None
    yield
    mds._provider_instance = None


@pytest.fixture
def authed_client(client, auth_headers):
    """Return (TestClient, auth_headers) for authenticated requests."""
    return client, auth_headers


class TestMarketAnalysisAPI:
    """Integration tests against the FastAPI TestClient with demo mode."""

    def test_overview_requires_auth(self, client):
        resp = client.get("/market-analysis/overview")
        assert resp.status_code == 401

    def test_candidates_requires_auth(self, client):
        resp = client.get("/market-analysis/candidates")
        assert resp.status_code == 401

    def test_overview_authenticated(self, client, auth_headers, demo_env):
        # Reset the scan cache so we get a fresh result in demo mode
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get("/market-analysis/overview", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "scan_status" in data
        assert "is_demo_mode" in data
        assert data["is_demo_mode"] is True
        assert "market_regime_available" in data
        assert data["market_regime_available"] is True

    def test_candidates_returns_list(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get("/market-analysis/candidates?limit=10&offset=0", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "candidates" in data
        assert isinstance(data["candidates"], list)
        assert "total" in data
        assert "limit" in data
        assert data["limit"] == 10

    def test_candidates_search_filter(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get(
            "/market-analysis/candidates?search=TCS&limit=10",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        for c in data["candidates"]:
            assert "TCS" in c["symbol"].upper() or "TCS" in c["name"].upper()

    def test_candidates_pagination(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp1 = client.get("/market-analysis/candidates?limit=2&offset=0", headers=auth_headers)
        resp2 = client.get("/market-analysis/candidates?limit=2&offset=2", headers=auth_headers)
        assert resp1.status_code == 200
        assert resp2.status_code == 200
        symbols1 = [c["symbol"] for c in resp1.json()["candidates"]]
        symbols2 = [c["symbol"] for c in resp2.json()["candidates"]]
        # Pages should not overlap (assuming more than 4 candidates in demo)
        assert set(symbols1).isdisjoint(set(symbols2)) or len(symbols1) < 2

    def test_ticker_detail_known_symbol(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get("/market-analysis/tickers/RELIANCE.NS", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "RELIANCE.NS"
        assert "score" in data
        assert "technicals" in data
        assert "suitability_status" in data
        assert data["suitability_status"] == "unavailable"

    def test_ticker_detail_unknown_symbol(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get("/market-analysis/tickers/NOTREAL.NS", headers=auth_headers)
        assert resp.status_code == 404

    def test_ticker_history_valid(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get(
            "/market-analysis/tickers/TCS.NS/history?period=1mo",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "TCS.NS"
        assert "observations" in data
        assert isinstance(data["observations"], list)
        assert len(data["observations"]) > 0

    def test_ticker_history_invalid_period(self, client, auth_headers, demo_env):
        resp = client.get(
            "/market-analysis/tickers/TCS.NS/history?period=99y",
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_compare_two_symbols(self, client, auth_headers, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.post(
            "/market-analysis/compare",
            json={"symbols": ["RELIANCE.NS", "TCS.NS"]},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "symbols" in data
        assert "fields" in data
        assert len(data["fields"]) > 0

    def test_compare_too_many_symbols(self, client, auth_headers, demo_env):
        resp = client.post(
            "/market-analysis/compare",
            json={"symbols": ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"]},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_compare_duplicate_symbols_rejected(self, client, auth_headers, demo_env):
        resp = client.post(
            "/market-analysis/compare",
            json={"symbols": ["RELIANCE.NS", "RELIANCE.NS"]},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_scan_status_endpoint(self, client, auth_headers, demo_env):
        resp = client.get("/market-analysis/scan-status", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert "is_demo_mode" in data

    def test_overview_is_demo_mode_warning(self, client, auth_headers, demo_env):
        """Demo mode must advertise itself in the response."""
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get("/market-analysis/overview", headers=auth_headers)
        data = resp.json()
        assert data["is_demo_mode"] is True
        # A demo warning must appear somewhere
        demo_warns = [w for w in data.get("warnings", []) if "DEMO" in w.upper() or "illustrative" in w.lower()]
        assert len(demo_warns) > 0

    def test_candidates_no_score_field_is_null_not_zero(self, client, auth_headers, demo_env):
        """Unavailable opportunity scores must be null, never 0."""
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        resp = client.get("/market-analysis/candidates?limit=50", headers=auth_headers)
        assert resp.status_code == 200
        for c in resp.json()["candidates"]:
            if c["opportunity_score"] == 0:
                pytest.fail(
                    f"Candidate {c['symbol']} has opportunity_score=0; "
                    "unavailable scores must be null."
                )

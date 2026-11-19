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
# ── Phase 1 Correctness Tests (B1–B6) ────────────────────────────────────────

class TestPhase1Correctness:
    """Tests covering B1 through B6 fixes."""

    def test_b1_demo_benchmark_is_nsei_not_reliance(self, demo_env):
        import app.services.investment_analysis_service as ias
        ias._scan_cache = ias._ScanCache()

        scan = ias.run_market_scan(force=True)
        benchmark = scan["benchmark"]
        assert benchmark["symbol"] == "^NSEI"
        assert "NIFTY 50" in benchmark["name"]
        assert benchmark["latest_value"] == pytest.approx(24350.75)
        assert benchmark["latest_value"] != pytest.approx(2850.40)

        # Verify ^INDIAVIX is also available in demo provider but not in equity candidate scan list
        from app.services.market_data_service import get_market_data_provider, get_supported_demo_symbols
        provider = get_market_data_provider()
        vix_quote = provider.get_quote("^INDIAVIX")
        assert vix_quote.symbol == "^INDIAVIX"
        assert vix_quote.price == pytest.approx(14.25)
        assert "^NSEI" not in get_supported_demo_symbols()
        assert "^INDIAVIX" not in get_supported_demo_symbols()

    def test_b2_demo_history_anchored_to_today_and_ends_at_quote_price(self, demo_env):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        from app.services.market_data_service import (
            get_market_data_provider,
            is_nse_trading_day,
            IST,
        )

        provider = get_market_data_provider()
        for sym in ("RELIANCE.NS", "TCS.NS", "^NSEI"):
            quote = provider.get_quote(sym)
            bars, _ = provider.get_history(sym, period="1y")
            assert len(bars) == 252
            # Must end at exact demo quote price
            assert bars[-1].close == pytest.approx(quote.price, abs=1e-2)
            # Dates must be business days (no weekends) and anchored near today
            last_bar_date = date.fromisoformat(bars[-1].date)
            today_ist = datetime.now(tz=IST).date()
            assert (today_ist - last_bar_date).days <= 5
            for b in bars:
                d = date.fromisoformat(b.date)
                assert d.weekday() < 5
                assert is_nse_trading_day(d)
                assert b.low <= b.open <= b.high
                assert b.low <= b.close <= b.high

    def test_b3_universe_json_loaded_and_hdfc_excluded(self, monkeypatch):
        monkeypatch.setenv("MARKET_DATA_DEMO_MODE", "false")
        monkeypatch.delenv("MARKET_UNIVERSE_SYMBOLS", raising=False)
        import app.services.investment_analysis_service as ias

        universe = ias._get_universe()
        assert "HDFC.NS" not in universe
        assert len(universe) >= 40
        assert "RELIANCE.NS" in universe
        assert "HDFCBANK.NS" in universe

        # NSE/CML/70875 renamed TATAMOTORS to TMPV from 2025-10-24.
        assert "TATAMOTORS.NS" not in universe
        assert universe.count("TMPV.NS") == 1

        meta = ias.get_universe_metadata()
        assert "HDFC.NS" not in meta
        assert meta["RELIANCE.NS"]["sector"] == "Energy"
        assert meta["RELIANCE.NS"]["bucket"] == "Large-Cap Equity"
        assert "TATAMOTORS.NS" not in meta
        assert meta["TMPV.NS"]["name"] == "Tata Motors Passenger Vehicles Ltd"
        assert meta["TMPV.NS"]["sector"] == "Consumer Cyclical"
        assert meta["TMPV.NS"]["bucket"] == "Large-Cap Equity"

        # Env override still works and strips HDFC.NS if accidentally passed
        monkeypatch.setenv("MARKET_UNIVERSE_SYMBOLS", "TCS.NS, infy.ns, HDFC.NS")
        assert ias._get_universe() == ["TCS.NS", "INFY.NS"]

    def test_b4_yfinance_single_info_call_exchange_and_dividend_yield(self, monkeypatch):
        import pandas as pd
        from app.services.market_data_service import (
            YFinanceProvider,
            _normalise_dividend_yield_unit,
            _resolve_exchange,
        )

        # 1. Exchange operator-precedence fix
        assert _resolve_exchange({"exchange": "NSI"}, "^NSEI") == "NSI"
        assert _resolve_exchange({}, "^NSEI") == "UNKNOWN"
        assert _resolve_exchange({}, "RELIANCE.NS") == "NS"
        assert _resolve_exchange({"exchange": "NSE"}, "RELIANCE.NS") == "NSE"

        # 2. Defensive dividend yield unit normalization (decimal vs percent)
        assert _normalise_dividend_yield_unit(0.018, None) == pytest.approx(0.018)
        assert _normalise_dividend_yield_unit(1.8, None) == pytest.approx(0.018)
        assert _normalise_dividend_yield_unit(1.8, 0.018) == pytest.approx(0.018)
        assert _normalise_dividend_yield_unit(None, 0.025) == pytest.approx(0.025)
        assert _normalise_dividend_yield_unit(None, None) is None

        # 3. Single ticker.info call across get_quote + get_history + get_fundamentals
        info_call_count = {"count": 0}

        class FakeTicker:
            def __init__(self, symbol):
                self.symbol = symbol

            @property
            def info(self):
                info_call_count["count"] += 1
                return {
                    "regularMarketPrice": 2500.0,
                    "previousClose": 2480.0,
                    "exchange": "NSI" if self.symbol == "^NSEI" else "NSI",
                    "currency": "INR",
                    "longName": f"Fake {self.symbol}",
                    "dividendYield": 1.8,  # percentage format from recent yfinance
                    "trailingPE": 22.0,
                    "priceToBook": 3.5,
                }

            def history(self, period="1y", auto_adjust=False):
                idx = pd.date_range("2026-01-01", periods=30, freq="B")
                return pd.DataFrame(
                    {
                        "Open": [2400.0] * 30,
                        "High": [2510.0] * 30,
                        "Low": [2390.0] * 30,
                        "Close": [2500.0] * 30,
                        "Adj Close": [2500.0] * 30,
                        "Volume": [1000000] * 30,
                    },
                    index=idx,
                )

        import sys
        fake_yf = MagicMock()
        fake_yf.Ticker.side_effect = FakeTicker
        monkeypatch.setitem(sys.modules, "yfinance", fake_yf)

        provider = YFinanceProvider(info_cache_ttl=300)
        q = provider.get_quote("^NSEI")
        bars, curr = provider.get_history("^NSEI", period="1y")
        fund = provider.get_fundamentals("^NSEI")

        assert q.exchange == "NSI"
        assert curr == "INR"
        assert len(bars) == 30
        assert fund.dividend_yield == pytest.approx(0.018)
        assert info_call_count["count"] == 1

    def test_b5_stale_detection_and_nse_market_hours(self):
        from datetime import datetime, timedelta
        from app.services.market_data_service import (
            IST,
            is_nse_market_open,
            is_data_stale,
        )
        from app.services.investment_analysis_service import _assess_data_quality
        from app.models.market_analysis import DataQuality

        # Wednesday 2026-11-04 11:00 IST -> Market is open
        wed_open = datetime(2026, 11, 4, 11, 0, tzinfo=IST)
        assert is_nse_market_open(wed_open) is True

        # Quote from 10 minutes ago during market hours -> fresh
        fresh_ts = wed_open - timedelta(minutes=10)
        assert is_data_stale(fresh_ts, now=wed_open) is False

        # Quote from 2 hours ago during market hours -> stale
        old_ts = wed_open - timedelta(hours=2)
        assert is_data_stale(old_ts, now=wed_open) is True

        # Holiday (2026-11-10 Diwali-Balipratipada) at 11:00 IST -> Market is closed
        holiday_dt = datetime(2026, 11, 10, 11, 0, tzinfo=IST)
        assert is_nse_market_open(holiday_dt) is False

        # Quote from Monday 2026-11-09 15:25 IST checked on Tuesday holiday -> fresh (matches last close)
        mon_close_ts = datetime(2026, 11, 9, 15, 25, tzinfo=IST)
        assert is_data_stale(mon_close_ts, now=holiday_dt) is False

        # Quote from Friday 2026-11-06 checked on Tuesday holiday (after Monday session closed) -> stale
        fri_close_ts = datetime(2026, 11, 6, 15, 25, tzinfo=IST)
        assert is_data_stale(fri_close_ts, now=holiday_dt) is True

        # _assess_data_quality returns DataQuality.STALE when is_stale=True
        dq = _assess_data_quality(n_bars=252, has_fundamentals=True, warnings=[], is_stale=True)
        assert dq == DataQuality.STALE

    def test_b6_pe_and_dividend_yield_passed_to_suitability_in_ranking(self):
        from app.services.recommendation_engine import _rank_candidates
        from app.services.portfolio_engine import compute_allocation

        allocation = compute_allocation("Moderate", "Bull", 20000.0, "adequate")
        candidates = [
            {
                "symbol": "HIGHPE.NS",
                "name": "High PE Corp",
                "opportunity_score": 72.0,
                "risk_level": "moderate",
                "sector": "Information Technology",
                "latest_price": 1500.0,
                "price_change_pct": 1.2,
                "pe_ratio": 55.0,
                "dividend_yield": 0.045,
                "key_signals": [],
            }
        ]
        ranked = _rank_candidates(candidates, "Moderate", allocation)
        assert len(ranked) == 1
        notes = ranked[0]["suitability_notes"]
        assert any("P/E ratio (55.0) is elevated" in n for n in notes)
        assert any("Dividend yield (4.5%) is above average" in n for n in notes)
# ── Phase 2 Speed, Caching & Persistence Tests (S1–S3) ──────────────────────

class TestPhase2SpeedAndPersistence:
    """Tests covering batch history, multi-tier caching, per-user rate limit, and MongoDB snapshot fallback."""

    def test_s1_batch_history_download_and_multi_tier_cache(self, monkeypatch):
        import sys
        import pandas as pd
        from app.services.market_data_service import YFinanceProvider

        download_calls = {"count": 0}
        info_calls = {"count": 0}

        def fake_download(tickers, period="1y", group_by="ticker", auto_adjust=False, threads=True, progress=False):
            download_calls["count"] += 1
            idx = pd.date_range("2026-01-01", periods=40, freq="B")
            frames = {}
            for sym in tickers:
                frames[sym] = pd.DataFrame(
                    {
                        "Open": [1000.0] * 40,
                        "High": [1020.0] * 40,
                        "Low": [990.0] * 40,
                        "Close": [1010.0] * 40,
                        "Adj Close": [1010.0] * 40,
                        "Volume": [500000] * 40,
                    },
                    index=idx,
                )
            return pd.concat(frames, axis=1)

        class FakeTicker:
            def __init__(self, symbol):
                self.symbol = symbol
                self.fast_info = {
                    "lastPrice": 1015.0,
                    "previousClose": 1000.0,
                    "exchange": "NSI",
                    "currency": "INR",
                }

            @property
            def info(self):
                info_calls["count"] += 1
                return {
                    "regularMarketPrice": 1015.0,
                    "previousClose": 1000.0,
                    "exchange": "NSI",
                    "currency": "INR",
                    "longName": f"Company {self.symbol}",
                    "trailingPE": 20.0,
                    "dividendYield": 0.015,
                    "sector": "Information Technology",
                }

        fake_yf = MagicMock()
        fake_yf.download.side_effect = fake_download
        fake_yf.Ticker.side_effect = FakeTicker
        monkeypatch.setitem(sys.modules, "yfinance", fake_yf)

        provider = YFinanceProvider(info_cache_ttl=86400, quote_open_ttl=120, quote_closed_ttl=3600, history_ttl=3600)
        syms = ["TCS.NS", "INFY.NS", "^NSEI"]

        # 1st batch call triggers yf.download once for all 3 symbols
        res1 = provider.get_batch_history(syms, period="1y")
        assert download_calls["count"] == 1
        assert set(res1.keys()) == set(syms)
        assert len(res1["TCS.NS"][0]) == 40

        # 2nd batch call or individual get_history hits cache (0 new downloads)
        res2 = provider.get_batch_history(syms, period="1y")
        bars_tcs, _ = provider.get_history("TCS.NS", period="1y")
        assert download_calls["count"] == 1
        assert len(bars_tcs) == 40

        # Fundamentals + quote hit info once per symbol and cache both
        f1 = provider.get_fundamentals("TCS.NS")
        f2 = provider.get_fundamentals("TCS.NS")
        q1 = provider.get_quote("TCS.NS")
        q2 = provider.get_quote("TCS.NS")
        assert info_calls["count"] == 1
        assert f1.pe_ratio == 20.0
        assert q1.price == 1015.0

    def test_s2_mongodb_snapshot_persistence_and_stale_fallback(self, demo_env):
        import asyncio
        import app.services.investment_analysis_service as ias
        from app.services.market_data_service import ProviderUnavailableError

        ias._scan_cache = ias._ScanCache()

        # 1. Run a good scan and persist to MongoDB
        good_scan = asyncio.run(ias.trigger_scan_async(force=True))
        assert good_scan["candidates_succeeded"] > 0
        assert good_scan["is_stale"] is False

        # 2. Clear in-memory cache and verify startup loader restores from MongoDB
        ias._scan_cache = ias._ScanCache()
        restored = asyncio.run(ias.load_persisted_scan_on_startup())
        assert restored is not None
        assert restored["scan_id"] == good_scan["scan_id"]

        # 3. Simulate total provider failure on forced refresh -> serves last good snapshot with is_stale=True
        class BrokenProvider:
            source_name = "Broken"

            def get_batch_history(self, symbols, period="1y"):
                raise ProviderUnavailableError("Upstream down")

            def get_quote(self, symbol):
                raise ProviderUnavailableError("Upstream down")

            def get_history(self, symbol, period="1y"):
                raise ProviderUnavailableError("Upstream down")

            def get_fundamentals(self, symbol):
                raise ProviderUnavailableError("Upstream down")

        with patch("app.services.investment_analysis_service.get_market_data_provider", return_value=BrokenProvider()):
            fallback_scan = asyncio.run(ias.trigger_scan_async(force=True))
            assert fallback_scan["candidates_succeeded"] > 0
            assert fallback_scan["is_stale"] is True
            assert any("serving last known snapshot" in w.lower() for w in fallback_scan["scan_warnings"])
            assert all(c["data_quality"] == "stale" for c in fallback_scan["candidates"])

    def test_s3_per_user_scan_rate_limit(self, client, demo_env):
        import app.api.routes.market_analysis as ma_routes
        ma_routes._last_forced_scan_by_user.clear()

        # Register & login User 1
        client.post("/auth/register", json={"email": "u1@example.com", "password": "password123", "name": "U1"})
        t1 = client.post("/auth/login", json={"email": "u1@example.com", "password": "password123"}).json()["access_token"]
        h1 = {"Authorization": f"Bearer {t1}"}

        # Register & login User 2
        client.post("/auth/register", json={"email": "u2@example.com", "password": "password123", "name": "U2"})
        t2 = client.post("/auth/login", json={"email": "u2@example.com", "password": "password123"}).json()["access_token"]
        h2 = {"Authorization": f"Bearer {t2}"}

        # User 1 first scan -> 202
        r1 = client.post("/market-analysis/scan", headers=h1)
        assert r1.status_code == 202

        # User 1 immediate second scan -> 429
        r1_again = client.post("/market-analysis/scan", headers=h1)
        assert r1_again.status_code == 429

        # User 2 first scan -> 202 (not blocked by User 1!)
        r2 = client.post("/market-analysis/scan", headers=h2)
        assert r2.status_code == 202
# ── Phase 3 Accuracy Tests (A1–A5) ───────────────────────────────────────────

class TestPhase3Accuracy:
    """Tests covering Regime v2 (A1), Score v1.1 (A2), Ranking & Regime Gate (A3),
    ETF Buckets & Market-Cap Assignment (A4), and OHLCV Bar Validation (A5).
    """

    def test_a1_regime_v2_vix_breadth_hysteresis_and_confidence_scaling(self):
        from app.services.market_regime import classify_market_regime, get_regime_investment_modifier
        from app.services.portfolio_engine import compute_allocation

        bull_closes = [100.0 + i * 0.35 for i in range(252)]
        bear_closes = [180.0 - i * 0.32 for i in range(252)]

        # 1. High VIX (>= 22) triggers Volatile even when price trend is rising
        res_vix = classify_market_regime(bull_closes, india_vix=24.5, breadth_above_sma200_pct=65.0)
        assert res_vix["regime"] == "Volatile"
        assert res_vix["confidence"] == "high"
        assert res_vix["indicators_used"]["india_vix"] == 24.5

        # 2. Hysteresis: mild regime flip from Bull is held until N=3 consecutive evaluations
        mild_sideways = [100.0 + (0.05 if i % 2 == 0 else -0.05) for i in range(252)]
        h1 = classify_market_regime(mild_sideways, previous_regime="Bull", consecutive_eval_count=0)
        assert h1["regime"] == "Bull"
        assert h1["hysteresis_applied"] is True
        assert h1["consecutive_eval_count"] == 1

        h2 = classify_market_regime(mild_sideways, previous_regime="Bull", consecutive_eval_count=1)
        assert h2["regime"] == "Bull"
        assert h2["hysteresis_applied"] is True
        assert h2["consecutive_eval_count"] == 2

        h3 = classify_market_regime(mild_sideways, previous_regime="Bull", consecutive_eval_count=2)
        assert h3["regime"] == "Sideways"
        assert h3["hysteresis_applied"] is False

        # 3. Confidence scaling of REGIME_MODIFIERS
        mod_full = get_regime_investment_modifier("Bear", confidence="high")
        mod_mod = get_regime_investment_modifier("Bear", confidence="moderate")
        assert abs(mod_mod["Debt/Fixed Income"]) < abs(mod_full["Debt/Fixed Income"])

        alloc_mod = compute_allocation("Moderate", "Bear", 10000.0, "adequate", regime_confidence=0.5)
        alloc_full = compute_allocation("Moderate", "Bear", 10000.0, "adequate", regime_confidence=1.0)
        debt_mod = next(a["weight_pct"] for a in alloc_mod["allocations"] if a["asset_class"] == "Debt/Fixed Income")
        debt_full = next(a["weight_pct"] for a in alloc_full["allocations"] if a["asset_class"] == "Debt/Fixed Income")
        assert 35.0 < debt_mod < debt_full

    def test_a2_score_v1_1_new_signals_sector_pe_and_trend_gated_rsi(self):
        from app.services.scoring_engine import compute_opportunity_score, MODEL_VERSION, SCORE_WEIGHTS

        assert MODEL_VERSION == "v1.1"
        assert pytest.approx(sum(SCORE_WEIGHTS.values()), 1e-9) == 1.0

        # 1. Trend-gated RSI: oversold RSI (<30) gets a much higher score when above SMA-200 than below SMA-200
        s_uptrend = compute_opportunity_score(rsi_14=25.0, above_sma_200=True, above_sma_50=True)
        s_downtrend = compute_opportunity_score(rsi_14=25.0, above_sma_200=False, above_sma_50=True)
        rsi_up = next(c["value"] for c in s_uptrend["components"] if c["name"] == "rsi_momentum")
        rsi_dn = next(c["value"] for c in s_downtrend["components"] if c["name"] == "rsi_momentum")
        assert rsi_up > 0.75
        assert rsi_dn == pytest.approx(0.35)

        # 2. Sector-median P/E: P/E of 35 in a high-PE sector (median 45) scores better than in a low-PE sector (median 18)
        s_cheap_vs_sec = compute_opportunity_score(rsi_14=50.0, pe_ratio=35.0, sector_median_pe=45.0)
        s_exp_vs_sec = compute_opportunity_score(rsi_14=50.0, pe_ratio=35.0, sector_median_pe=18.0)
        assert s_cheap_vs_sec["total_score"] > s_exp_vs_sec["total_score"]

        # 3. Debt-to-equity skipped for Financial Services
        s_bank = compute_opportunity_score(
            rsi_14=50.0,
            above_sma_200=True,
            debt_to_equity=2.5,
            sector="Financial Services",
        )
        de_comp = next(c for c in s_bank["components"] if c["name"] == "debt_to_equity")
        assert de_comp["value"] is None
        assert de_comp["direction"] == "not_applicable"

        # 4. Relative strength & growth included when provided
        s_full = compute_opportunity_score(
            rsi_14=52.0,
            above_sma_50=True,
            above_sma_200=True,
            price_change_3m_pct=14.0,
            benchmark_return_3m_pct=4.0,
            drawdown_52w_pct=-3.0,
            revenue_growth_yoy=0.18,
            earnings_growth_yoy=0.22,
            debt_to_equity=0.25,
            sector="Information Technology",
        )
        rs_comp = next(c for c in s_full["components"] if c["name"] == "relative_strength")
        gr_comp = next(c for c in s_full["components"] if c["name"] == "growth_composite")
        assert rs_comp["value"] is not None and rs_comp["raw_value"] == pytest.approx(10.0)
        assert gr_comp["value"] is not None and gr_comp["value"] > 0.5

    def test_a3_a4_ranking_sector_cap_regime_gate_and_etf_buckets(self):
        from app.services.recommendation_engine import _rank_candidates, _map_candidate_to_asset_class
        from app.services.portfolio_engine import compute_allocation

        # 1. Volatile large-cap stays in Large-Cap Equity when bucket or market_cap is large
        volatile_large_cap = {
            "symbol": "TATAMOTORS.NS",
            "risk_level": "high",
            "bucket": "Large-Cap Equity",
            "market_cap": 3_500_000_000_000,
        }
        assert _map_candidate_to_asset_class(volatile_large_cap) == "Large-Cap Equity"
        assert _map_candidate_to_asset_class({"symbol": "GOLDBEES.NS", "bucket": "Gold/Commodity"}) == "Gold/Commodity"
        assert _map_candidate_to_asset_class({"symbol": "LIQUIDBEES.NS", "bucket": "Debt/Fixed Income"}) == "Debt/Fixed Income"
        assert _map_candidate_to_asset_class({"symbol": "MID150BEES.NS", "bucket": "Mid/Small-Cap Equity"}) == "Mid/Small-Cap Equity"

        # 2. Bear regime gate caps stocks below 200-day SMA at "caution"
        bear_alloc = compute_allocation("Moderate", "Bear", 20000.0, "adequate")
        downtrend_stock = {
            "symbol": "DOWN.NS",
            "name": "Downtrend Stock",
            "opportunity_score": 78.0,
            "risk_level": "low",
            "sector": "Information Technology",
            "bucket": "Large-Cap Equity",
            "above_sma_200": False,
        }
        ranked_bear = _rank_candidates([downtrend_stock], "Moderate", bear_alloc, regime="Bear")
        assert ranked_bear[0]["suitability_status"] == "caution"
        assert any("below its 200-day moving average" in n for n in ranked_bear[0]["suitability_notes"])

        # 3. Sector concentration cap: max 2 per sector in top 10
        it_candidates = [
            {
                "symbol": f"IT{i}.NS",
                "name": f"IT Co {i}",
                "opportunity_score": 90.0 - i,
                "risk_level": "low",
                "sector": "Information Technology",
                "bucket": "Large-Cap Equity",
                "above_sma_200": True,
            }
            for i in range(4)
        ]
        other_candidates = [
            {
                "symbol": f"OTH{i}.NS",
                "name": f"Other Co {i}",
                "opportunity_score": 70.0 - i,
                "risk_level": "low",
                "sector": f"Sector_{i}",
                "bucket": "Large-Cap Equity",
                "above_sma_200": True,
            }
            for i in range(8)
        ]
        all_ranked = _rank_candidates(it_candidates + other_candidates, "Moderate", bear_alloc, regime="Bull")
        top_10 = all_ranked[:10]
        it_in_top_10 = [r for r in top_10 if r["sector"] == "Information Technology"]
        assert len(it_in_top_10) <= 2

    def test_a5_validate_price_bars_flags_jumps_duplicates_and_non_positive(self):
        from app.services.market_data_service import RawHistoryBar
        from app.services.technical_analysis import validate_price_bars

        bars = [
            RawHistoryBar(date="2026-01-01", open=100, high=102, low=99, close=100.0, volume=1000),
            RawHistoryBar(date="2026-01-01", open=100, high=102, low=99, close=100.0, volume=1000),  # duplicate
            RawHistoryBar(date="2026-01-02", open=100, high=102, low=99, close=-5.0, volume=1000),   # non-positive
            RawHistoryBar(date="2026-01-05", open=135, high=140, low=130, close=135.0, volume=1000), # +35% non-split jump
            RawHistoryBar(date="2026-01-06", open=67.5, high=68, low=67, close=67.5, volume=2000),   # 2:1 split (not flagged as anomaly)
        ]
        cleaned, reasons = validate_price_bars(bars)
        assert len(cleaned) == 3
        assert any("non-positive" in r for r in reasons)
        assert any("duplicate" in r for r in reasons)
        assert any("2026-01-05" in r for r in reasons)
        assert not any("2026-01-06" in r for r in reasons)

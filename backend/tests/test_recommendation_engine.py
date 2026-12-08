"""
Unit tests for the Personalized Recommendation Engine (recommendation_engine.py).

Tests verify end-to-end orchestration, deterministic composite ranking,
graceful degradation when risk profile or financial data is missing,
and LLM fallback narrative generation.
"""

import pytest
from app.services.recommendation_engine import (
    generate_recommendations,
    _compute_personalized_score,
    _compute_allocation_affinity,
    _map_candidate_to_asset_class,
    _generate_narrative_fallback,
    WEIGHT_OPPORTUNITY,
    WEIGHT_SUITABILITY,
    WEIGHT_ALLOCATION_AFFINITY,
)


def _make_sample_summary(month="2026-01", income=100000.0, essential=20000.0, obligation=10000.0, savings=30000.0):
    return {
        "month": month,
        "total_income": income,
        "total_essential": essential,
        "total_discretionary": 15000.0,
        "total_recurring_obligation": obligation,
        "total_savings": savings,
        "total_social_transfer": 0.0,
        "is_partial_month": False,
    }


def _make_candidate(symbol, name, opp_score, risk_level, sector="financial services", price=1000.0):
    return {
        "symbol": symbol,
        "name": name,
        "opportunity_score": opp_score,
        "risk_level": risk_level,
        "sector": sector,
        "current_price": price,
        "price_change_pct": 2.5,
        "rsi_14": 52.0,
        "volatility_30d_annualised": 0.16,
    }


class TestRecommendationEngine:
    @pytest.mark.parametrize("category,expected", [
        ("Conservative", ["low", "moderate"]),
        ("Moderate", ["low", "moderate", "high"]),
        ("Aggressive", ["low", "moderate", "high", "very_high"]),
    ])
    def test_risk_profile_controls_shortlist_eligibility(self, category, expected, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        candidates = [
            {**_make_candidate(level, level, 80, level), "bucket": "Large-Cap Equity"}
            for level in ("low", "moderate", "high", "very_high", "unavailable")
        ]
        result = generate_recommendations(
            user_id="profile-test", summaries=[],
            risk_profile={"final_category": category},
            candidates=candidates, benchmark_closes=[],
        )
        recs = result["recommendations"]
        assert {rec["symbol"] for rec in recs} == set(expected)
        assert [rec["rank"] for rec in recs] == list(range(1, len(recs) + 1))
        assert all(rec["suitability_status"] in ("suitable", "caution") for rec in recs)
        assert result["risk_category_used"] == category

    def test_suitability_priority_survives_score_and_sector_diversification(self, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        candidates = [
            {**_make_candidate(f"SAFE{i}", f"Safe {i}", 20 + i, "low"),
             "bucket": "Large-Cap Equity"}
            for i in range(4)
        ] + [
            {**_make_candidate("CAUTION", "Caution", 100, "moderate", sector="energy"),
             "bucket": "Large-Cap Equity"},
            {**_make_candidate("UNSUITABLE", "Unsuitable", 100, "very_high"),
             "bucket": "Large-Cap Equity"},
            _make_candidate("NODATA", "No data", None, "low"),
        ]
        result = generate_recommendations(
            user_id="profile-test", summaries=[],
            risk_profile={"final_category": "Conservative"},
            candidates=candidates, benchmark_closes=[],
        )
        recs = result["recommendations"]
        assert [r["suitability_status"] for r in recs] == ["suitable"] * 4 + ["caution"]
        assert [r["rank"] for r in recs] == [1, 2, 3, 4, 5]
        assert any("excluded from your shortlist" in w for w in result["warnings"])

    def test_zero_target_bucket_is_excluded_even_if_suitable(self, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        monkeypatch.setattr(
            "app.services.recommendation_engine.classify_market_regime",
            lambda _: {"regime": "Bear", "confidence": "high", "description": "Bear"},
        )
        candidate = {
            **_make_candidate("MID", "Mid-cap", 100, "low"),
            "bucket": "Mid/Small-Cap Equity",
        }
        result = generate_recommendations(
            user_id="profile-test", summaries=[],
            risk_profile={"final_category": "Conservative"},
            candidates=[candidate], benchmark_closes=[],
        )
        assert result["recommendations"] == []
        assert any("No scored investments currently match" in w for w in result["warnings"])

    def test_unprofiled_ranking_uses_opportunity_only(self, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        candidates = [
            _make_candidate("HIGH", "High", 90, "very_high"),
            _make_candidate("LOW", "Low", 80, "low"),
        ]
        result = generate_recommendations(
            user_id="profile-test", summaries=[], risk_profile=None,
            candidates=candidates, benchmark_closes=[],
        )
        assert [r["symbol"] for r in result["recommendations"]] == ["HIGH", "LOW"]
        assert [r["personalized_score"] for r in result["recommendations"]] == [90, 80]

    def test_weights_sum_to_one(self):
        total = WEIGHT_OPPORTUNITY + WEIGHT_SUITABILITY + WEIGHT_ALLOCATION_AFFINITY
        assert pytest.approx(total, 1e-6) == 1.0

    @pytest.mark.parametrize("flags", [
        {"needs_reassessment": True},
        {"confidence": "low"},
        *[{"guidance": {"status": status, "message": "Resolve this requirement."}}
          for status in ("verify_finances", "verify_reserves", "cash_flow_first",
                         "build_reserves", "review_debt", "adjust_goals")],
    ])
    def test_financial_flags_withhold_amounts_and_personalized_picks(self, flags, monkeypatch):
        # Financial summaries alone would otherwise produce a positive allocation.
        profile = {"final_category": "Aggressive", "confidence": "high", **flags}
        monkeypatch.setattr("app.services.recommendation_engine._generate_narrative",
                            lambda _: pytest.fail("Blocked plans must not ask an LLM for picks"))
        result = generate_recommendations(
            user_id="test", summaries=[_make_sample_summary(m) for m in ("2026-08", "2026-09", "2026-10")],
            risk_profile=profile, candidates=[_make_candidate("HIGH.NS", "High", 90, "high")],
            benchmark_closes=[],
        )
        assert result["allocation"]["total_monthly"] == 0
        assert all(a["monthly_amount"] == 0 for a in result["allocation"]["allocations"])
        assert all(a["monthly_amount"] == 0 for a in result["non_equity_guidance"])
        assert result["surplus"]["monthly_surplus"] == 0
        assert result["recommendations"] == []
        assert "Investment planning paused" in result["narrative"]
        assert any("withheld" in c for c in result["allocation"]["constraints"])

    @pytest.mark.parametrize("horizon,early,expected", [
        (1, False, "Conservative"), (3, False, "Conservative"),
        (4, False, "Moderate"), (10, True, "Conservative"),
        (10, False, "Aggressive"),
    ])
    def test_goal_limits_apply_to_allocation_and_suitability(self, horizon, early, expected, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        result = generate_recommendations(
            user_id="test", summaries=[_make_sample_summary(m) for m in ("2026-08", "2026-09", "2026-10")],
            risk_profile={"final_category": "Aggressive", "confidence": "high",
                          "guidance": {"status": "plan_goals"},
                          "goals": [{"horizon_years": horizon, "may_need_early_withdrawal": early,
                                     "effective_category": "Aggressive"}]},
            candidates=[_make_candidate("HIGH.NS", "High", 90, "high")], benchmark_closes=[],
        )
        assert result["risk_category_used"] == expected
        assert result["allocation"]["risk_category_used"] == expected
        assert result["allocation"]["total_monthly"] > 0
        if expected == "Conservative":
            assert result["recommendations"] == []
        else:
            assert result["recommendations"][0]["suitability_status"] == {
                "Moderate": "caution", "Aggressive": "suitable",
            }[expected]
        if expected != "Aggressive":
            assert any("Goal risk limit" in w for w in result["warnings"])
            assert "Goal risk limit" in result["narrative"]

    def test_strictest_goal_wins_without_raising_a_conservative_profile(self, monkeypatch):
        from app.services.recommendation_engine import _profile_constraints
        goals = [{"horizon_years": 10}, {"horizon_years": 2}, {"horizon_years": 7}]
        assert _profile_constraints({"final_category": "Aggressive", "goals": goals})[0] == "Conservative"
        assert _profile_constraints({"final_category": "Conservative", "goals": [{"horizon_years": 10}]})[0] == "Conservative"
        assert _profile_constraints({"final_category": "Aggressive", "goals": [{"horizon_years": 10, "effective_category": "Moderate"}]})[0] == "Moderate"

    def test_full_pipeline_with_complete_data(self):
        summaries = [
            _make_sample_summary("2026-01"),
            _make_sample_summary("2026-02"),
            _make_sample_summary("2026-03"),
        ]
        risk_profile = {
            "final_category": "Moderate",
            "capacity_score": 65.0,
            "tolerance_score": 58.0,
        }
        candidates = [
            _make_candidate("RELIANCE", "Reliance Industries", 85.0, "low"),
            _make_candidate("TCS", "Tata Consultancy Services", 72.0, "moderate"),
            _make_candidate("INSUITABLE", "High Volatility Spec", 60.0, "very_high"),
        ]
        benchmark_closes = [100.0 + i * 0.3 for i in range(250)]

        res = generate_recommendations(
            user_id="user_123",
            summaries=summaries,
            risk_profile=risk_profile,
            candidates=candidates,
            benchmark_closes=benchmark_closes,
        )

        assert res["user_id"] == "user_123"
        assert res["has_risk_profile"] is True
        assert res["risk_category_used"] == "Moderate"
        assert res["surplus"]["sufficient_data"] is True
        assert res["surplus"]["monthly_surplus"] > 0
        assert res["regime"]["regime"] in ("Bull", "Bear", "Sideways", "Volatile", "Uncertain")
        assert len(res["allocation"]["allocations"]) > 0

        # Recommendations should be ranked descending by personalized_score
        recs = res["recommendations"]
        assert len(recs) == 2
        scores = [r["personalized_score"] for r in recs]
        assert scores == sorted(scores, reverse=True)
        assert recs[0]["rank"] == 1
        assert recs[1]["rank"] == 2

        # Non-equity guidance present
        assert len(res["non_equity_guidance"]) > 0

        # Narrative generated
        assert isinstance(res["narrative"], str)
        assert len(res["narrative"]) > 20

    def test_graceful_degradation_no_risk_profile(self):
        summaries = [
            _make_sample_summary("2026-01"),
            _make_sample_summary("2026-02"),
            _make_sample_summary("2026-03"),
        ]
        candidates = [
            _make_candidate("INFY", "Infosys", 80.0, "low"),
            _make_candidate("WIPRO", "Wipro", 65.0, "moderate"),
        ]
        benchmark_closes = [100.0 + i * 0.1 for i in range(250)]

        res = generate_recommendations(
            user_id="user_unprofiled",
            summaries=summaries,
            risk_profile=None,
            candidates=candidates,
            benchmark_closes=benchmark_closes,
        )

        assert res["has_risk_profile"] is False
        assert any("No risk profile available" in w for w in res["warnings"])
        assert len(res["recommendations"]) == 2
        for r in res["recommendations"]:
            assert r["suitability_status"] == "unavailable"

    def test_graceful_degradation_insufficient_financial_data(self):
        candidates = [_make_candidate("SBIN", "State Bank of India", 75.0, "moderate")]
        res = generate_recommendations(
            user_id="user_nobank",
            summaries=[],
            risk_profile={"final_category": "Aggressive"},
            candidates=candidates,
            benchmark_closes=[100.0] * 50,
        )

        assert res["surplus"]["sufficient_data"] is False
        assert res["surplus"]["monthly_surplus"] == 0.0
        assert res["allocation"]["total_monthly"] == 0.0
        assert any("Insufficient financial data" in w for w in res["warnings"])
        # Recommendations still ranked
        assert len(res["recommendations"]) == 1

    def test_zero_surplus_due_to_emergency_fund(self):
        # Inadequate savings -> surplus = 0
        summaries = [
            _make_sample_summary("2026-01", essential=50000.0, savings=5000.0),
            _make_sample_summary("2026-02", essential=50000.0, savings=5000.0),
            _make_sample_summary("2026-03", essential=50000.0, savings=5000.0),
        ]
        candidates = [_make_candidate("HDFCBANK", "HDFC Bank", 82.0, "low")]
        res = generate_recommendations(
            user_id="user_lowsavings",
            summaries=summaries,
            risk_profile={"final_category": "Conservative"},
            candidates=candidates,
            benchmark_closes=[100.0] * 50,
        )

        assert res["surplus"]["emergency_fund_status"] == "inadequate"
        assert res["surplus"]["monthly_surplus"] == 0.0
        assert res["allocation"]["total_monthly"] == 0.0

    def test_candidates_without_opportunity_score_excluded_with_warning(self):
        candidates = [
            _make_candidate("VALID", "Valid Stock", 75.0, "low"),
            _make_candidate("NODATA", "No Data Stock", None, "moderate"),
        ]
        res = generate_recommendations(
            user_id="user_mix",
            summaries=[],
            risk_profile=None,
            candidates=candidates,
            benchmark_closes=[],
        )

        assert len(res["recommendations"]) == 1
        assert res["recommendations"][0]["symbol"] == "VALID"
        assert any("excluded from ranking" in w for w in res["warnings"])

    def test_narrative_fallback(self):
        result_dummy = {
            "surplus": {"monthly_surplus": 15000.0, "emergency_fund_status": "adequate", "sufficient_data": True},
            "regime": {"regime": "Bull"},
            "allocation": {"risk_category_used": "Moderate"},
            "recommendations": [{"symbol": "TCS", "name": "Tata Consultancy Services", "personalized_score": 85.0}],
        }
        fallback_text = _generate_narrative_fallback(result_dummy)
        assert "₹15,000" in fallback_text
        assert "Bull" in fallback_text
        assert "Tata Consultancy Services" in fallback_text
        assert "not constitute investment advice" in fallback_text
    def test_narrative_hash_deterministic_and_cached(self, monkeypatch):
            from app.services.recommendation_engine import (
                _compute_narrative_hash,
                _generate_narrative,
                _NARRATIVE_CACHE,
            )

            _NARRATIVE_CACHE.clear()
            monkeypatch.delenv("GROQ_API_KEY", raising=False)

            result_dummy = {
                "surplus": {"monthly_surplus": 20000.0, "emergency_fund_status": "adequate", "sufficient_data": True},
                "regime": {"regime": "Bull"},
                "allocation": {
                    "risk_category_used": "Moderate",
                    "allocations": [{"asset_class": "Large-Cap Equity", "weight_pct": 45.0}],
                },
                "recommendations": [{"symbol": "TCS.NS", "name": "TCS", "personalized_score": 82.0, "suitability_status": "suitable"}],
            }
            h1 = _compute_narrative_hash(result_dummy)
            h2 = _compute_narrative_hash(result_dummy)
            assert h1 == h2

            n1 = _generate_narrative(result_dummy)
            assert h1 not in _NARRATIVE_CACHE  # Missing-key fallback must not prevent recovery.
            assert _generate_narrative(result_dummy) == n1

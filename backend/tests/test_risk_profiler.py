"""
Unit tests for app.ml.risk_profiler.

Tests:
  - score_risk_tolerance: Band boundaries, dynamic scaling, missing/invalid validation errors.
  - compute_risk_capacity: Individual factor banding, emergency fund hard override,
    minimum-not-average rule verification, zero/negative income, missing emergency fund.
  - reconcile_risk_profile: More conservative wins in both directions, mismatch flag,
    used_tolerance_only fallback.
  - build_risk_profile: Orchestration and structure.
"""

import pytest
from app.ml.risk_profiler import (
    score_risk_tolerance,
    compute_risk_capacity,
    reconcile_risk_profile,
    build_risk_profile,
    RiskToleranceValidationError,
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    INCOME_STABILITY_CV_LOW,
    INCOME_STABILITY_CV_HIGH,
    DEBT_BURDEN_LOW,
    DEBT_BURDEN_HIGH,
    EMERGENCY_FUND_MONTHS_LOW,
    EMERGENCY_FUND_MONTHS_HIGH,
    DISPOSABLE_INCOME_RATIO_LOW,
    DISPOSABLE_INCOME_RATIO_HIGH,
)


# ── Part 1: Risk Tolerance Scoring ───────────────────────────────────────────

class TestScoreRiskTolerance:
    # Minimum score payload: 1 + 1 + 2 + 1 + 1 + 1 = 7
    MIN_RESPONSES = {
        "age_bracket": "over_60",              # 1
        "time_horizon": "under_2_years",       # 1
        "dependents": "three_or_more",         # 2
        "market_drop_reaction": "sell_everything", # 1
        "primary_goal": "preserve_capital",    # 1
        "investment_experience": "none",       # 1
    }

    # Maximum score payload: 4 + 4 + 4 + 4 + 4 + 4 = 24
    MAX_RESPONSES = {
        "age_bracket": "under_30",             # 4
        "time_horizon": "over_10_years",       # 4
        "dependents": "none",                  # 4
        "market_drop_reaction": "buy_more",    # 4
        "primary_goal": "maximize_growth",     # 4
        "investment_experience": "experienced", # 4
    }

    # Midpoint score payload: 3 + 2 + 3 + 3 + 3 + 2 = 16 (Moderate)
    MID_RESPONSES = {
        "age_bracket": "30_45",                # 3
        "time_horizon": "2_to_5_years",        # 2
        "dependents": "one_or_two",            # 3
        "market_drop_reaction": "hold",        # 3
        "primary_goal": "steady_growth",       # 3
        "investment_experience": "some",       # 2
    }

    def test_lowest_possible_score_is_conservative(self):
        result = score_risk_tolerance(self.MIN_RESPONSES)
        assert result["tolerance_score"] == 7
        assert result["tolerance_category"] == "Conservative"
        assert result["questionnaire_version"] == RISK_TOLERANCE_QUESTIONNAIRE_VERSION

    def test_highest_possible_score_is_aggressive(self):
        result = score_risk_tolerance(self.MAX_RESPONSES)
        assert result["tolerance_score"] == 24
        assert result["tolerance_category"] == "Aggressive"

    def test_midpoint_score_is_moderate(self):
        result = score_risk_tolerance(self.MID_RESPONSES)
        assert result["tolerance_score"] == 16
        assert result["tolerance_category"] == "Moderate"

    def test_band_boundaries(self):
        # min=7, max=24 -> span=17 -> band_width = 17/3 ≈ 5.67
        # Conservative <= 12.67 (scores 7..12)
        # Moderate: 13..18
        # Aggressive: 19..24

        # Score 12: Conservative ceiling
        # age: 2, time: 2, dependents: 2, drop: 2, goal: 3, exp: 1 = 12
        resp_12 = {
            "age_bracket": "46_60",          # 2
            "time_horizon": "2_to_5_years",  # 2
            "dependents": "three_or_more",   # 2
            "market_drop_reaction": "sell_some", # 2
            "primary_goal": "steady_growth", # 3
            "investment_experience": "none", # 1
        }
        res_12 = score_risk_tolerance(resp_12)
        assert res_12["tolerance_score"] == 12
        assert res_12["tolerance_category"] == "Conservative"

        # Score 13: Moderate floor
        # Change exp to some (2) -> 13
        resp_13 = dict(resp_12, investment_experience="some")
        res_13 = score_risk_tolerance(resp_13)
        assert res_13["tolerance_score"] == 13
        assert res_13["tolerance_category"] == "Moderate"

        # Score 18: Moderate ceiling
        # age: 3, time: 3, dependents: 3, drop: 3, goal: 4, exp: 2 = 18
        resp_18 = {
            "age_bracket": "30_45",
            "time_horizon": "5_to_10_years",
            "dependents": "one_or_two",
            "market_drop_reaction": "hold",
            "primary_goal": "maximize_growth",
            "investment_experience": "some",
        }
        res_18 = score_risk_tolerance(resp_18)
        assert res_18["tolerance_score"] == 18
        assert res_18["tolerance_category"] == "Moderate"

        # Score 19: Aggressive floor
        # Change age to under_30 (4) -> 19
        resp_19 = dict(resp_18, age_bracket="under_30")
        res_19 = score_risk_tolerance(resp_19)
        assert res_19["tolerance_score"] == 19
        assert res_19["tolerance_category"] == "Aggressive"

    def test_missing_question_raises_validation_error(self):
        incomplete = dict(self.MIN_RESPONSES)
        del incomplete["primary_goal"]
        with pytest.raises(RiskToleranceValidationError) as exc:
            score_risk_tolerance(incomplete)
        assert "primary_goal" in str(exc.value)

    def test_invalid_option_raises_validation_error(self):
        invalid = dict(self.MIN_RESPONSES, market_drop_reaction="panic_and_cry")
        with pytest.raises(RiskToleranceValidationError) as exc:
            score_risk_tolerance(invalid)
        assert "market_drop_reaction" in str(exc.value)
        assert "panic_and_cry" in str(exc.value)


# ── Part 2: Risk Capacity Computation ────────────────────────────────────────

class TestComputeRiskCapacity:
    def test_insufficient_data_zero_or_negative_income(self):
        res_zero = compute_risk_capacity(
            monthly_reliable_income=0.0,
            income_stability_cv=0.10,
            recurring_obligation=1000.0,
            essential_expense=2000.0,
            disposable_income=1000.0,
            emergency_fund_months=6.0,
        )
        assert res_zero["capacity_category"] == "insufficient_data"
        assert "reason" in res_zero["evidence"]

        res_neg = compute_risk_capacity(
            monthly_reliable_income=-5000.0,
            income_stability_cv=0.10,
            recurring_obligation=1000.0,
            essential_expense=2000.0,
            disposable_income=1000.0,
            emergency_fund_months=6.0,
        )
        assert res_neg["capacity_category"] == "insufficient_data"

    def test_insufficient_data_missing_emergency_fund(self):
        res_none_ef = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=None,
        )
        assert res_none_ef["capacity_category"] == "insufficient_data"
        assert "reason" in res_none_ef["evidence"]

    def test_income_stability_factor_banding(self):
        # CV <= 0.15 -> Aggressive
        res_agg = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.15,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=6.0,
        )
        assert res_agg["factor_breakdown"]["income_stability"] == "Aggressive"

        # CV > 0.35 -> Conservative
        res_cons = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.36,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=6.0,
        )
        assert res_cons["factor_breakdown"]["income_stability"] == "Conservative"

        # 0.15 < CV <= 0.35 -> Moderate
        res_mod = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.25,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=6.0,
        )
        assert res_mod["factor_breakdown"]["income_stability"] == "Moderate"

    def test_debt_burden_factor_banding(self):
        # ratio <= 0.20 -> Aggressive (15,000 / 100,000 = 0.15)
        res_agg = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=15_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=6.0,
        )
        assert res_agg["factor_breakdown"]["debt_burden"] == "Aggressive"

        # ratio > 0.40 -> Conservative (45,000 / 100,000 = 0.45)
        res_cons = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=45_000.0,
            essential_expense=30_000.0,
            disposable_income=10_000.0,
            emergency_fund_months=6.0,
        )
        assert res_cons["factor_breakdown"]["debt_burden"] == "Conservative"

        # 0.20 < ratio <= 0.40 -> Moderate (30,000 / 100,000 = 0.30)
        res_mod = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=30_000.0,
            essential_expense=30_000.0,
            disposable_income=25_000.0,
            emergency_fund_months=6.0,
        )
        assert res_mod["factor_breakdown"]["debt_burden"] == "Moderate"

    def test_emergency_fund_factor_banding(self):
        # >= 6 -> Aggressive
        res_agg = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=6.0,
        )
        assert res_agg["factor_breakdown"]["emergency_fund"] == "Aggressive"

        # < 3 -> Conservative
        res_cons = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=2.5,
        )
        assert res_cons["factor_breakdown"]["emergency_fund"] == "Conservative"

        # 3 <= ef < 6 -> Moderate
        res_mod = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=30_000.0,
            emergency_fund_months=4.0,
        )
        assert res_mod["factor_breakdown"]["emergency_fund"] == "Moderate"

    def test_disposable_income_ratio_banding(self):
        # < 0.10 -> Conservative (5,000 / 100,000 = 0.05)
        res_cons = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=5_000.0,
            emergency_fund_months=6.0,
        )
        assert res_cons["factor_breakdown"]["disposable_income"] == "Conservative"

        # >= 0.20 -> Aggressive (25,000 / 100,000 = 0.25)
        res_agg = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=25_000.0,
            emergency_fund_months=6.0,
        )
        assert res_agg["factor_breakdown"]["disposable_income"] == "Aggressive"

        # 0.10 <= ratio < 0.20 -> Moderate (15,000 / 100,000 = 0.15)
        res_mod = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=15_000.0,
            emergency_fund_months=6.0,
        )
        assert res_mod["factor_breakdown"]["disposable_income"] == "Moderate"

    def test_emergency_fund_hard_override_forces_conservative(self):
        """
        Hard override test: Even when income stability, debt burden, and disposable income
        are all Aggressive-level, an emergency fund below 3 months forces the overall
        capacity to Conservative.
        """
        res = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.08,        # Aggressive
            recurring_obligation=10_000.0,   # Aggressive (10%)
            essential_expense=30_000.0,
            disposable_income=35_000.0,      # Aggressive (35%)
            emergency_fund_months=1.5,       # Conservative (< 3.0)
        )
        assert res["factor_breakdown"]["income_stability"] == "Aggressive"
        assert res["factor_breakdown"]["debt_burden"] == "Aggressive"
        assert res["factor_breakdown"]["disposable_income"] == "Aggressive"
        assert res["factor_breakdown"]["emergency_fund"] == "Conservative"
        assert res["capacity_category"] == "Conservative"

    def test_minimum_rule_not_average(self):
        """
        Proof of MINIMUM rule over averaging:
        Three factors Aggressive (rank 3), one factor Conservative (rank 1).
        Averaging would yield (3 + 3 + 3 + 1) / 4 = 2.5 -> Moderate or Aggressive.
        The minimum rule must yield Conservative.
        """
        res = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.08,        # Aggressive (rank 3)
            recurring_obligation=10_000.0,   # Aggressive (rank 3)
            essential_expense=30_000.0,
            disposable_income=5_000.0,       # Conservative (rank 1, 5%)
            emergency_fund_months=7.0,       # Aggressive (rank 3)
        )
        assert res["factor_breakdown"]["income_stability"] == "Aggressive"
        assert res["factor_breakdown"]["debt_burden"] == "Aggressive"
        assert res["factor_breakdown"]["emergency_fund"] == "Aggressive"
        assert res["factor_breakdown"]["disposable_income"] == "Conservative"
        # Minimum rule yields Conservative:
        assert res["capacity_category"] == "Conservative"


# ── Part 3: Reconciliation ───────────────────────────────────────────────────

class TestReconcileRiskProfile:
    def test_tolerance_higher_than_capacity_takes_capacity(self):
        result = reconcile_risk_profile("Aggressive", "Conservative")
        assert result["final_category"] == "Conservative"
        assert result["mismatch"] is True
        assert result["used_tolerance_only"] is False

    def test_capacity_higher_than_tolerance_takes_tolerance(self):
        result = reconcile_risk_profile("Conservative", "Aggressive")
        assert result["final_category"] == "Conservative"
        assert result["mismatch"] is True
        assert result["used_tolerance_only"] is False

    def test_matching_categories(self):
        result = reconcile_risk_profile("Moderate", "Moderate")
        assert result["final_category"] == "Moderate"
        assert result["mismatch"] is False
        assert result["used_tolerance_only"] is False

    def test_insufficient_data_falls_back_to_tolerance_only(self):
        result = reconcile_risk_profile("Moderate", "insufficient_data")
        assert result["final_category"] == "Moderate"
        assert result["used_tolerance_only"] is True
        assert result["mismatch"] is False


# ── Part 4: Orchestration (build_risk_profile) ────────────────────────────────

class TestBuildRiskProfile:
    def test_build_risk_profile_end_to_end(self):
        profile = build_risk_profile(
            user_id="user123",
            tolerance_responses=TestScoreRiskTolerance.MAX_RESPONSES,
            financial_inputs={
                "monthly_reliable_income": 100_000.0,
                "income_stability_cv": 0.08,
                "recurring_obligation": 10_000.0,
                "essential_expense": 30_000.0,
                "disposable_income": 35_000.0,
                "emergency_fund_months": 8.0,
            },
        )
        assert profile["user_id"] == "user123"
        assert profile["tolerance_category"] == "Aggressive"
        assert profile["capacity_category"] == "Aggressive"
        assert profile["final_category"] == "Aggressive"
        assert profile["mismatch"] is False
        assert profile["used_tolerance_only"] is False

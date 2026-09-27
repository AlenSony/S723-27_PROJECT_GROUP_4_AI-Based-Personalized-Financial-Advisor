"""
Unit tests for app.ml.risk_profiler (Grable-Lytton hybrid system).

Tests:
  - score_risk_tolerance: G&L 13-item scoring, normalization, band boundaries,
    missing/invalid validation errors.
  - compute_risk_capacity: Weighted numeric scoring, individual factor
    normalization, edge cases (zero income, no savings, high debt).
  - blend_risk_scores: 50/50 blending, tolerance-only fallback, mismatch
    detection.
  - score_to_category: 0–100 → Conservative/Moderate/Aggressive mapping.
  - build_risk_profile: End-to-end orchestration and structure.
  - generate_risk_explanation: Deterministic fallback (LLM mocked away).
"""

import pytest
from unittest.mock import patch

from app.ml.risk_profiler import (
    score_risk_tolerance,
    compute_risk_capacity,
    blend_risk_scores,
    score_to_category,
    build_risk_profile,
    generate_risk_explanation,
    _normalize_tolerance_score,
    _normalize_factor_inverse,
    _normalize_factor_direct,
    RiskToleranceValidationError,
    BLEND_WEIGHT_TOLERANCE,
    BLEND_WEIGHT_CAPACITY,
    MISMATCH_THRESHOLD,
    CAPACITY_WEIGHT_INCOME_STABILITY,
    CAPACITY_WEIGHT_EXPENSE_RATIO,
    CAPACITY_WEIGHT_SAVINGS_BUFFER,
    CAPACITY_WEIGHT_DEBT_RATIO,
)
from app.ml.risk_tolerance_config import (
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    TOLERANCE_QUESTIONS,
    RAW_SCORE_MIN,
    RAW_SCORE_MAX,
)


# ── Shared fixtures ──────────────────────────────────────────────────────────

# Most conservative possible answers: all 1-point options → raw score = 13
MIN_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "sure_1000",           # 1
    "gl02_risk_comfort": "not_comfortable",              # 1
    "gl03_investment_experience": "not_at_all",          # 1
    "gl04_risk_vs_return": "least_risk_least_return",    # 1
    "gl05_investment_knowledge": "nothing",               # 1
    "gl06_portfolio_loss_reaction": "sell_all",           # 1
    "gl07_income_stability": "very_unstable",             # 1
    "gl08_time_horizon": "under_1_year",                  # 1
    "gl09_insurance_coverage": "none",                    # 1
    "gl10_emergency_fund": "none",                        # 1
    "gl11_borrow_to_invest": "strongly_disagree",         # 1
    "gl12_speculative_investments": "never",               # 1
    "gl13_life_stage": "near_retirement_dependents",      # 1
}

# Most aggressive possible answers: all max-point options → raw score = 51
MAX_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "equal_chance_5000",     # 3
    "gl02_risk_comfort": "totally_comfortable",           # 4
    "gl03_investment_experience": "very_experienced",     # 4
    "gl04_risk_vs_return": "above_avg_risk_above_avg_return",  # 4
    "gl05_investment_knowledge": "extensive",              # 4
    "gl06_portfolio_loss_reaction": "buy_more",            # 4
    "gl07_income_stability": "very_stable",                # 4
    "gl08_time_horizon": "over_10_years",                  # 4
    "gl09_insurance_coverage": "more_than_adequate",       # 4
    "gl10_emergency_fund": "over_6_months",                # 4
    "gl11_borrow_to_invest": "strongly_agree",             # 4
    "gl12_speculative_investments": "frequently",          # 4
    "gl13_life_stage": "early_career_no_dependents",       # 4
}

# Moderate responses: mix of 2s and 3s → raw score = 30
MID_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "sure_1000",             # 1 (only 2 options: 1 or 3)
    "gl02_risk_comfort": "somewhat_comfortable",          # 2
    "gl03_investment_experience": "experienced",          # 3
    "gl04_risk_vs_return": "avg_risk_avg_return",         # 3
    "gl05_investment_knowledge": "moderate",               # 3
    "gl06_portfolio_loss_reaction": "hold",                # 3
    "gl07_income_stability": "stable",                     # 3
    "gl08_time_horizon": "5_to_10_years",                  # 3
    "gl09_insurance_coverage": "adequate",                 # 3
    "gl10_emergency_fund": "3_to_6_months",                # 3
    "gl11_borrow_to_invest": "disagree",                   # 2
    "gl12_speculative_investments": "rarely",               # 2
    "gl13_life_stage": "mid_career_no_dependents",         # 3
}
# Raw total: 1 + 2 + 3 + 3 + 3 + 3 + 3 + 3 + 3 + 3 + 2 + 2 + 3 = 34


# ── Part 1: Risk Tolerance Scoring ───────────────────────────────────────────

class TestScoreRiskTolerance:
    def test_questionnaire_has_13_items(self):
        """Verify we have exactly 13 questions per the G&L scale."""
        assert len(TOLERANCE_QUESTIONS) == 13

    def test_raw_score_bounds(self):
        """Verify computed min/max match the config constants."""
        computed_min = sum(min(v for _, v in q["options"]) for q in TOLERANCE_QUESTIONS)
        computed_max = sum(max(v for _, v in q["options"]) for q in TOLERANCE_QUESTIONS)
        assert computed_min == RAW_SCORE_MIN
        assert computed_max == RAW_SCORE_MAX

    def test_lowest_possible_score(self):
        """All most-conservative answers → raw=13, normalized=0.0, Conservative."""
        result = score_risk_tolerance(MIN_RESPONSES)
        assert result["raw_score"] == 13
        assert result["tolerance_score"] == 0.0
        assert result["tolerance_category"] == "Conservative"
        assert result["questionnaire_version"] == RISK_TOLERANCE_QUESTIONNAIRE_VERSION

    def test_highest_possible_score(self):
        """All most-aggressive answers → raw=51, normalized=100.0, Aggressive."""
        result = score_risk_tolerance(MAX_RESPONSES)
        assert result["raw_score"] == 51
        assert result["tolerance_score"] == 100.0
        assert result["tolerance_category"] == "Aggressive"

    def test_midpoint_score_is_moderate(self):
        """Mixed 2s/3s → score falls in Moderate band (34–66)."""
        result = score_risk_tolerance(MID_RESPONSES)
        assert result["raw_score"] == 34
        # normalized = (34 - 13) / (51 - 13) * 100 = 21/38 * 100 ≈ 55.26
        assert 34 <= result["tolerance_score"] <= 66
        assert result["tolerance_category"] == "Moderate"

    def test_normalization_formula(self):
        """Verify the linear normalization produces expected values."""
        assert _normalize_tolerance_score(13) == 0.0
        assert _normalize_tolerance_score(51) == 100.0
        # Midpoint: (32 - 13)/(51 - 13)*100 = 19/38*100 = 50.0
        assert _normalize_tolerance_score(32) == 50.0

    def test_band_boundary_conservative_to_moderate(self):
        """Test the exact boundary between Conservative (≤33) and Moderate (34+)."""
        # Normalized score of 33 → Conservative
        # raw_for_33 = 13 + 33/100 * 38 = 13 + 12.54 = 25.54 → raw 25
        # normalized(25) = (25-13)/38*100 = 31.57 → Conservative
        # normalized(26) = (26-13)/38*100 = 34.21 → Moderate
        assert score_to_category(33.0) == "Conservative"
        assert score_to_category(33.5) == "Moderate"  # 33.5 > 33
        assert score_to_category(34.0) == "Moderate"

    def test_band_boundary_moderate_to_aggressive(self):
        """Test the exact boundary between Moderate (≤66) and Aggressive (67+)."""
        assert score_to_category(66.0) == "Moderate"
        assert score_to_category(66.5) == "Moderate"  # 66.5 ≤ 66? No, > 66
        assert score_to_category(67.0) == "Aggressive"

    def test_missing_question_raises_validation_error(self):
        incomplete = dict(MIN_RESPONSES)
        del incomplete["gl07_income_stability"]
        with pytest.raises(RiskToleranceValidationError) as exc:
            score_risk_tolerance(incomplete)
        assert "gl07_income_stability" in str(exc.value)

    def test_invalid_option_raises_validation_error(self):
        invalid = dict(MIN_RESPONSES, gl06_portfolio_loss_reaction="panic_and_cry")
        with pytest.raises(RiskToleranceValidationError) as exc:
            score_risk_tolerance(invalid)
        assert "gl06_portfolio_loss_reaction" in str(exc.value)
        assert "panic_and_cry" in str(exc.value)

    def test_non_dict_input_raises_validation_error(self):
        with pytest.raises(RiskToleranceValidationError):
            score_risk_tolerance("not_a_dict")

    def test_all_questions_have_display_text(self):
        """Every question id must have a corresponding display text entry."""
        from app.ml.risk_tolerance_config import QUESTION_DISPLAY_TEXT
        for q in TOLERANCE_QUESTIONS:
            qid = q["id"]
            assert qid in QUESTION_DISPLAY_TEXT, f"Missing display text for {qid}"
            dt = QUESTION_DISPLAY_TEXT[qid]
            assert "text" in dt
            assert "options" in dt
            # Every option_id in the question must have display text
            for opt_id, _ in q["options"]:
                assert opt_id in dt["options"], (
                    f"Missing display text for option '{opt_id}' in question '{qid}'"
                )


# ── Part 2: Risk Capacity Computation ────────────────────────────────────────

class TestComputeRiskCapacity:
    def test_insufficient_data_zero_income(self):
        """Zero income → insufficient_data, capacity_score is None."""
        res = compute_risk_capacity(
            monthly_reliable_income=0.0,
            income_stability_cv=0.10,
            recurring_obligation=1000.0,
            essential_expense=2000.0,
            disposable_income=1000.0,
            emergency_fund_months=6.0,
        )
        assert res["capacity_category"] == "insufficient_data"
        assert res["capacity_score"] is None
        assert "reason" in res["evidence"]

    def test_insufficient_data_negative_income(self):
        res = compute_risk_capacity(
            monthly_reliable_income=-5000.0,
            income_stability_cv=0.10,
            recurring_obligation=1000.0,
            essential_expense=2000.0,
            disposable_income=1000.0,
            emergency_fund_months=6.0,
        )
        assert res["capacity_category"] == "insufficient_data"
        assert res["capacity_score"] is None

    def test_no_savings_data_produces_low_score(self):
        """Missing emergency fund data → savings_buffer factor = 0, lowering score."""
        res = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=None,
        )
        # capacity_score should not be None (we still compute, just 0 for savings)
        assert res["capacity_score"] is not None
        assert res["factor_scores"]["savings_buffer"] == 0.0

    def test_all_factors_excellent(self):
        """All factors at best levels → score near 100."""
        res = compute_risk_capacity(
            monthly_reliable_income=200_000.0,
            income_stability_cv=0.02,         # Very stable (< 0.05 → 100)
            recurring_obligation=0.0,          # No debt (0% → 100)
            essential_expense=40_000.0,        # 40k / 200k = 20% (< 30% → 100)
            disposable_income=160_000.0,
            emergency_fund_months=15.0,        # 15 months (>= 12 → 100)
        )
        assert res["capacity_score"] == 100.0
        assert res["capacity_category"] == "Aggressive"
        for factor_score in res["factor_scores"].values():
            assert factor_score == 100.0

    def test_all_factors_poor(self):
        """All factors at worst levels → score near 0."""
        res = compute_risk_capacity(
            monthly_reliable_income=10_000.0,
            income_stability_cv=0.55,          # Very unstable (>= 0.50 → 0)
            recurring_obligation=7_000.0,      # 70% debt ratio (>= 60% → 0)
            essential_expense=2_500.0,         # (7000+2500)/10000 = 95% (>= 90% → 0)
            disposable_income=500.0,
            emergency_fund_months=0.0,         # No buffer → 0
        )
        assert res["capacity_score"] == 0.0
        assert res["capacity_category"] == "Conservative"

    def test_very_high_debt_lowers_score(self):
        """High recurring obligations push debt factor and overall score down."""
        res = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.05,          # stable → 100
            recurring_obligation=65_000.0,     # 65% → 0 (>= 60%)
            essential_expense=20_000.0,        # (65k+20k)/100k = 85% → low
            disposable_income=15_000.0,
            emergency_fund_months=6.0,         # moderate → 50
        )
        assert res["factor_scores"]["debt_ratio"] == 0.0
        assert res["capacity_score"] < 50

    def test_income_stability_factor_normalization(self):
        """Verify the income stability factor normalizes correctly."""
        # CV = 0.05 (at LOW threshold) → 100
        res_best = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.05,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=6.0,
        )
        assert res_best["factor_scores"]["income_stability"] == 100.0

        # CV = 0.50 (at HIGH threshold) → 0
        res_worst = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.50,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=6.0,
        )
        assert res_worst["factor_scores"]["income_stability"] == 0.0

        # CV = 0.275 (midpoint) → 50.0
        res_mid = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.275,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=6.0,
        )
        assert res_mid["factor_scores"]["income_stability"] == 50.0

    def test_savings_buffer_factor_normalization(self):
        """Verify the savings buffer factor normalizes correctly."""
        # 0 months → 0
        res_zero = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=0.0,
        )
        assert res_zero["factor_scores"]["savings_buffer"] == 0.0

        # 12 months → 100
        res_full = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=12.0,
        )
        assert res_full["factor_scores"]["savings_buffer"] == 100.0

        # 6 months → 50
        res_half = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=6.0,
        )
        assert res_half["factor_scores"]["savings_buffer"] == 50.0

    def test_weights_sum_to_one(self):
        """Capacity factor weights must sum to 1.0."""
        total = (
            CAPACITY_WEIGHT_INCOME_STABILITY
            + CAPACITY_WEIGHT_EXPENSE_RATIO
            + CAPACITY_WEIGHT_SAVINGS_BUFFER
            + CAPACITY_WEIGHT_DEBT_RATIO
        )
        assert abs(total - 1.0) < 1e-9

    def test_factor_breakdown_categories(self):
        """factor_breakdown should contain categorical labels for each factor."""
        res = compute_risk_capacity(
            monthly_reliable_income=100_000.0,
            income_stability_cv=0.10,
            recurring_obligation=10_000.0,
            essential_expense=30_000.0,
            disposable_income=60_000.0,
            emergency_fund_months=6.0,
        )
        fb = res["factor_breakdown"]
        valid_cats = {"Conservative", "Moderate", "Aggressive"}
        assert fb["income_stability"] in valid_cats
        assert fb["debt_burden"] in valid_cats
        assert fb["emergency_fund"] in valid_cats
        assert fb["disposable_income"] in valid_cats


# ── Part 3: Normalization helpers ────────────────────────────────────────────

class TestNormalizationHelpers:
    def test_factor_inverse_at_boundaries(self):
        assert _normalize_factor_inverse(0.0, 0.0, 1.0) == 100.0
        assert _normalize_factor_inverse(1.0, 0.0, 1.0) == 0.0
        assert _normalize_factor_inverse(0.5, 0.0, 1.0) == 50.0

    def test_factor_inverse_clamps(self):
        assert _normalize_factor_inverse(-1.0, 0.0, 1.0) == 100.0
        assert _normalize_factor_inverse(2.0, 0.0, 1.0) == 0.0

    def test_factor_direct_at_boundaries(self):
        assert _normalize_factor_direct(0.0, 0.0, 12.0) == 0.0
        assert _normalize_factor_direct(12.0, 0.0, 12.0) == 100.0
        assert _normalize_factor_direct(6.0, 0.0, 12.0) == 50.0

    def test_factor_direct_clamps(self):
        assert _normalize_factor_direct(-5.0, 0.0, 12.0) == 0.0
        assert _normalize_factor_direct(20.0, 0.0, 12.0) == 100.0


# ── Part 4: Blending Logic ──────────────────────────────────────────────────

class TestBlendRiskScores:
    def test_equal_scores_produce_same_blend(self):
        result = blend_risk_scores(60.0, 60.0)
        assert result["final_risk_score"] == 60.0
        assert result["risk_category"] == "Moderate"
        assert result["mismatch"] is False
        assert result["used_tolerance_only"] is False

    def test_5050_blend_arithmetic(self):
        result = blend_risk_scores(80.0, 40.0)
        expected = 80.0 * BLEND_WEIGHT_TOLERANCE + 40.0 * BLEND_WEIGHT_CAPACITY
        assert result["final_risk_score"] == expected
        assert result["risk_category"] == "Moderate"  # 60 is Moderate

    def test_tolerance_only_fallback(self):
        result = blend_risk_scores(75.0, None)
        assert result["final_risk_score"] == 75.0
        assert result["risk_category"] == "Aggressive"
        assert result["used_tolerance_only"] is True
        assert result["capacity_score"] is None
        assert result["mismatch"] is False

    def test_mismatch_detected_when_divergence_exceeds_threshold(self):
        # Tolerance = 80, Capacity = 40 → difference = 40 > 30
        result = blend_risk_scores(80.0, 40.0)
        assert result["mismatch"] is True

    def test_no_mismatch_within_threshold(self):
        # Tolerance = 60, Capacity = 50 → difference = 10 < 30
        result = blend_risk_scores(60.0, 50.0)
        assert result["mismatch"] is False

    def test_mismatch_exactly_at_threshold(self):
        # Difference = 30 exactly — not greater than 30, so no mismatch
        result = blend_risk_scores(65.0, 35.0)
        assert result["mismatch"] is False

    def test_mismatch_just_over_threshold(self):
        result = blend_risk_scores(65.5, 35.0)
        assert result["mismatch"] is True

    def test_blend_weights_sum_to_one(self):
        assert abs(BLEND_WEIGHT_TOLERANCE + BLEND_WEIGHT_CAPACITY - 1.0) < 1e-9

    def test_conservative_result(self):
        result = blend_risk_scores(10.0, 20.0)
        assert result["risk_category"] == "Conservative"

    def test_aggressive_result(self):
        result = blend_risk_scores(90.0, 80.0)
        assert result["risk_category"] == "Aggressive"


# ── Part 5: score_to_category ────────────────────────────────────────────────

class TestScoreToCategory:
    @pytest.mark.parametrize("score,expected", [
        (0.0, "Conservative"),
        (10.0, "Conservative"),
        (33.0, "Conservative"),
        (33.5, "Moderate"),
        (34.0, "Moderate"),
        (50.0, "Moderate"),
        (66.0, "Moderate"),
        (66.5, "Moderate"),
        (67.0, "Aggressive"),
        (85.0, "Aggressive"),
        (100.0, "Aggressive"),
    ])
    def test_category_mapping(self, score, expected):
        assert score_to_category(score) == expected


# ── Part 6: Orchestration (build_risk_profile) ────────────────────────────────

class TestBuildRiskProfile:
    @patch("app.ml.risk_profiler.generate_risk_explanation",
           return_value="Test explanation.")
    def test_build_risk_profile_end_to_end(self, mock_explain):
        """Full pipeline: max-tolerance + excellent financials → Aggressive."""
        profile = build_risk_profile(
            user_id="user123",
            tolerance_responses=MAX_RESPONSES,
            financial_inputs={
                "monthly_reliable_income": 200_000.0,
                "income_stability_cv": 0.02,
                "recurring_obligation": 0.0,
                "essential_expense": 40_000.0,
                "disposable_income": 160_000.0,
                "emergency_fund_months": 15.0,
            },
        )
        assert profile["user_id"] == "user123"
        assert profile["tolerance_score"] == 100.0
        assert profile["tolerance_category"] == "Aggressive"
        assert profile["capacity_score"] == 100.0
        assert profile["capacity_category"] == "Aggressive"
        assert profile["final_risk_score"] == 100.0
        assert profile["final_category"] == "Aggressive"
        assert profile["mismatch"] is False
        assert profile["used_tolerance_only"] is False
        assert profile["llm_explanation"] == "Test explanation."

    @patch("app.ml.risk_profiler.generate_risk_explanation",
           return_value="Tolerance-only assessment.")
    def test_build_risk_profile_tolerance_only(self, mock_explain):
        """No financial data → falls back to tolerance only."""
        profile = build_risk_profile(
            user_id="user456",
            tolerance_responses=MAX_RESPONSES,
            financial_inputs={
                "monthly_reliable_income": 0.0,
                "income_stability_cv": 0.0,
                "recurring_obligation": 0.0,
                "essential_expense": 0.0,
                "disposable_income": 0.0,
                "emergency_fund_months": None,
            },
        )
        assert profile["tolerance_category"] == "Aggressive"
        assert profile["capacity_category"] == "insufficient_data"
        assert profile["used_tolerance_only"] is True
        assert profile["final_risk_score"] == 100.0
        assert profile["final_category"] == "Aggressive"

    @patch("app.ml.risk_profiler.generate_risk_explanation",
           return_value="Mismatch detected.")
    def test_build_risk_profile_mismatch(self, mock_explain):
        """High tolerance + poor capacity → mismatch flagged."""
        profile = build_risk_profile(
            user_id="user789",
            tolerance_responses=MAX_RESPONSES,
            financial_inputs={
                "monthly_reliable_income": 10_000.0,
                "income_stability_cv": 0.55,
                "recurring_obligation": 7_000.0,
                "essential_expense": 2_500.0,
                "disposable_income": 500.0,
                "emergency_fund_months": 0.0,
            },
        )
        assert profile["tolerance_score"] == 100.0
        assert profile["capacity_score"] == 0.0
        assert profile["mismatch"] is True
        # Blend: 100 * 0.5 + 0 * 0.5 = 50 → Moderate
        assert profile["final_risk_score"] == 50.0
        assert profile["final_category"] == "Moderate"

    def test_build_risk_profile_output_schema(self):
        """Verify all required keys are present in output."""
        with patch("app.ml.risk_profiler.generate_risk_explanation",
                    return_value="Schema test."):
            profile = build_risk_profile(
                user_id="user_schema",
                tolerance_responses=MID_RESPONSES,
                financial_inputs={
                    "monthly_reliable_income": 100_000.0,
                    "income_stability_cv": 0.10,
                    "recurring_obligation": 10_000.0,
                    "essential_expense": 30_000.0,
                    "disposable_income": 60_000.0,
                    "emergency_fund_months": 6.0,
                },
            )

        required_keys = {
            "user_id", "tolerance_responses", "questionnaire_version",
            "tolerance_raw_score", "tolerance_score", "tolerance_category",
            "capacity_score", "capacity_category", "factor_scores",
            "factor_breakdown", "evidence", "final_risk_score",
            "final_category", "mismatch", "used_tolerance_only",
            "llm_explanation",
        }
        assert required_keys.issubset(set(profile.keys()))


# ── Part 7: LLM Explanation (fallback) ───────────────────────────────────────

class TestGenerateRiskExplanation:
    def test_fallback_explanation_tolerance_only(self):
        """When LLM is unavailable, deterministic fallback should mention tolerance-only."""
        with patch.dict("os.environ", {"GROQ_API_KEY": ""}, clear=False):
            explanation = generate_risk_explanation(
                tolerance_score=75.0,
                capacity_score=None,
                final_risk_score=75.0,
                risk_category="Aggressive",
                mismatch=False,
                used_tolerance_only=True,
            )
        assert "Aggressive" in explanation
        assert "questionnaire" in explanation.lower() or "tolerance" in explanation.lower()

    def test_fallback_explanation_mismatch(self):
        """Fallback explanation should mention the mismatch."""
        with patch.dict("os.environ", {"GROQ_API_KEY": ""}, clear=False):
            explanation = generate_risk_explanation(
                tolerance_score=80.0,
                capacity_score=30.0,
                final_risk_score=55.0,
                risk_category="Moderate",
                mismatch=True,
                used_tolerance_only=False,
            )
        assert "80" in explanation or "comfort" in explanation.lower()
        assert "30" in explanation or "capacity" in explanation.lower()

    def test_fallback_explanation_aligned(self):
        """When scores align, fallback should note the alignment."""
        with patch.dict("os.environ", {"GROQ_API_KEY": ""}, clear=False):
            explanation = generate_risk_explanation(
                tolerance_score=55.0,
                capacity_score=60.0,
                final_risk_score=57.5,
                risk_category="Moderate",
                mismatch=False,
                used_tolerance_only=False,
            )
        assert "aligned" in explanation.lower() or "confidence" in explanation.lower()


# ── Part 8: Grable-Lytton Known Score Bands ──────────────────────────────────
#
# These tests verify that known G&L score ranges map to the expected
# categories per the original research instrument boundaries.

class TestGrableLyttonScoreBands:
    """
    Based on the original Grable & Lytton scoring mapped to our 51 max:
    - Raw 13–25: Below-average risk tolerance (maps to Conservative via normalization)
    - Raw 26–38: Average risk tolerance (maps to Moderate)
    - Raw 39–51: Above-average risk tolerance (maps to Aggressive)
    """

    def test_low_range_is_conservative(self):
        """Raw 13-25 → normalized ≤ 31.57 → Conservative."""
        for raw in [13, 18, 25]:
            normalized = _normalize_tolerance_score(raw)
            if raw <= 25:
                # (25-13)/(51-13)*100 = 31.57 → Conservative
                assert normalized <= 33.0, f"raw={raw}, normalized={normalized}"

    def test_mid_range_is_moderate(self):
        """Raw 26-38 → normalized 34.21–65.78 → Moderate."""
        for raw in [26, 32, 38]:
            normalized = _normalize_tolerance_score(raw)
            assert 34 <= normalized <= 66, f"raw={raw}, normalized={normalized}"

    def test_high_range_is_aggressive(self):
        """Raw 39-51 → normalized 68.42–100 → Aggressive."""
        for raw in [39, 45, 51]:
            normalized = _normalize_tolerance_score(raw)
            assert normalized >= 67, f"raw={raw}, normalized={normalized}"

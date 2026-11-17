"""
Unit tests for app.ml.risk_profiler (3-Part Grable-Lytton adapted hybrid system).

Tests:
  - Normalizers (direct/inverse) at boundaries; score_to_category boundaries (33, 34, 66, 67).
  - Raw score range derived from the question set equals the true min/max; best and worst answers map to exactly 100 and 0.
  - Capacity: declared-only path, statements-only path, mixed path with discrepancy, None-factor renormalization,
    modifiers and clamping, no double counting (changing monthly_emi changes only debt_ratio effects, not expense_ratio).
  - Mismatch: high tolerance + low capacity is capped; low tolerance + high capacity is not pushed up; binding_constraint is correct.
  - build_risk_profile makes no LLM/network call (pure function).
  - Old-profile loading and migration paths.
  - RiskContext goal horizon caps; emergency-fund-first and high-debt rules in risk_framing.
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
    compute_goal_effective_category,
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
    EMPLOYMENT_CV_PROXY,
    MISMATCH_MARGIN,
)
from app.ml.risk_framing import (
    RiskContext,
    get_loan_verdict_framing,
    LOAN_VERDICT_FRAMING,
)
from app.db.risk_profile_repository import normalize_legacy_profile_doc


# ── Shared fixtures ──────────────────────────────────────────────────────────

MIN_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "sure_1000",           # 1
    "gl02_risk_comfort": "not_comfortable",              # 1
    "gl03_investment_experience": "not_at_all",          # 1
    "gl04_risk_vs_return": "least_risk_least_return",    # 1
    "gl05_investment_knowledge": "nothing",               # 1
    "gl06_portfolio_loss_reaction": "sell_all",           # 1
    "gl12_speculative_investments": "never",               # 1
}

MAX_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "equal_chance_5000",     # 3
    "gl02_risk_comfort": "totally_comfortable",           # 4
    "gl03_investment_experience": "very_experienced",     # 4
    "gl04_risk_vs_return": "above_avg_risk_above_avg_return",  # 4
    "gl05_investment_knowledge": "extensive",              # 4
    "gl06_portfolio_loss_reaction": "buy_more",            # 4
    "gl12_speculative_investments": "frequently",          # 4
}

MID_RESPONSES = {
    "gl01_guaranteed_vs_gamble": "sure_1000",             # 1
    "gl02_risk_comfort": "somewhat_comfortable",          # 2
    "gl03_investment_experience": "experienced",          # 3
    "gl04_risk_vs_return": "avg_risk_avg_return",         # 3
    "gl05_investment_knowledge": "moderate",               # 3
    "gl06_portfolio_loss_reaction": "hold",                # 3
    "gl12_speculative_investments": "rarely",               # 2
}


# ── Part 1: Normalizers and Category Boundaries ──────────────────────────────

class TestNormalizersAndBoundaries:
    def test_score_to_category_boundaries(self):
        assert score_to_category(0.0) == "Conservative"
        assert score_to_category(33.0) == "Conservative"
        assert score_to_category(34.0) == "Moderate"
        assert score_to_category(50.0) == "Moderate"
        assert score_to_category(66.0) == "Moderate"
        assert score_to_category(67.0) == "Aggressive"
        assert score_to_category(100.0) == "Aggressive"

    def test_normalize_factor_inverse_boundaries(self):
        # lower is better (e.g., low=0.05, high=0.50)
        assert _normalize_factor_inverse(0.02, 0.05, 0.50) == 100.0
        assert _normalize_factor_inverse(0.05, 0.05, 0.50) == 100.0
        assert _normalize_factor_inverse(0.50, 0.05, 0.50) == 0.0
        assert _normalize_factor_inverse(0.60, 0.05, 0.50) == 0.0
        # Midpoint: (0.05 + 0.50) / 2 = 0.275 -> 50.0
        assert _normalize_factor_inverse(0.275, 0.05, 0.50) == 50.0

    def test_normalize_factor_direct_boundaries(self):
        # higher is better (e.g., low=0.0, high=12.0)
        assert _normalize_factor_direct(-1.0, 0.0, 12.0) == 0.0
        assert _normalize_factor_direct(0.0, 0.0, 12.0) == 0.0
        assert _normalize_factor_direct(12.0, 0.0, 12.0) == 100.0
        assert _normalize_factor_direct(15.0, 0.0, 12.0) == 100.0
        # Midpoint: 6.0 -> 50.0
        assert _normalize_factor_direct(6.0, 0.0, 12.0) == 50.0


# ── Part 2: Tolerance Scoring & Dynamic Bounds ──────────────────────────────

class TestRiskToleranceScoring:
    def test_raw_score_bounds_derived_from_question_set(self):
        true_min = sum(min(pts for _, pts in q["options"]) for q in TOLERANCE_QUESTIONS)
        true_max = sum(max(pts for _, pts in q["options"]) for q in TOLERANCE_QUESTIONS)
        assert RAW_SCORE_MIN == true_min
        assert RAW_SCORE_MAX == true_max
        assert RAW_SCORE_MIN == 7
        assert RAW_SCORE_MAX == 27

    def test_min_responses_map_to_zero(self):
        result = score_risk_tolerance(MIN_RESPONSES)
        assert result["raw_score"] == RAW_SCORE_MIN
        assert result["tolerance_score"] == 0.0
        assert result["tolerance_category"] == "Conservative"

    def test_max_responses_map_to_hundred(self):
        result = score_risk_tolerance(MAX_RESPONSES)
        assert result["raw_score"] == RAW_SCORE_MAX
        assert result["tolerance_score"] == 100.0
        assert result["tolerance_category"] == "Aggressive"

    def test_mid_responses_scoring(self):
        result = score_risk_tolerance(MID_RESPONSES)
        assert RAW_SCORE_MIN < result["raw_score"] < RAW_SCORE_MAX
        assert 0.0 < result["tolerance_score"] < 100.0
        assert result["tolerance_category"] == "Moderate"

    def test_missing_question_raises_validation_error(self):
        incomplete = dict(MIN_RESPONSES)
        del incomplete["gl01_guaranteed_vs_gamble"]
        with pytest.raises(RiskToleranceValidationError, match="Missing response for question 'gl01_guaranteed_vs_gamble'"):
            score_risk_tolerance(incomplete)

    def test_invalid_option_raises_validation_error(self):
        invalid = dict(MIN_RESPONSES)
        invalid["gl01_guaranteed_vs_gamble"] = "not_an_option"
        with pytest.raises(RiskToleranceValidationError, match="Invalid option 'not_an_option'"):
            score_risk_tolerance(invalid)


# ── Part 3: Capacity Scoring (Dual Sources, Modifiers, No Double Counting) ──

class TestRiskCapacityScoring:
    def test_declared_buffer_includes_debt_and_never_fabricates_zero_burn_runway(self):
        declaration = {"monthly_income": 100000, "employment_type": "private",
                       "essential_expenses": 30000, "monthly_emi": 10000, "liquid_savings": 180000}
        assessed = compute_risk_capacity(financial_declaration=declaration)
        assert assessed["evidence"]["emergency_fund_months"] == 4.5
        unknown = compute_risk_capacity(financial_declaration={**declaration, "essential_expenses": 0, "monthly_emi": 0})
        assert unknown["factor_scores"]["savings_buffer"] is None
        assert unknown["data_source"]["savings_buffer"] == "none"

    def test_declared_only_path(self):
        decl = {
            "monthly_income": 100000.0,
            "employment_type": "private",  # proxy CV = 0.08
            "essential_expenses": 30000.0,  # expense ratio = 0.30
            "monthly_emi": 10000.0,        # debt ratio = 0.10
            "liquid_savings": 180000.0,    # buffer = 180000 / (30000 + 10000) = 4.5 months
            "dependents": 0,
            "has_health_insurance": True,
            "has_life_insurance": True,
        }
        res = compute_risk_capacity(financial_declaration=decl)
        assert res["confidence"] == "low"
        assert res["capacity_score"] is not None
        assert 0.0 <= res["capacity_score"] <= 100.0
        assert all(res["data_source"][k] == "declared" for k in ["income_stability", "expense_ratio", "savings_buffer", "debt_ratio"])

    def test_statements_only_path(self):
        stmt = {
            "monthly_reliable_income": 100000.0,
            "income_stability_cv": 0.05,
            "recurring_obligation": 10000.0,
            "essential_expense": 30000.0,
            "emergency_fund_months": 6.0,
        }
        res = compute_risk_capacity(statement_inputs=stmt, has_sufficient_statements=True)
        assert res["confidence"] == "high"
        assert res["capacity_score"] is not None
        assert all(res["data_source"][k] == "statements" for k in ["income_stability", "expense_ratio", "savings_buffer", "debt_ratio"])

    def test_mixed_path_with_discrepancy(self):
        decl = {
            "monthly_income": 50000.0,  # Discrepancy > 20% vs statement 100000.0
            "employment_type": "govt",
            "essential_expenses": 20000.0,
            "monthly_emi": 5000.0,
            "liquid_savings": 100000.0,
            "dependents": 1,
            "has_health_insurance": True,
            "has_life_insurance": True,
        }
        stmt = {
            "monthly_reliable_income": 100000.0,
            "income_stability_cv": 0.05,
            "recurring_obligation": 10000.0,
            "essential_expense": 30000.0,
            "emergency_fund_months": 6.0,
        }
        res = compute_risk_capacity(
            financial_declaration=decl,
            statement_inputs=stmt,
            has_sufficient_statements=True,
        )
        assert res["declaration_discrepancy"] is not None
        assert res["declaration_discrepancy"]["statement_income"] == 100000.0
        assert res["declaration_discrepancy"]["declared_income"] == 50000.0
        assert res["evidence"]["monthly_reliable_income"] == 100000.0  # Statements win

    def test_no_double_counting_debt_vs_expense(self):
        decl1 = {
            "monthly_income": 100000.0,
            "employment_type": "private",
            "essential_expenses": 30000.0,
            "monthly_emi": 0.0,
            "liquid_savings": 180000.0,
        }
        decl2 = dict(decl1)
        decl2["monthly_emi"] = 30000.0  # Increase EMI only

        res1 = compute_risk_capacity(financial_declaration=decl1)
        res2 = compute_risk_capacity(financial_declaration=decl2)

        # Expense ratio score must be UNCHANGED because expense_ratio uses essential_expenses ONLY
        assert res1["factor_scores"]["expense_ratio"] == res2["factor_scores"]["expense_ratio"]
        # Debt ratio score must drop
        assert res1["factor_scores"]["debt_ratio"] > res2["factor_scores"]["debt_ratio"]

    def test_none_factor_renormalization(self):
        # Missing liquid_savings and statement buffer -> savings_buffer is None
        stmt = {
            "monthly_reliable_income": 100000.0,
            "income_stability_cv": 0.05,
            "recurring_obligation": 10000.0,
            "essential_expense": 30000.0,
            "emergency_fund_months": None,
        }
        res = compute_risk_capacity(statement_inputs=stmt, has_sufficient_statements=True)
        assert res["factor_scores"]["savings_buffer"] is None
        assert "savings_buffer" in res["evidence"]["omitted_factors"]
        assert res["capacity_score"] is not None
        # Must renormalize remaining weights (0.25 + 0.25 + 0.20 = 0.70), never score unknown as 0!
        assert res["capacity_score"] > 50.0

    def test_modifiers_and_clamping(self):
        # Test penalty deduction
        decl_penalties = {
            "monthly_income": 100000.0,
            "employment_type": "govt",
            "essential_expenses": 30000.0,
            "monthly_emi": 0.0,
            "liquid_savings": 360000.0,
            "has_health_insurance": False,  # -5
            "has_life_insurance": False,    # -5 (with dependents)
            "dependents": 5,                # -3 * 5 = -15, capped at -10
        }
        res_penalties = compute_risk_capacity(financial_declaration=decl_penalties)
        assert res_penalties["evidence"]["modifiers_applied"] == -20.0  # -5 + -5 + -10


# ── Part 4: Blending & Mismatch Capping ──────────────────────────────────────

class TestRiskBlendingAndMismatch:
    def test_mismatch_high_tolerance_low_capacity_capped(self):
        # tolerance = 90, capacity = 30 -> divergence = 60 (>30 threshold)
        # blended = 0.5*90 + 0.5*30 = 60
        # cap enabled: min(60, capacity + 10) = min(60, 40) = 40.0
        res = blend_risk_scores(tolerance_score=90.0, capacity_score=30.0)
        assert res["mismatch"] is True
        assert res["binding_constraint"] == "capacity"
        assert res["final_risk_score"] == 40.0
        assert res["risk_category"] == "Moderate"

    def test_mismatch_high_capacity_low_tolerance_not_pushed_up(self):
        # tolerance = 25, capacity = 85 -> divergence = 60
        # blended = 55.0
        # cap enabled: min(blended, tolerance) = min(55, 25) = 25.0
        res = blend_risk_scores(tolerance_score=25.0, capacity_score=85.0)
        assert res["mismatch"] is True
        assert res["binding_constraint"] == "tolerance"
        assert res["final_risk_score"] == 25.0
        assert res["risk_category"] == "Conservative"

    def test_no_mismatch(self):
        # tolerance = 50, capacity = 60 -> divergence = 10 (<= 30)
        res = blend_risk_scores(tolerance_score=50.0, capacity_score=60.0)
        assert res["mismatch"] is False
        assert res["binding_constraint"] == "none"
        assert res["final_risk_score"] == 55.0


def test_build_profile_uses_real_attitude_answers_and_keeps_zero_score():
    declaration = {"monthly_income": 100000, "employment_type": "private",
                   "essential_expenses": 20000, "monthly_emi": 0, "liquid_savings": 240000}
    low = build_risk_profile("owner", MIN_RESPONSES, financial_declaration=declaration)
    high = build_risk_profile("owner", MAX_RESPONSES, financial_declaration=declaration)
    assert low["tolerance_score"] == 0
    assert high["tolerance_score"] == 100
    assert low["final_risk_score"] == 0
    assert low["binding_constraint"] == "tolerance"
    assert high["final_risk_score"] > low["final_risk_score"]
    assert low["capacity_score"] == high["capacity_score"]
    assert low["tolerance_responses"] == MIN_RESPONSES
    assert high["tolerance_responses"] == MAX_RESPONSES


def test_missing_both_scores_has_an_explicit_insufficient_data_explanation():
    with patch("app.ml.risk_profiler.call_llm_with_fallback", None):
        explanation = generate_risk_explanation(None, None, 50, "Moderate", False, False, confidence="low")
    assert "Insufficient information" in explanation
    assert "placeholder" in explanation


def test_legacy_capacity_only_profiles_require_reassessment_and_zero_is_not_missing():
    from app.ml.risk_tolerance_config import RISK_TOLERANCE_QUESTIONNAIRE_VERSION
    doc = {"questionnaire_version": "grable_lytton_adapted_v2", "financial_declaration": {"monthly_income": 50000},
           "tolerance_responses": {}, "tolerance_score": 50, "tolerance_category": "Moderate"}
    assert normalize_legacy_profile_doc(doc)["needs_reassessment"] is True
    zero = normalize_legacy_profile_doc({**doc, "questionnaire_version": RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
                                         "tolerance_responses": MIN_RESPONSES, "tolerance_score": 0,
                                         "final_risk_score": None})
    assert zero["final_risk_score"] == 0
    assert zero["needs_reassessment"] is False


# ── Part 5: Pure Orchestrator (build_risk_profile) ──────────────────────────

class TestBuildRiskProfilePure:
    def test_build_risk_profile_makes_no_llm_or_network_calls(self):
        with patch("app.ml.risk_profiler.generate_risk_explanation") as mock_explain:
            profile = build_risk_profile(
                user_id="user_123",
                tolerance_responses=MID_RESPONSES,
                financial_declaration={
                    "monthly_income": 100000.0,
                    "employment_type": "private",
                    "essential_expenses": 30000.0,
                    "monthly_emi": 10000.0,
                    "liquid_savings": 150000.0,
                },
                goals=[
                    {"goal_type": "house", "horizon_years": 2.0, "may_need_early_withdrawal": False},
                    {"goal_type": "wealth_growth", "horizon_years": 10.0, "may_need_early_withdrawal": False},
                ],
            )
            # Assert mock_explain was NEVER called
            mock_explain.assert_not_called()
            assert profile["user_id"] == "user_123"
            assert "final_risk_score" in profile
            assert profile["goals"][0]["effective_category"] == "Conservative"  # 2.0 yr horizon cap
            assert profile["goals"][1]["effective_category"] == profile["final_category"]


# ── Part 6: Legacy Migration & RiskContext Integration ───────────────────────

class TestLegacyMigrationAndRiskContext:
    def test_normalize_legacy_profile_doc(self):
        old_doc = {
            "user_id": "u1",
            "questionnaire_version": "v1",
            "factor_breakdown": {
                "income_stability": "Moderate",
                "debt_burden": "Conservative",
                "emergency_fund": "Aggressive",
                "disposable_income": "Moderate",
            },
            "tolerance_responses": MIN_RESPONSES,
        }
        norm = normalize_legacy_profile_doc(old_doc)
        assert norm["needs_reassessment"] is True
        assert norm["factor_breakdown"]["debt_ratio"] == "Conservative"
        assert norm["factor_breakdown"]["savings_buffer"] == "Aggressive"
        assert norm["factor_breakdown"]["expense_ratio"] == "Moderate"

    def test_risk_context_rules_in_framing(self):
        # 1. Emergency fund rule: buffer < 3
        ctx_emergency = RiskContext(
            final_category="Moderate",
            buffer_months=1.5,
            debt_ratio=0.10,
            confidence="high",
        )
        framing_emergency = get_loan_verdict_framing("consider_with_caution", ctx_emergency)
        assert framing_emergency["emergency_fund_priority"] is True
        assert "emergency fund must take priority" in framing_emergency["framing_hint"]

        # 2. High debt rule: debt_ratio >= 0.40
        ctx_debt = RiskContext(
            final_category="Moderate",
            buffer_months=6.0,
            debt_ratio=0.45,
            confidence="high",
        )
        framing_debt = get_loan_verdict_framing("consider_with_caution", ctx_debt)
        assert framing_debt["high_debt_warning"] is True
        assert "debt obligations are high" in framing_debt["framing_hint"]

        # 3. Low confidence caveat
        ctx_low = RiskContext(
            final_category="Moderate",
            confidence="low",
        )
        framing_low = get_loan_verdict_framing("recommended", ctx_low)
        assert "declared financial facts" in framing_low["framing_hint"]

    def test_goal_horizon_effective_category(self):
        # Conservative user stays conservative
        assert compute_goal_effective_category("Conservative", 10.0) == "Conservative"
        # Aggressive user capped by short horizon
        assert compute_goal_effective_category("Aggressive", 0.5) == "Conservative"
        assert compute_goal_effective_category("Aggressive", 2.0) == "Conservative"
        assert compute_goal_effective_category("Aggressive", 4.0) == "Moderate"
        assert compute_goal_effective_category("Aggressive", 7.0) == "Aggressive"
        # Early withdrawal forces Conservative
        assert compute_goal_effective_category("Aggressive", 10.0, may_need_early_withdrawal=True) == "Conservative"

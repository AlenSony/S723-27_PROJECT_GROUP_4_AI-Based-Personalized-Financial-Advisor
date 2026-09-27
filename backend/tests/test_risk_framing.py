"""
Unit tests for app.ml.risk_framing — the risk-aware framing module.

Covers:
  - All 12 (verdict, risk_category) combinations in get_loan_verdict_framing()
  - None risk_category fallback behavior
  - "insufficient_data" verdict special case
  - get_surplus_allocation_framing() for all 3 categories + None
  - REGRESSION: loan math is byte-for-byte identical before and after
"""

import copy
import pytest

from app.ml.risk_framing import (
    RISK_CATEGORIES_ORDINAL,
    DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED,
    LOAN_VERDICT_FRAMING,
    get_loan_verdict_framing,
    get_surplus_allocation_framing,
)
from app.agents.loan_based_recommendation_agent.loan_affordability import (
    assess_loan_affordability,
    compute_emi,
    max_safe_loan_amount,
)


# ── get_loan_verdict_framing(): all 12 combinations ─────────────────────────

class TestLoanVerdictFramingAllCombinations:
    """Enumerate and assert all 12 (verdict, risk_category) entries."""

    # ── recommended × 3 ────────────────────────────────────────────────

    def test_recommended_conservative(self):
        result = get_loan_verdict_framing("recommended", "Conservative")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("recommended", "Conservative")]
        assert result["risk_category_used"] == "Conservative"
        assert result["risk_profile_available"] is True

    def test_recommended_moderate(self):
        result = get_loan_verdict_framing("recommended", "Moderate")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("recommended", "Moderate")]
        assert result["risk_category_used"] == "Moderate"
        assert result["risk_profile_available"] is True

    def test_recommended_aggressive(self):
        result = get_loan_verdict_framing("recommended", "Aggressive")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("recommended", "Aggressive")]
        assert result["risk_category_used"] == "Aggressive"
        assert result["risk_profile_available"] is True

    # ── consider_with_caution × 3 ──────────────────────────────────────

    def test_caution_conservative(self):
        result = get_loan_verdict_framing("consider_with_caution", "Conservative")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("consider_with_caution", "Conservative")]
        assert result["risk_category_used"] == "Conservative"
        assert result["risk_profile_available"] is True

    def test_caution_moderate(self):
        result = get_loan_verdict_framing("consider_with_caution", "Moderate")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("consider_with_caution", "Moderate")]
        assert result["risk_category_used"] == "Moderate"
        assert result["risk_profile_available"] is True

    def test_caution_aggressive(self):
        result = get_loan_verdict_framing("consider_with_caution", "Aggressive")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("consider_with_caution", "Aggressive")]
        assert result["risk_category_used"] == "Aggressive"
        assert result["risk_profile_available"] is True

    # ── not_recommended × 3 ────────────────────────────────────────────

    def test_not_recommended_conservative(self):
        result = get_loan_verdict_framing("not_recommended", "Conservative")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("not_recommended", "Conservative")]
        assert result["risk_category_used"] == "Conservative"
        assert result["risk_profile_available"] is True

    def test_not_recommended_moderate(self):
        result = get_loan_verdict_framing("not_recommended", "Moderate")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("not_recommended", "Moderate")]
        assert result["risk_category_used"] == "Moderate"
        assert result["risk_profile_available"] is True

    def test_not_recommended_aggressive(self):
        result = get_loan_verdict_framing("not_recommended", "Aggressive")
        assert result["framing_hint"] == LOAN_VERDICT_FRAMING[("not_recommended", "Aggressive")]
        assert result["risk_category_used"] == "Aggressive"
        assert result["risk_profile_available"] is True

    # ── Verify asymmetry rule: recommended and not_recommended are ────
    #    consistent across categories; consider_with_caution varies.

    def test_recommended_framing_consistent_across_categories(self):
        """All three 'recommended' entries should have the same hint
        (risk category doesn't change an unambiguous positive)."""
        hints = {
            LOAN_VERDICT_FRAMING[("recommended", cat)]
            for cat in RISK_CATEGORIES_ORDINAL
        }
        assert len(hints) == 1, (
            "Recommended framing should be identical across categories"
        )

    def test_not_recommended_framing_consistent_across_categories(self):
        """All three 'not_recommended' entries should have the same hint."""
        hints = {
            LOAN_VERDICT_FRAMING[("not_recommended", cat)]
            for cat in RISK_CATEGORIES_ORDINAL
        }
        assert len(hints) == 1, (
            "Not_recommended framing should be identical across categories"
        )

    def test_caution_framing_varies_across_categories(self):
        """'consider_with_caution' should have DIFFERENT hints per category
        (this is the ambiguous verdict where risk category matters)."""
        hints = {
            LOAN_VERDICT_FRAMING[("consider_with_caution", cat)]
            for cat in RISK_CATEGORIES_ORDINAL
        }
        assert len(hints) == 3, (
            "Consider_with_caution framing should differ per category"
        )


# ── get_loan_verdict_framing(): None fallback ────────────────────────────────

class TestLoanVerdictFramingNoneFallback:
    """When risk_category is None, uses DEFAULT and sets available=False."""

    def test_none_category_falls_back_to_moderate(self):
        result = get_loan_verdict_framing("recommended", None)
        assert result["risk_category_used"] == DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
        assert result["risk_category_used"] == "Moderate"
        assert result["risk_profile_available"] is False

    def test_none_category_framing_matches_explicit_moderate(self):
        """Passing None should produce the same framing_hint as passing
        'Moderate' explicitly."""
        result_none = get_loan_verdict_framing("consider_with_caution", None)
        result_moderate = get_loan_verdict_framing("consider_with_caution", "Moderate")
        assert result_none["framing_hint"] == result_moderate["framing_hint"]
        # But available flag differs
        assert result_none["risk_profile_available"] is False
        assert result_moderate["risk_profile_available"] is True


# ── get_loan_verdict_framing(): insufficient_data special case ───────────────

class TestInsufficientDataFraming:
    """'insufficient_data' verdict has fixed framing regardless of category."""

    def test_insufficient_data_with_none_category(self):
        result = get_loan_verdict_framing("insufficient_data", None)
        assert "not enough" in result["framing_hint"].lower() or "not enough" in result["framing_hint"]
        assert result["risk_profile_available"] is False

    def test_insufficient_data_with_conservative(self):
        """Even with a real, non-None category, insufficient_data framing
        should be the same — risk category is genuinely ignored."""
        result = get_loan_verdict_framing("insufficient_data", "Conservative")
        assert result["risk_profile_available"] is True
        assert result["risk_category_used"] == "Conservative"
        # The hint should be the same regardless of category
        result_none = get_loan_verdict_framing("insufficient_data", None)
        assert result["framing_hint"] == result_none["framing_hint"]

    def test_insufficient_data_with_aggressive(self):
        """Confirm risk category is genuinely ignored, not incidentally
        the same for insufficient_data — test with Aggressive too."""
        result_agg = get_loan_verdict_framing("insufficient_data", "Aggressive")
        result_con = get_loan_verdict_framing("insufficient_data", "Conservative")
        result_mod = get_loan_verdict_framing("insufficient_data", "Moderate")
        # All three should have identical framing_hint
        assert result_agg["framing_hint"] == result_con["framing_hint"]
        assert result_con["framing_hint"] == result_mod["framing_hint"]

    def test_insufficient_data_framing_mentions_no_risk_tone(self):
        """The framing hint should explicitly indicate no risk-based tone."""
        result = get_loan_verdict_framing("insufficient_data", "Moderate")
        hint_lower = result["framing_hint"].lower()
        assert "risk" in hint_lower or "tone" in hint_lower


# ── get_surplus_allocation_framing() ─────────────────────────────────────────

class TestSurplusAllocationFraming:
    """Full coverage of the surplus allocation stub, ready for the
    recommendation engine even though nothing calls it yet."""

    def test_conservative(self):
        result = get_surplus_allocation_framing("Conservative")
        assert result["risk_category_used"] == "Conservative"
        assert result["risk_profile_available"] is True
        assert len(result["framing_hint"]) > 0
        # Should mention preservation / safety language
        hint_lower = result["framing_hint"].lower()
        assert "preservation" in hint_lower or "emergency" in hint_lower or "safety" in hint_lower

    def test_moderate(self):
        result = get_surplus_allocation_framing("Moderate")
        assert result["risk_category_used"] == "Moderate"
        assert result["risk_profile_available"] is True
        assert len(result["framing_hint"]) > 0
        hint_lower = result["framing_hint"].lower()
        assert "balanced" in hint_lower or "both" in hint_lower

    def test_aggressive(self):
        result = get_surplus_allocation_framing("Aggressive")
        assert result["risk_category_used"] == "Aggressive"
        assert result["risk_profile_available"] is True
        assert len(result["framing_hint"]) > 0
        hint_lower = result["framing_hint"].lower()
        assert "growth" in hint_lower

    def test_none_fallback(self):
        result = get_surplus_allocation_framing(None)
        assert result["risk_category_used"] == DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
        assert result["risk_profile_available"] is False
        # Should produce same hint as explicit Moderate
        result_mod = get_surplus_allocation_framing("Moderate")
        assert result["framing_hint"] == result_mod["framing_hint"]

    def test_return_shape_matches_loan_framing(self):
        """Both functions return the same key set for consistency."""
        loan_result = get_loan_verdict_framing("recommended", "Moderate")
        surplus_result = get_surplus_allocation_framing("Moderate")
        assert set(loan_result.keys()) == set(surplus_result.keys())


# ── REGRESSION: loan math is byte-for-byte identical ─────────────────────────

class TestLoanMathRegression:
    """Prove that assess_loan_affordability() produces byte-for-byte
    identical output before and after the framing changes.

    The framing module calls assess_loan_affordability() and adds
    framing ALONGSIDE the result — it must never change the result
    itself.  These tests call the loan math directly with fixed inputs
    and assert exact outputs.
    """

    # Snapshot: known inputs → known exact outputs
    REGRESSION_CASES = [
        {
            "inputs": (100_000, 10_000, 10_000, 30_000),
            "expected": {
                "foir": 0.20,
                "disposable_income_after_loan": 50_000.0,
                "verdict": "recommended",
                "evidence": {
                    "monthly_reliable_income": 100_000,
                    "existing_fixed_obligations": 10_000,
                    "hypothetical_emi": 10_000,
                    "essential_expense": 30_000,
                    "foir": 0.20,
                    "disposable_income_after_loan": 50_000.0,
                },
            },
        },
        {
            "inputs": (100_000, 20_000, 21_000, 20_000),
            "expected": {
                "foir": 0.41,
                "disposable_income_after_loan": 39_000.0,
                "verdict": "consider_with_caution",
                "evidence": {
                    "monthly_reliable_income": 100_000,
                    "existing_fixed_obligations": 20_000,
                    "hypothetical_emi": 21_000,
                    "essential_expense": 20_000,
                    "foir": 0.41,
                    "disposable_income_after_loan": 39_000.0,
                },
            },
        },
        {
            "inputs": (100_000, 30_000, 25_000, 10_000),
            "expected": {
                "foir": 0.55,
                "disposable_income_after_loan": 35_000.0,
                "verdict": "not_recommended",
                "evidence": {
                    "monthly_reliable_income": 100_000,
                    "existing_fixed_obligations": 30_000,
                    "hypothetical_emi": 25_000,
                    "essential_expense": 10_000,
                    "foir": 0.55,
                    "disposable_income_after_loan": 35_000.0,
                },
            },
        },
        {
            "inputs": (0, 5_000, 5_000, 10_000),
            "expected": {
                "foir": None,
                "disposable_income_after_loan": -20_000.0,
                "verdict": "insufficient_data",
                "evidence": {
                    "monthly_reliable_income": 0,
                    "existing_fixed_obligations": 5_000,
                    "hypothetical_emi": 5_000,
                    "essential_expense": 10_000,
                    "foir": None,
                    "disposable_income_after_loan": -20_000.0,
                },
            },
        },
    ]

    @pytest.mark.parametrize("case", REGRESSION_CASES, ids=[
        "recommended", "consider_with_caution", "not_recommended", "insufficient_data"
    ])
    def test_assess_loan_affordability_exact_output(self, case):
        """Each call must produce the EXACT same dict as the snapshot."""
        result = assess_loan_affordability(*case["inputs"])
        assert result == case["expected"]

    def test_compute_emi_exact(self):
        """EMI must be exactly the same known value."""
        assert compute_emi(1_000_000, 10.0, 60) == 21247.04

    def test_max_safe_loan_amount_exact(self):
        """max_safe_loan_amount must produce the exact same output."""
        result = max_safe_loan_amount(100_000, 10_000, 20_000, 10.0, 60)
        assert result["max_safe_emi"] == 30_000.0
        assert result["foir_at_this_level"] == 0.4


# ── Table completeness ───────────────────────────────────────────────────────

class TestFramingTableCompleteness:
    """Verify the table has exactly the expected entries."""

    def test_all_9_table_entries_present(self):
        """The table covers 3 verdicts × 3 categories = 9 entries.
        'insufficient_data' is handled as a special case in
        get_loan_verdict_framing(), not stored in the table, because
        its framing never varies by risk category."""
        verdicts = ["recommended", "consider_with_caution", "not_recommended"]
        categories = RISK_CATEGORIES_ORDINAL
        for verdict in verdicts:
            for category in categories:
                key = (verdict, category)
                assert key in LOAN_VERDICT_FRAMING, f"Missing entry: {key}"
        assert len(LOAN_VERDICT_FRAMING) == 9

    def test_all_framing_hints_are_nonempty_strings(self):
        for key, hint in LOAN_VERDICT_FRAMING.items():
            assert isinstance(hint, str), f"{key} hint is not a string"
            assert len(hint) > 10, f"{key} hint is suspiciously short"

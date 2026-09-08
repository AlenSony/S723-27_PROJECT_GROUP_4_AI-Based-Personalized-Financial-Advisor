"""
Unit tests for app.ml.loan_affordability.

Tests the deterministic loan math: EMI calculation, FOIR-based
affordability assessment, and maximum safe loan amount computation.
"""

import pytest

from app.agents.loan_based_recommendation_agent.loan_affordability import (
    compute_emi,
    assess_loan_affordability,
    max_safe_loan_amount,
    FOIR_CAUTION_THRESHOLD,
    FOIR_HIGH_RISK_THRESHOLD,
)


# ── compute_emi() ────────────────────────────────────────────────────────────

class TestComputeEmi:
    """Verify EMI against independently calculated known-correct values."""

    def test_known_value_1(self):
        """10 lakh, 10% p.a., 60 months → EMI ≈ 21,247.04
        (verified via SBI EMI calculator / standard formula)
        """
        emi = compute_emi(1_000_000, 10.0, 60)
        assert emi == 21247.04

    def test_known_value_2(self):
        """5 lakh, 8.5% p.a., 36 months → EMI ≈ 15,783.77
        (standard reducing-balance formula)
        """
        emi = compute_emi(500_000, 8.5, 36)
        assert emi == 15783.77

    def test_known_value_3(self):
        """20 lakh, 12% p.a., 240 months (20 years) → EMI ≈ 22,021.72
        (standard reducing-balance formula)
        """
        emi = compute_emi(2_000_000, 12.0, 240)
        assert emi == 22021.72

    def test_zero_interest(self):
        """Interest-free loan: EMI = principal / tenure."""
        emi = compute_emi(120_000, 0, 12)
        assert emi == 10000.00

    def test_zero_principal(self):
        """Zero principal → 0 EMI."""
        assert compute_emi(0, 10.0, 60) == 0.0

    def test_negative_principal(self):
        """Negative principal → 0 EMI."""
        assert compute_emi(-100_000, 10.0, 60) == 0.0

    def test_zero_tenure(self):
        """Zero tenure → 0 EMI."""
        assert compute_emi(100_000, 10.0, 0) == 0.0


# ── assess_loan_affordability() ──────────────────────────────────────────────

class TestAssessLoanAffordability:
    """Test verdict at each FOIR threshold boundary and edge cases."""

    def test_recommended_below_caution(self):
        """FOIR well below caution threshold → recommended."""
        # Income=100k, obligations=10k, EMI=10k, essential=30k
        # FOIR = (10k + 10k) / 100k = 0.20
        result = assess_loan_affordability(100_000, 10_000, 10_000, 30_000)
        assert result["verdict"] == "recommended"
        assert result["foir"] == 0.20
        assert result["disposable_income_after_loan"] == 50_000.0

    def test_recommended_exactly_at_caution(self):
        """FOIR exactly at FOIR_CAUTION_THRESHOLD → recommended."""
        # FOIR = (20k + 20k) / 100k = 0.40
        result = assess_loan_affordability(100_000, 20_000, 20_000, 30_000)
        assert result["verdict"] == "recommended"
        assert result["foir"] == FOIR_CAUTION_THRESHOLD

    def test_caution_just_above_threshold(self):
        """FOIR just above caution but below high risk → consider_with_caution."""
        # FOIR = (20k + 21k) / 100k = 0.41
        result = assess_loan_affordability(100_000, 20_000, 21_000, 20_000)
        assert result["verdict"] == "consider_with_caution"
        assert result["foir"] > FOIR_CAUTION_THRESHOLD
        assert result["foir"] <= FOIR_HIGH_RISK_THRESHOLD

    def test_caution_exactly_at_high_risk(self):
        """FOIR exactly at FOIR_HIGH_RISK_THRESHOLD → consider_with_caution."""
        # FOIR = (20k + 30k) / 100k = 0.50
        result = assess_loan_affordability(100_000, 20_000, 30_000, 10_000)
        assert result["verdict"] == "consider_with_caution"
        assert result["foir"] == FOIR_HIGH_RISK_THRESHOLD

    def test_not_recommended_above_high_risk(self):
        """FOIR above high risk threshold → not_recommended."""
        # FOIR = (30k + 25k) / 100k = 0.55
        result = assess_loan_affordability(100_000, 30_000, 25_000, 10_000)
        assert result["verdict"] == "not_recommended"
        assert result["foir"] > FOIR_HIGH_RISK_THRESHOLD

    def test_negative_disposable_overrides_foir(self):
        """Negative disposable income → not_recommended even if FOIR is fine.

        This is the stated precedence rule: whichever condition is worse
        takes precedence.
        """
        # Income=50k, obligations=5k, EMI=5k, essential=45k
        # FOIR = (5k + 5k) / 50k = 0.20 → would be "recommended" by FOIR
        # BUT disposable = 50k - 5k - 5k - 45k = -5k → negative
        result = assess_loan_affordability(50_000, 5_000, 5_000, 45_000)
        assert result["verdict"] == "not_recommended"
        assert result["foir"] == 0.20  # FOIR itself is fine
        assert result["disposable_income_after_loan"] == -5_000.0  # but disposable is negative

    def test_insufficient_data_zero_income(self):
        """Zero income → insufficient_data (not a crash)."""
        result = assess_loan_affordability(0, 5_000, 5_000, 10_000)
        assert result["verdict"] == "insufficient_data"
        assert result["foir"] is None

    def test_insufficient_data_negative_income(self):
        """Negative income → insufficient_data."""
        result = assess_loan_affordability(-10_000, 5_000, 5_000, 10_000)
        assert result["verdict"] == "insufficient_data"
        assert result["foir"] is None

    def test_evidence_dict_complete(self):
        """Every field in the evidence dict is present."""
        result = assess_loan_affordability(100_000, 10_000, 10_000, 30_000)
        ev = result["evidence"]
        assert "monthly_reliable_income" in ev
        assert "existing_fixed_obligations" in ev
        assert "hypothetical_emi" in ev
        assert "essential_expense" in ev
        assert "foir" in ev
        assert "disposable_income_after_loan" in ev

    def test_evidence_dict_present_for_insufficient_data(self):
        """Evidence dict is present even in insufficient_data case."""
        result = assess_loan_affordability(0, 5_000, 5_000, 10_000)
        ev = result["evidence"]
        assert ev["foir"] is None
        assert "disposable_income_after_loan" in ev
        assert ev["monthly_reliable_income"] == 0


# ── max_safe_loan_amount() ───────────────────────────────────────────────────

class TestMaxSafeLoanAmount:
    """Test back-solving for maximum safe principal."""

    def test_round_trip_correctness(self):
        """Back-solved principal, when passed through compute_emi(),
        reproduces an EMI at or below the target FOIR threshold.
        """
        income = 100_000
        obligations = 10_000
        essential = 20_000
        rate = 10.0
        tenure = 60

        result = max_safe_loan_amount(income, obligations, essential, rate, tenure)
        assert result["max_safe_emi"] > 0
        assert result["max_safe_principal"] > 0

        # Round-trip: compute_emi on the back-solved principal
        actual_emi = compute_emi(result["max_safe_principal"], rate, tenure)

        # The EMI should be at or very close to max_safe_emi (within rounding)
        assert abs(actual_emi - result["max_safe_emi"]) <= 1.0  # ₹1 tolerance

        # FOIR with this EMI should be at or below the caution threshold
        total_obligations_with_new = obligations + actual_emi
        foir = total_obligations_with_new / income
        assert foir <= FOIR_CAUTION_THRESHOLD + 0.001  # tiny rounding tolerance

    def test_zero_when_obligations_exceed_threshold(self):
        """If existing obligations already exceed FOIR_CAUTION_THRESHOLD,
        returns zero for max EMI and principal.
        """
        # obligations = 50k, income = 100k → existing FOIR = 0.50 > 0.40
        result = max_safe_loan_amount(100_000, 50_000, 20_000, 10.0, 60)
        assert result["max_safe_emi"] == 0.0
        assert result["max_safe_principal"] == 0.0

    def test_zero_income(self):
        """Zero income → all zeros, foir_at_this_level is None."""
        result = max_safe_loan_amount(0, 5_000, 10_000, 10.0, 60)
        assert result["max_safe_emi"] == 0.0
        assert result["max_safe_principal"] == 0.0
        assert result["foir_at_this_level"] is None

    def test_interest_free(self):
        """Interest-free scenario: back-solve is simply EMI × tenure."""
        income = 100_000
        obligations = 10_000
        result = max_safe_loan_amount(income, obligations, 20_000, 0, 12)
        assert result["max_safe_emi"] > 0
        expected_principal = result["max_safe_emi"] * 12
        assert abs(result["max_safe_principal"] - expected_principal) < 1.0

    def test_foir_at_this_level_matches_threshold(self):
        """The returned foir_at_this_level should be approximately
        FOIR_CAUTION_THRESHOLD when there is room for a new EMI.
        """
        result = max_safe_loan_amount(100_000, 10_000, 20_000, 10.0, 60)
        assert result["foir_at_this_level"] is not None
        assert abs(result["foir_at_this_level"] - FOIR_CAUTION_THRESHOLD) < 0.001

"""
Unit tests for the Investable Surplus Calculator (surplus_calculator.py).

Tests verify deterministic calculations, safety rules, emergency fund constraints,
and edge cases.
"""

import pytest
from app.services.surplus_calculator import (
    compute_investable_surplus,
    _average_complete_months,
    _compute_emergency_coverage,
    EMERGENCY_FUND_THRESHOLD_MONTHS,
    DISCRETIONARY_FLOOR_RATIO,
)


def _make_summary(
    month="2026-01",
    income=100000.0,
    essential=30000.0,
    discretionary=20000.0,
    obligation=10000.0,
    savings=10000.0,
    social=0.0,
    is_partial=False,
):
    return {
        "month": month,
        "total_income": income,
        "total_essential": essential,
        "total_discretionary": discretionary,
        "total_recurring_obligation": obligation,
        "total_savings": savings,
        "total_social_transfer": social,
        "is_partial_month": is_partial,
    }


class TestSurplusCalculator:
    def test_insufficient_data_less_than_min_months(self):
        summaries = [
            _make_summary("2026-01"),
            _make_summary("2026-02"),
        ]
        res = compute_investable_surplus(summaries)
        assert res["sufficient_data"] is False
        assert res["monthly_surplus"] == 0.0
        assert res["emergency_fund_status"] == "unknown"
        assert res["emergency_months_covered"] is None
        assert any("Insufficient data" in c for c in res["constraints_applied"])

    def test_partial_months_ignored(self):
        summaries = [
            _make_summary("2026-01"),
            _make_summary("2026-02"),
            _make_summary("2026-03", is_partial=True),
        ]
        # Only 2 complete months, so insufficient data
        res = compute_investable_surplus(summaries)
        assert res["sufficient_data"] is False

    def test_emergency_fund_inadequate_zeroes_surplus(self):
        # 3 complete months
        # essential = 40000/mo. Threshold = 3 months -> need 120000 savings.
        # cumulative savings = 10000 * 3 = 30000 -> 30000 / 40000 = 0.75 months (< 3)
        summaries = [
            _make_summary("2026-01", income=100000, essential=40000, savings=10000),
            _make_summary("2026-02", income=100000, essential=40000, savings=10000),
            _make_summary("2026-03", income=100000, essential=40000, savings=10000),
        ]
        res = compute_investable_surplus(summaries)
        assert res["sufficient_data"] is True
        assert res["emergency_fund_status"] == "inadequate"
        assert res["emergency_months_covered"] == 0.75
        assert res["monthly_surplus"] == 0.0
        assert any("Priority: build emergency reserves" in c for c in res["constraints_applied"])

    def test_adequate_emergency_fund_computes_surplus(self):
        # essential = 20000. Need 60000 savings.
        # savings = 30000/mo * 3 = 90000 -> 4.5 months (>= 3)
        # income = 100000
        # essential = 20000
        # obligation = 10000
        # discretionary_floor = 10% of 100000 = 10000
        # existing_savings = 30000
        # raw_surplus = 100000 - 20000 - 10000 - 10000 = 60000
        # net_surplus = 60000 - 30000 = 30000
        summaries = [
            _make_summary("2026-01", income=100000, essential=20000, obligation=10000, savings=30000),
            _make_summary("2026-02", income=100000, essential=20000, obligation=10000, savings=30000),
            _make_summary("2026-03", income=100000, essential=20000, obligation=10000, savings=30000),
        ]
        res = compute_investable_surplus(summaries)
        assert res["sufficient_data"] is True
        assert res["emergency_fund_status"] == "adequate"
        assert res["emergency_months_covered"] == 4.5
        assert res["monthly_surplus"] == 30000.0
        assert res["evidence"]["discretionary_floor"] == 10000.0

    def test_expenses_exceed_income_clamps_to_zero(self):
        # savings high enough for emergency fund, but expenses high
        summaries = [
            _make_summary("2026-01", income=50000, essential=30000, obligation=20000, savings=40000),
            _make_summary("2026-02", income=50000, essential=30000, obligation=20000, savings=40000),
            _make_summary("2026-03", income=50000, essential=30000, obligation=20000, savings=40000),
        ]
        res = compute_investable_surplus(summaries)
        assert res["sufficient_data"] is True
        assert res["monthly_surplus"] == 0.0

    def test_zero_income_guard(self):
        summaries = [
            _make_summary("2026-01", income=0, essential=10000),
            _make_summary("2026-02", income=0, essential=10000),
            _make_summary("2026-03", income=0, essential=10000),
        ]
        res = compute_investable_surplus(summaries)
        assert res["sufficient_data"] is True
        assert res["monthly_surplus"] == 0.0
        assert res["emergency_fund_status"] == "unknown"

    def test_zero_essential_expenses_coverage_none(self):
        cov = _compute_emergency_coverage(total_savings=50000.0, avg_essential=0.0)
        assert cov is None

    def test_empty_summaries_list(self):
        res = compute_investable_surplus([])
        assert res["sufficient_data"] is False
        assert res["monthly_surplus"] == 0.0

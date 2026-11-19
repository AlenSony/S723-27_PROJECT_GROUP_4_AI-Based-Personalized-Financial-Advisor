"""
Unit tests for the Portfolio Construction Engine (portfolio_engine.py).

Tests verify that weights always sum to 100%, amounts scale correctly with surplus,
regime adjustments are applied and clamped properly, and constraints are recorded.
"""

import pytest
from app.services.portfolio_engine import (
    compute_allocation,
    _apply_regime_modifier,
    _normalize_to_100,
    BASE_ALLOCATIONS,
)
from app.services.market_regime import REGIME_LABELS


class TestPortfolioEngine:
    def test_base_allocations_sum_to_100(self):
        for category, weights in BASE_ALLOCATIONS.items():
            total = sum(weights.values())
            assert pytest.approx(total, 0.01) == 100.0, f"{category} weights do not sum to 100"

    def test_all_risk_and_regime_combinations_sum_to_100(self):
        risk_categories = ["Conservative", "Moderate", "Aggressive"]
        for cat in risk_categories:
            for regime in REGIME_LABELS:
                res = compute_allocation(
                    risk_category=cat,
                    regime=regime,
                    monthly_surplus=20000.0,
                    emergency_fund_status="adequate",
                )
                weights = [a["weight_pct"] for a in res["allocations"]]
                total_weight = sum(weights)
                assert pytest.approx(total_weight, 0.01) == 100.0, (
                    f"Combination ({cat}, {regime}) weights sum to {total_weight}, not 100%"
                )
                assert all(w >= 0.0 for w in weights), (
                    f"Negative weight found in ({cat}, {regime})"
                )
                total_amount = sum(a["monthly_amount"] for a in res["allocations"])
                assert pytest.approx(total_amount, 1.0) == 20000.0

    def test_conservative_bull_shifts_toward_equity(self):
        res = compute_allocation(
            risk_category="Conservative",
            regime="Bull",
            monthly_surplus=10000.0,
            emergency_fund_status="adequate",
        )
        alloc_map = {a["asset_class"]: a["weight_pct"] for a in res["allocations"]}
        # Base Conservative is Large-Cap 25, Mid/Small 5, Debt 60, Gold 10.
        # Bull modifier: Large-Cap +5, Mid/Small +5, Debt -10.
        assert alloc_map["Large-Cap Equity"] > 25.0
        assert alloc_map["Debt/Fixed Income"] < 60.0

    def test_aggressive_bear_defensive_shift(self):
        res = compute_allocation(
            risk_category="Aggressive",
            regime="Bear",
            monthly_surplus=10000.0,
            emergency_fund_status="adequate",
        )
        alloc_map = {a["asset_class"]: a["weight_pct"] for a in res["allocations"]}
        # Base Aggressive: Large 50, Mid 25, Debt 15, Gold 10.
        # Bear modifier: Large -10, Mid -10, Debt +15, Gold +5.
        assert alloc_map["Large-Cap Equity"] < 50.0
        assert alloc_map["Debt/Fixed Income"] > 15.0
        assert alloc_map["Gold/Commodity"] > 10.0

    def test_inadequate_emergency_fund_forces_zero_amounts(self):
        res = compute_allocation(
            risk_category="Moderate",
            regime="Bull",
            monthly_surplus=25000.0,
            emergency_fund_status="inadequate",
        )
        assert res["total_monthly"] == 0.0
        for alloc in res["allocations"]:
            assert alloc["monthly_amount"] == 0.0
        assert any("emergency reserves" in c for c in res["constraints"])

    def test_zero_surplus_produces_zero_amounts(self):
        res = compute_allocation(
            risk_category="Moderate",
            regime="Sideways",
            monthly_surplus=0.0,
            emergency_fund_status="adequate",
        )
        assert res["total_monthly"] == 0.0
        assert all(a["monthly_amount"] == 0.0 for a in res["allocations"])

    def test_unknown_risk_category_defaults_to_moderate(self):
        res = compute_allocation(
            risk_category="ExtremelyWild",
            regime="Bull",
            monthly_surplus=10000.0,
            emergency_fund_status="adequate",
        )
        assert res["risk_category_used"] == "Moderate"
        assert any("defaulting to 'Moderate'" in c for c in res["constraints"])

    def test_unknown_regime_defaults_to_uncertain(self):
        res = compute_allocation(
            risk_category="Conservative",
            regime="AlienMarket",
            monthly_surplus=10000.0,
            emergency_fund_status="adequate",
        )
        assert res["regime_used"] == "Uncertain"
        assert any("defaulting to 'Uncertain'" in c for c in res["constraints"])

"""
Unit tests for the Market Regime Classifier (market_regime.py).

Tests verify deterministic rule execution, precedence (Volatile overrides),
and graceful fallback for incomplete or mixed data.
"""

import math
import pytest
from app.services.market_regime import (
    classify_market_regime,
    get_regime_investment_modifier,
    REGIME_LABELS,
    REGIME_MODIFIERS,
    VOLATILITY_THRESHOLD_HIGH,
    SIDEWAYS_SMA_BAND_PCT,
)


class TestMarketRegime:
    def test_empty_or_short_series_returns_uncertain(self):
        res = classify_market_regime([])
        assert res["regime"] == "Uncertain"
        assert res["confidence"] == "none"

        res_single = classify_market_regime([100.0])
        assert res_single["regime"] == "Uncertain"
        assert res_single["confidence"] == "none"

    def test_bull_regime_detected(self):
        # Steadily rising series of 250 days: 100 to 180
        # Price will be above SMA-200, 3M return > 0, RSI > 40
        closes = [100.0 + i * 0.32 for i in range(250)]
        res = classify_market_regime(closes)
        assert res["regime"] == "Bull"
        assert res["confidence"] in ("moderate", "high")
        assert res["indicators_used"]["current_price"] == pytest.approx(closes[-1])
        assert res["indicators_used"]["price_change_3m_pct"] > 0

    def test_bear_regime_detected(self):
        # Steadily falling series of 250 days: 180 down to 100
        # Price will be below SMA-200, 3M return < 0, RSI < 60
        closes = [180.0 - i * 0.32 for i in range(250)]
        res = classify_market_regime(closes)
        assert res["regime"] == "Bear"
        assert res["confidence"] in ("moderate", "high")
        assert res["indicators_used"]["price_change_3m_pct"] < 0

    def test_volatile_overrides_other_conditions(self):
        # Alternating wild swings to generate high volatility >= 25%
        closes = []
        base = 100.0
        for i in range(250):
            # Oscillate wildly: +15%, -15%
            delta = 20.0 if i % 2 == 0 else -20.0
            closes.append(base + delta + (i * 0.1))
        res = classify_market_regime(closes)
        assert res["regime"] == "Volatile"
        assert res["confidence"] == "high"
        assert res["indicators_used"]["volatility_30d"] >= VOLATILITY_THRESHOLD_HIGH

    def test_sideways_regime_detected(self):
        # Very flat series around 100.0 with minimal variance
        closes = [100.0 + (0.1 if i % 2 == 0 else -0.1) for i in range(250)]
        res = classify_market_regime(closes)
        assert res["regime"] == "Sideways"
        assert res["confidence"] == "moderate"

    def test_regime_investment_modifier_all_regimes(self):
        for label in REGIME_LABELS:
            mod = get_regime_investment_modifier(label)
            assert isinstance(mod, dict)
            assert "Large-Cap Equity" in mod
            assert "Mid/Small-Cap Equity" in mod
            assert "Debt/Fixed Income" in mod
            assert "Gold/Commodity" in mod

    def test_unknown_regime_modifier_fallback(self):
        mod = get_regime_investment_modifier("NonExistentRegime")
        assert mod == REGIME_MODIFIERS["Uncertain"]

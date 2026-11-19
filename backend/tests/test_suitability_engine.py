"""
Unit tests for the Investment Suitability Engine (suitability_engine.py).

Tests verify that every cell of the lookup table behaves deterministically,
notes explain decisions with concrete factors, and batch assessments work.
"""

import pytest
from app.services.suitability_engine import (
    assess_suitability,
    batch_assess_suitability,
    SUITABILITY_TABLE,
    SUITABILITY_SCORES,
)


class TestSuitabilityEngine:
    def test_all_twelve_table_cells(self):
        for (risk_category, risk_level), expected_verdict in SUITABILITY_TABLE.items():
            res = assess_suitability(risk_category, risk_level)
            assert res["status"] == expected_verdict, (
                f"Failed for ({risk_category}, {risk_level}): "
                f"got {res['status']}, expected {expected_verdict}"
            )
            assert res["compatibility_score"] == SUITABILITY_SCORES[expected_verdict]
            assert len(res["notes"]) >= 1

    def test_unknown_risk_category_returns_unavailable(self):
        res = assess_suitability("UltraAggressive", "low")
        assert res["status"] == "unavailable"
        assert res["compatibility_score"] == SUITABILITY_SCORES["unavailable"]
        assert any("unrecognised" in n for n in res["notes"])

    def test_unavailable_risk_level_returns_unavailable(self):
        res = assess_suitability("Moderate", "unavailable")
        assert res["status"] == "unavailable"
        assert res["compatibility_score"] == SUITABILITY_SCORES["unavailable"]

        res_none = assess_suitability("Moderate", None)
        assert res_none["status"] == "unavailable"

    def test_supplementary_notes_high_opportunity_score(self):
        res = assess_suitability(
            "Moderate", "moderate", opportunity_score=85.0
        )
        assert res["status"] == "suitable"
        assert any("Opportunity score (85/100)" in n for n in res["notes"])

    def test_supplementary_notes_low_opportunity_score(self):
        res = assess_suitability(
            "Moderate", "moderate", opportunity_score=25.0
        )
        assert any("below average" in n for n in res["notes"])

    def test_supplementary_notes_negative_pe_ratio(self):
        res = assess_suitability(
            "Moderate", "moderate", pe_ratio=-5.2
        )
        assert any("reporting net losses" in n for n in res["notes"])

    def test_supplementary_notes_elevated_pe_ratio(self):
        res = assess_suitability(
            "Moderate", "moderate", pe_ratio=55.0
        )
        assert any("stretched valuation" in n for n in res["notes"])

    def test_supplementary_notes_high_dividend_yield(self):
        res = assess_suitability(
            "Conservative", "low", dividend_yield=0.045
        )
        assert any("Dividend yield (4.5%)" in n for n in res["notes"])

    def test_batch_assess_suitability(self):
        candidates = [
            {
                "symbol": "SAFE",
                "risk_level": "low",
                "opportunity_score": 75.0,
                "fundamentals": {"pe_ratio": 18.0, "dividend_yield": 0.02},
            },
            {
                "symbol": "RISKY",
                "risk_level": "very_high",
                "opportunity_score": 60.0,
                "fundamentals": {"pe_ratio": -10.0, "dividend_yield": 0.0},
            },
        ]
        results = batch_assess_suitability("Conservative", candidates)
        assert len(results) == 2
        assert results[0]["suitability_status"] == "suitable"
        assert results[0]["compatibility_score"] == 100.0
        assert results[1]["suitability_status"] == "unsuitable"
        assert results[1]["compatibility_score"] == 0.0

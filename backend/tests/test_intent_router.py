"""
Unit tests for the deterministic intent router and slot extractor.
"""

import pytest

from app.ml.intent_router import (
    Intent,
    ExtractedSlots,
    IntentResult,
    classify_intent,
    extract_slots,
    resolve_month_name,
    get_latest_data_month,
    get_available_months,
    format_month_label,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

LATEST = "2026-06"   # latest month with data in the fixture


# ═════════════════════════════════════════════════════════════════════════════
# resolve_month_name tests
# ═════════════════════════════════════════════════════════════════════════════

class TestResolveMonthName:

    def test_passthrough_yyyy_mm(self):
        assert resolve_month_name("2026-06", LATEST) == "2026-06"

    def test_named_month_june(self):
        assert resolve_month_name("june", LATEST) == "2026-06"

    def test_named_month_april(self):
        assert resolve_month_name("april", LATEST) == "2026-04"

    def test_named_month_after_latest_wraps_year(self):
        # July > June (latest), so it should wrap to previous year
        assert resolve_month_name("july", LATEST) == "2025-07"

    def test_right_now_resolves_to_latest(self):
        assert resolve_month_name("right now", LATEST) == "2026-06"

    def test_currently_resolves_to_latest(self):
        assert resolve_month_name("currently", LATEST) == "2026-06"

    def test_this_month_resolves_to_latest(self):
        assert resolve_month_name("this month", LATEST) == "2026-06"

    def test_last_month(self):
        assert resolve_month_name("last month", LATEST) == "2026-05"

    def test_previous_month(self):
        assert resolve_month_name("previous month", LATEST) == "2026-05"

    def test_n_months_ago(self):
        assert resolve_month_name("2 months ago", LATEST) == "2026-04"

    def test_unrecognized_returns_none(self):
        assert resolve_month_name("foobar", LATEST) is None

    def test_last_month_wraps_january(self):
        assert resolve_month_name("last month", "2026-01") == "2025-12"


# ═════════════════════════════════════════════════════════════════════════════
# extract_slots tests
# ═════════════════════════════════════════════════════════════════════════════

class TestExtractSlots:

    def test_single_named_month(self):
        slots = extract_slots("Analyze my spending in June", LATEST)
        assert slots.months == ["2026-06"]
        assert slots.period_type == "single"

    def test_multiple_named_months(self):
        slots = extract_slots(
            "What is my average monthly spend across the april, may and june",
            LATEST,
        )
        assert slots.months == ["2026-04", "2026-05", "2026-06"]
        assert slots.period_type == "range"

    def test_two_months_vs(self):
        slots = extract_slots("How does June compare to May?", LATEST)
        assert "2026-06" in slots.months
        assert "2026-05" in slots.months

    def test_last_3_months(self):
        slots = extract_slots(
            "What's my average monthly spend across the last 3 months?",
            LATEST,
        )
        assert slots.months == ["2026-04", "2026-05", "2026-06"]
        assert slots.period_type == "range"

    def test_right_now(self):
        slots = extract_slots(
            "Am I overspending in any category right now?",
            LATEST,
        )
        assert slots.months == ["2026-06"]
        assert slots.period_type == "relative"

    def test_no_month_defaults_to_latest(self):
        slots = extract_slots("Am I overspending?", LATEST)
        assert slots.months == ["2026-06"]
        assert slots.period_type == "relative"

    def test_explicit_yyyy_mm(self):
        slots = extract_slots("Show spending for 2026-04", LATEST)
        assert slots.months == ["2026-04"]
        assert slots.period_type == "single"

    def test_this_month_resolves_to_latest(self):
        slots = extract_slots("How much did I spend this month?", LATEST)
        assert slots.months == ["2026-06"]
        assert slots.period_type == "relative"


# ═════════════════════════════════════════════════════════════════════════════
# classify_intent tests
# ═════════════════════════════════════════════════════════════════════════════

class TestClassifyIntent:

    def test_spending_analysis(self):
        slots = extract_slots("Analyze my spending pattern in June", LATEST)
        result = classify_intent("Analyze my spending pattern in June", slots)
        assert result.intent == Intent.SPENDING_ANALYSIS
        assert result.confidence > 0.8

    def test_overspending_check(self):
        slots = extract_slots("Am I overspending in any category right now?", LATEST)
        result = classify_intent("Am I overspending in any category right now?", slots)
        assert result.intent == Intent.OVERSPENDING_CHECK
        assert result.confidence > 0.8

    def test_compare_months(self):
        slots = extract_slots("How does June compare to May?", LATEST)
        result = classify_intent("How does June compare to May?", slots)
        assert result.intent == Intent.COMPARE_MONTHS
        assert result.confidence > 0.8

    def test_compare_months_infers_pair(self):
        """When compare keyword is present but only one month, infer a pair."""
        slots = extract_slots("Compare my spending in June", LATEST)
        result = classify_intent("Compare my spending in June", slots)
        assert result.intent == Intent.COMPARE_MONTHS
        assert len(result.slots.months) == 2

    def test_average_spend(self):
        text = "What is my average monthly spend across the april, may and june"
        slots = extract_slots(text, LATEST)
        result = classify_intent(text, slots)
        assert result.intent == Intent.AVERAGE_SPEND
        assert result.confidence > 0.8

    def test_average_spend_last_3(self):
        text = "What's my average monthly spend across the last 3 months?"
        slots = extract_slots(text, LATEST)
        result = classify_intent(text, slots)
        assert result.intent == Intent.AVERAGE_SPEND

    def test_category_transactions(self):
        text = "Show me the transactions behind my top spending category in June"
        slots = extract_slots(text, LATEST)
        result = classify_intent(text, slots)
        assert result.intent == Intent.CATEGORY_TRANSACTIONS

    def test_loan_affordability(self):
        text = "Can I afford a 50 lakh home loan?"
        slots = extract_slots(text, LATEST)
        result = classify_intent(text, slots)
        assert result.intent == Intent.LOAN_AFFORDABILITY

    def test_unknown_intent(self):
        text = "What is an emergency fund?"
        slots = extract_slots(text, LATEST)
        result = classify_intent(text, slots)
        assert result.intent == Intent.UNKNOWN


# ═════════════════════════════════════════════════════════════════════════════
# get_latest_data_month / get_available_months tests
# ═════════════════════════════════════════════════════════════════════════════

class TestDataMonthHelpers:

    TXNS = [
        {"date": "2026-04-05", "amount": 100},
        {"date": "2026-05-15", "amount": 200},
        {"date": "2026-06-20", "amount": 300},
    ]

    def test_latest_data_month(self):
        assert get_latest_data_month(self.TXNS) == "2026-06"

    def test_latest_data_month_empty(self):
        assert get_latest_data_month([]) is None

    def test_available_months(self):
        assert get_available_months(self.TXNS) == ["2026-04", "2026-05", "2026-06"]


class TestFormatMonthLabel:
    def test_june(self):
        assert format_month_label("2026-06") == "June 2026"

    def test_december(self):
        assert format_month_label("2025-12") == "December 2025"

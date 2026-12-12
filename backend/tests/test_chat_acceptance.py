"""
Acceptance tests for Chat Advisor Bug Fixes.

Covers the 8 acceptance criteria established in root_cause_analysis.md:
1. "Am I overspending in any category right now?" -> data-aware resolution to latest data month.
2. "Show me the transactions behind my top spending category in June" -> calls get_top_category_transactions.
3. "How does June compare to May?" -> calls compare_months_spending with both months.
4. "What is my average monthly spend across april, may and june" -> calls average_monthly_spending across 3 months.
5. "What's my average monthly spend across the last 3 months?" -> resolves to last 3 data months and computes average.
6. Capability-aligned, data-grounded suggestion chips (no hallucinated tools, only real months).
7. "Analyze my spending pattern in June" continues to work via get_spending_analysis.
8. Categorized error responses for missing data periods rather than generic fallbacks.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock

from app.ml.intent_router import (
    Intent,
    classify_intent,
    extract_slots,
    get_latest_data_month,
    get_available_months,
    generate_suggestion_chips,
)
from app.ml.chat_tools import (
    compare_months_spending,
    average_monthly_spending,
    get_top_category_transactions,
    get_spending_analysis,
    _resolve_month,
    TOOL_FUNCTIONS,
    TOOL_SCHEMAS,
)
from app.ml.chat_response_schema import (
    build_no_data_response,
    build_clarification_response,
    validate_chat_response,
)


# ── Seeded Data Fixture (April - June 2026) ───────────────────────────────────

def _make_txn(date_str, category, amount, is_expense=True, desc=""):
    return {
        "date": date_str,
        "category": category,
        "amount": float(amount),
        "is_expense": is_expense,
        "description": desc or f"{category} transaction",
        "expense_pattern": "one_off",
        "payee_id": "",
    }


@pytest.fixture
def seeded_txns():
    """Seeded April-June 2026 dataset where:
    - April: Food 4000, Shopping 2000 (total 6000)
    - May: Food 5000, Shopping 3000 (total 8000)
    - June: Food 8000, Shopping 4000, Travel 3000 (total 15000) - Food is top category!
    """
    txns = []
    # April 2026
    txns.append(_make_txn("2026-04-05", "Food & Delivery", 4000, desc="April Groceries"))
    txns.append(_make_txn("2026-04-12", "Shopping", 2000, desc="April Clothes"))

    # May 2026
    txns.append(_make_txn("2026-05-03", "Food & Delivery", 5000, desc="May Groceries"))
    txns.append(_make_txn("2026-05-18", "Shopping", 3000, desc="May Gadget"))

    # June 2026 (Latest month)
    txns.append(_make_txn("2026-06-02", "Food & Delivery", 5000, desc="June Supermarket"))
    txns.append(_make_txn("2026-06-15", "Food & Delivery", 3000, desc="June Dining Out"))
    txns.append(_make_txn("2026-06-10", "Shopping", 4000, desc="June Electronics"))
    txns.append(_make_txn("2026-06-22", "Travel", 3000, desc="June Flight Ticket"))

    return txns


# ── 1. "Am I overspending in any category right now?" ────────────────────────

def test_overspending_right_now_resolves_to_latest_data_month(seeded_txns):
    latest = get_latest_data_month(seeded_txns)
    assert latest == "2026-06"

    slots = extract_slots("Am I overspending in any category right now?", latest_data_month=latest)
    assert slots.months == ["2026-06"]
    assert slots.period_type == "relative"

    result = classify_intent("Am I overspending in any category right now?", slots)
    assert result.intent == Intent.OVERSPENDING_CHECK
    assert result.confidence >= 0.85

    # Verify tool resolves correctly with latest data month
    resolved = _resolve_month("right now", latest_data_month=latest)
    assert resolved == "2026-06"


# ── 2. "Show me the transactions behind my top spending category in June" ────

@pytest.mark.anyio
async def test_top_category_transactions_in_june(seeded_txns, monkeypatch):
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=seeded_txns))

    slots = extract_slots("Show me the transactions behind my top spending category in June", "2026-06")
    assert slots.months == ["2026-06"]

    result_intent = classify_intent("Show me the transactions behind my top spending category in June", slots)
    assert result_intent.intent == Intent.CATEGORY_TRANSACTIONS

    # Deterministic composite tool executes both hops (find top category + get transactions)
    res = await get_top_category_transactions("user_123", month="2026-06", limit=10)
    assert res.get("insufficient_data") is not True
    assert res["top_category"] == "Food & Delivery"
    assert res["top_category_total"] == 8000.0
    assert res["transaction_count"] == 2
    # Sorted by amount descending: 5000 first, 3000 second
    assert res["transactions"][0]["amount"] == 5000.0
    assert res["transactions"][1]["amount"] == 3000.0


# ── 3. "How does June compare to May?" ───────────────────────────────────────

@pytest.mark.anyio
async def test_compare_june_to_may(seeded_txns, monkeypatch):
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=seeded_txns))

    slots = extract_slots("How does June compare to May?", "2026-06")
    assert "2026-06" in slots.months
    assert "2026-05" in slots.months

    result_intent = classify_intent("How does June compare to May?", slots)
    assert result_intent.intent == Intent.COMPARE_MONTHS

    # Call comparison tool
    comparison = await compare_months_spending("user_123", month_a="2026-05", month_b="2026-06")
    assert comparison.get("insufficient_data") is not True
    assert comparison["month_a"] == "2026-05"
    assert comparison["month_b"] == "2026-06"
    assert comparison["total_a"] == 8000.0
    assert comparison["total_b"] == 15000.0
    assert comparison["overall_difference"] == 7000.0
    assert comparison["overall_percent_change"] == 87.5
    # Category deltas
    cat_deltas = {c["category"]: c for c in comparison["all_categories"]}
    assert "Food & Delivery" in cat_deltas
    assert cat_deltas["Food & Delivery"]["difference"] == 3000.0
    assert cat_deltas["Food & Delivery"]["percent_change"] == 60.0


# ── 4. "What is my average monthly spend across april, may and june" ─────────

@pytest.mark.anyio
async def test_average_monthly_spend_explicit_months(seeded_txns, monkeypatch):
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=seeded_txns))

    slots = extract_slots("What is my average monthly spend across april, may and june", "2026-06")
    assert slots.months == ["2026-04", "2026-05", "2026-06"]

    result_intent = classify_intent("What is my average monthly spend across april, may and june", slots)
    assert result_intent.intent == Intent.AVERAGE_SPEND

    res = await average_monthly_spending("user_123", months=slots.months)
    assert res.get("insufficient_data") is not True
    # (6000 + 8000 + 15000) / 3 = 29000 / 3 = 9666.67
    assert res["grand_total"] == 29000.0
    assert res["average_monthly_total"] == 9666.67
    assert len(res["per_month"]) == 3


# ── 5. "What's my average monthly spend across the last 3 months?" ────────────

@pytest.mark.anyio
async def test_average_monthly_spend_last_3_months(seeded_txns, monkeypatch):
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=seeded_txns))

    slots = extract_slots("What's my average monthly spend across the last 3 months?", "2026-06")
    # Last 3 months ending in 2026-06: 2026-04, 2026-05, 2026-06
    assert slots.months == ["2026-04", "2026-05", "2026-06"]
    assert slots.period_type == "range"

    result_intent = classify_intent("What's my average monthly spend across the last 3 months?", slots)
    assert result_intent.intent == Intent.AVERAGE_SPEND

    res = await average_monthly_spending("user_123", months=slots.months)
    assert res["grand_total"] == 29000.0
    assert res["average_monthly_total"] == 9666.67


# ── 6. Suggestion Chips Capability Alignment ─────────────────────────────────

def test_suggestion_chips_are_grounded_in_available_data(seeded_txns):
    avail = get_available_months(seeded_txns)
    assert avail == ["2026-04", "2026-05", "2026-06"]

    # For compare query
    slots = extract_slots("How does June compare to May?", "2026-06")
    chips = generate_suggestion_chips(Intent.COMPARE_MONTHS, slots, available_months=avail)
    assert len(chips) <= 3
    assert chips == ["Show my spending pattern in 2026-05"]

    # For overspending query
    slots_os = extract_slots("Am I overspending right now?", "2026-06")
    chips_os = generate_suggestion_chips(Intent.OVERSPENDING_CHECK, slots_os, available_months=avail)
    assert chips_os == ["Show my spending pattern in 2026-06"]
    assert generate_suggestion_chips(Intent.OVERSPENDING_CHECK, slots_os, []) == []

    missing = extract_slots("Analyze my spending pattern in October", "2026-06")
    assert generate_suggestion_chips(Intent.SPENDING_ANALYSIS, missing, avail) == [
        "Show my spending pattern in 2026-06",
    ]


# ── 7. "Analyze my spending pattern in June" Preserved ─────────────────────────

@pytest.mark.anyio
async def test_analyze_spending_pattern_in_june(seeded_txns, monkeypatch):
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=seeded_txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    slots = extract_slots("Analyze my spending pattern in June", "2026-06")
    assert slots.months == ["2026-06"]

    res = await get_spending_analysis("user_123", month="2026-06")
    assert res.get("insufficient_data") is not True
    assert res["month"] == "2026-06"
    assert sum(c["total_spent"] for c in res["categories"]) == 15000.0
    cat_names = [c["category"] for c in res["categories"]]
    assert "Food & Delivery" in cat_names


# ── 8. Missing Data Period Returns Helpful Categorized Error ──────────────────

def test_missing_data_period_categorized_error():
    # User asks for October 2026 when data only exists up to June 2026
    err_resp = build_no_data_response(month="2026-10", latest_data_month="2026-06")
    assert "October 2026" in err_resp["summary"]
    assert "June 2026" in err_resp["summary"]
    assert err_resp["insufficient_data_note"] is not None
    # Does not produce generic "couldn't process that"
    assert "couldn't process that" not in err_resp["summary"].lower()


# ── 9. Tool Registry and Schemas Integrity ───────────────────────────────────

def test_tool_registry_contains_all_six_tools():
    expected_tools = {
        "get_monthly_summary",
        "get_category_trend",
        "get_risk_profile",
        "get_spending_analysis",
        "get_category_transactions",
        "compare_months_spending",
        "average_monthly_spending",
        "get_top_category_transactions",
    }
    for t in expected_tools:
        assert t in TOOL_FUNCTIONS

    registered_schema_names = {s["function"]["name"] for s in TOOL_SCHEMAS}
    for t in expected_tools:
        assert t in registered_schema_names
        # User id should be stripped from all public LLM schemas
        schema = next(s for s in TOOL_SCHEMAS if s["function"]["name"] == t)
        assert "user_id" not in schema["function"]["parameters"]["properties"]

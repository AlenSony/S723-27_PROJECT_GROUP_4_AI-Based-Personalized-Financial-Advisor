import asyncio
from datetime import date, timedelta
from unittest.mock import AsyncMock
import pytest
from app.ml.chat_tools import (
    strip_user_id_from_schema,
    get_monthly_summary,
    get_category_trend,
    get_risk_profile,
    get_spending_analysis,
    get_category_transactions,
    _resolve_month,
    TOOL_FUNCTIONS,
    TOOL_SCHEMAS
)

def test_strip_user_id_from_schema():
    """Test that strip_user_id_from_schema correctly removes user_id."""
    dummy_schema = {
        "type": "function",
        "function": {
            "name": "dummy",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string"},
                    "other_arg": {"type": "integer"}
                },
                "required": ["user_id", "other_arg"]
            }
        }
    }
    
    stripped = strip_user_id_from_schema(dummy_schema)
    props = stripped["function"]["parameters"]["properties"]
    required = stripped["function"]["parameters"]["required"]
    
    assert "user_id" not in props
    assert "other_arg" in props
    assert "user_id" not in required
    assert "other_arg" in required


def test_all_registered_tools_exclude_user_id():
    """
    CRITICAL: Assert explicitly for EVERY registered tool that `user_id`
    is excluded from its LLM-facing schema.
    """
    assert "get_risk_profile" in TOOL_FUNCTIONS

    for schema in TOOL_SCHEMAS:
        params = schema.get("function", {}).get("parameters", {})
        props = params.get("properties", {})
        required = params.get("required", [])
        
        assert "user_id" not in props, f"Tool '{schema['function']['name']}' exposes user_id in properties!"
        assert "user_id" not in required, f"Tool '{schema['function']['name']}' exposes user_id in required!"


def test_get_monthly_summary_insufficient_data(monkeypatch):
    """Test get_monthly_summary returns explicit insufficient_data when empty."""
    monkeypatch.setattr("app.ml.chat_tools.get_monthly_summaries", AsyncMock(return_value=[]))
    
    result = asyncio.run(get_monthly_summary("test_user"))
    assert result.get("insufficient_data") is True
    assert "reason" in result


def test_get_category_trend_insufficient_data(monkeypatch):
    """Test get_category_trend returns explicit insufficient_data when no txns."""
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=[]))
    
    result = asyncio.run(get_category_trend("test_user", "Food & Delivery"))
    assert result.get("insufficient_data") is True
    assert "reason" in result


def test_get_risk_profile_insufficient_data(monkeypatch):
    """Test get_risk_profile returns insufficient_data when unassessed."""
    monkeypatch.setattr("app.ml.chat_tools.get_current_risk_profile", AsyncMock(return_value=None))

    result = asyncio.run(get_risk_profile("test_user"))
    assert result.get("insufficient_data") is True
    assert "reason" in result


def test_get_risk_profile_with_data(monkeypatch):
    """Test get_risk_profile returns serialized profile attributes."""
    mock_profile = {
        "final_category": "Moderate",
        "tolerance_category": "Moderate",
        "tolerance_score": 16,
        "capacity_category": "Aggressive",
        "factor_breakdown": {
            "income_stability": "Aggressive",
            "debt_burden": "Aggressive",
            "emergency_fund": "Moderate",
            "disposable_income": "Moderate",
        },
        "mismatch": True,
        "used_tolerance_only": False,
        "next_reassessment_due": "2026-09-01T00:00:00",
    }
    monkeypatch.setattr("app.ml.chat_tools.get_current_risk_profile", AsyncMock(return_value=mock_profile))

    result = asyncio.run(get_risk_profile("test_user"))
    assert result["final_category"] == "Moderate"
    assert result["mismatch"] is True
    assert result["factor_breakdown"]["emergency_fund"] == "Moderate"


# ═════════════════════════════════════════════════════════════════════════════
# Tests: _resolve_month helper
# ═════════════════════════════════════════════════════════════════════════════

def test_resolve_month_none():
    """None defaults to current month."""
    expected = date.today().strftime("%Y-%m")
    assert _resolve_month(None) == expected


def test_resolve_month_this_month():
    """'this month' resolves to current month."""
    expected = date.today().strftime("%Y-%m")
    assert _resolve_month("this month") == expected
    assert _resolve_month("current") == expected


def test_resolve_month_last_month():
    """'last month' resolves to previous calendar month."""
    today = date.today()
    first = today.replace(day=1)
    prev = first - timedelta(days=1)
    expected = prev.strftime("%Y-%m")
    assert _resolve_month("last month") == expected
    assert _resolve_month("previous") == expected


def test_resolve_month_n_months_ago():
    """'2 months ago' resolves correctly."""
    result = _resolve_month("2 months ago")
    # Should be a valid YYYY-MM string
    assert len(result) == 7
    assert result[4] == "-"


def test_resolve_month_yyyy_mm_passthrough():
    """YYYY-MM format passes through unchanged."""
    assert _resolve_month("2026-05") == "2026-05"
    assert _resolve_month("2025-12") == "2025-12"


def test_resolve_month_unrecognized_defaults():
    """Unrecognized strings default to current month."""
    expected = date.today().strftime("%Y-%m")
    assert _resolve_month("gibberish") == expected


# ═════════════════════════════════════════════════════════════════════════════
# Tests: get_spending_analysis tool
# ═════════════════════════════════════════════════════════════════════════════

def _make_txn(date_str, category, amount, is_expense=True):
    """Build a minimal transaction dict for mocking."""
    return {
        "date": date_str,
        "category": category,
        "amount": amount,
        "is_expense": is_expense,
        "description": f"Test {category}",
        "expense_pattern": "one_off",
        "payee_id": "",
    }


def test_get_spending_analysis_no_transactions(monkeypatch):
    """Returns insufficient_data when user has no transactions."""
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=[]))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    result = asyncio.run(get_spending_analysis("test_user"))
    assert result["insufficient_data"] is True


def test_get_spending_analysis_with_data(monkeypatch):
    """Returns structured analysis with categories and flagged status."""
    txns = (
        [_make_txn(f"2026-05-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
        + [_make_txn(f"2026-06-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
        + [_make_txn(f"2026-07-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
        + [_make_txn(f"2026-08-{d:02d}", "Food & Delivery", 1000) for d in range(1, 6)]
    )
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    result = asyncio.run(get_spending_analysis("test_user", month="2026-08"))

    assert result["month"] == "2026-08"
    assert "categories" in result
    assert len(result["categories"]) >= 1
    food = result["categories"][0]
    assert food["category"] == "Food & Delivery"
    assert food["total_spent"] == 5000.0
    assert food["flagged"] is True
    assert "no_flags" in result


def test_get_spending_analysis_category_filter(monkeypatch):
    """Filters to a single category when specified."""
    txns = (
        [_make_txn("2026-08-01", "Food & Delivery", 500)]
        + [_make_txn("2026-08-01", "Transport", 200)]
    )
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    result = asyncio.run(get_spending_analysis("test_user", month="2026-08", category="Transport"))

    assert len(result["categories"]) == 1
    assert result["categories"][0]["category"] == "Transport"


def test_get_spending_analysis_category_not_found(monkeypatch):
    """Returns insufficient_data when category has no spend in the month."""
    txns = [_make_txn("2026-08-01", "Food & Delivery", 500)]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    result = asyncio.run(get_spending_analysis("test_user", month="2026-08", category="Travel"))
    assert result["insufficient_data"] is True


def test_get_spending_analysis_no_flags(monkeypatch):
    """When nothing is flagged, no_flags is True."""
    # Stable spending - same amount every month, no spike.
    txns = (
        [_make_txn(f"2026-05-15", "Food & Delivery", 500)]
        + [_make_txn(f"2026-06-15", "Food & Delivery", 500)]
        + [_make_txn(f"2026-07-15", "Food & Delivery", 500)]
        + [_make_txn(f"2026-08-15", "Food & Delivery", 500)]
    )
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    result = asyncio.run(get_spending_analysis("test_user", month="2026-08"))
    assert result["no_flags"] is True


def test_get_spending_analysis_insufficient_history_marker(monkeypatch):
    """Categories with <2 months history include insufficient_history marker."""
    # Only 1 month of history before target.
    txns = (
        [_make_txn("2026-07-15", "Food & Delivery", 500)]
        + [_make_txn("2026-08-15", "Food & Delivery", 800)]
    )
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    result = asyncio.run(get_spending_analysis("test_user", month="2026-08"))
    food = result["categories"][0]
    assert food.get("insufficient_history") is True


# ═════════════════════════════════════════════════════════════════════════════
# Tests: get_category_transactions tool
# ═════════════════════════════════════════════════════════════════════════════

def test_get_category_transactions_returns_list(monkeypatch):
    """Returns transaction list for category+month."""
    txns = [
        _make_txn("2026-08-01", "Food & Delivery", 500),
        _make_txn("2026-08-10", "Food & Delivery", 300),
        _make_txn("2026-08-05", "Transport", 200),
    ]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))

    result = asyncio.run(get_category_transactions("test_user", "Food & Delivery", month="2026-08"))

    assert result["category"] == "Food & Delivery"
    assert result["transaction_count"] == 2
    assert result["total_spent"] == 800.0
    assert len(result["transactions"]) == 2


def test_get_category_transactions_empty(monkeypatch):
    """Returns insufficient_data when no transactions match."""
    txns = [_make_txn("2026-08-01", "Food & Delivery", 500)]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))

    result = asyncio.run(get_category_transactions("test_user", "Travel", month="2026-08"))
    assert result["insufficient_data"] is True


def test_get_category_transactions_no_user_data(monkeypatch):
    """Returns insufficient_data when user has no transactions at all."""
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=[]))

    result = asyncio.run(get_category_transactions("test_user", "Food & Delivery"))
    assert result["insufficient_data"] is True


def test_get_category_transactions_respects_limit(monkeypatch):
    """Truncates results when more than limit transactions exist."""
    txns = [_make_txn(f"2026-08-{d:02d}", "Food & Delivery", 100) for d in range(1, 26)]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))

    result = asyncio.run(get_category_transactions("test_user", "Food & Delivery", month="2026-08", limit=5))
    assert result["transaction_count"] == 25
    assert result["showing"] == 5
    assert result["truncated"] is True

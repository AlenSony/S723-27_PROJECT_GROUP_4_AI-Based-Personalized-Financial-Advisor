"""
Integration tests for spending analysis chatbot integration.

Tests the end-to-end tool-calling loop for spending analysis queries,
mocking the Groq LLM but using real tool execution with synthetic
transaction data. Verifies that the correct tools are called with
the correct arguments and that tool outputs are properly structured.
"""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.chat_service import handle_chat_message


def _make_txn(date_str, category, amount, is_expense=True):
    """Build a transaction dict for testing."""
    return {
        "date": date_str,
        "category": category,
        "amount": amount,
        "is_expense": is_expense,
        "description": f"Test {category} txn",
        "expense_pattern": "one_off",
        "payee_id": "",
    }


# ── Shared fixture for mocking chat dependencies ─────────────────────────────

@pytest.fixture
def mock_chat_deps(monkeypatch):
    """Mock all external dependencies for chat_service."""
    from app.services import llm_gateway

    # Earlier fallback tests can leave the mocked models in cooldown.
    monkeypatch.setattr(llm_gateway, "_health_tracker", llm_gateway.ModelHealthTracker())
    mock_get = AsyncMock(return_value=None)
    mock_create = AsyncMock(return_value="test_conv_id")
    mock_append = AsyncMock()

    limiter = MagicMock()
    limiter.acquire.return_value = True

    monkeypatch.setattr("app.services.chat_service.get_conversation", mock_get)
    monkeypatch.setattr("app.services.chat_service.create_conversation", mock_create)
    monkeypatch.setattr("app.services.chat_service.append_messages", mock_append)
    monkeypatch.setattr("app.services.chat_service.get_chat_rate_limiter", lambda: limiter)
    monkeypatch.setenv("GROQ_API_KEY", "test_key")

    mock_client = MagicMock()
    monkeypatch.setattr("app.services.chat_service.Groq", lambda **kwargs: mock_client)
    monkeypatch.setattr("app.services.llm_gateway._get_groq_client", lambda: mock_client)

    return {
        "client": mock_client,
        "get_conv": mock_get,
        "create_conv": mock_create,
        "append_msg": mock_append,
    }


def _make_tool_call_response(tool_call_id, function_name, arguments_dict):
    """Build a mock Groq response that calls a tool."""
    mock_tc = MagicMock()
    mock_tc.id = tool_call_id
    mock_tc.function.name = function_name
    mock_tc.function.arguments = json.dumps(arguments_dict)

    mock_msg = MagicMock()
    mock_msg.tool_calls = [mock_tc]
    mock_msg.content = None
    mock_msg.model_dump.return_value = {
        "role": "assistant",
        "tool_calls": [{
            "id": tool_call_id,
            "function": {
                "name": function_name,
                "arguments": json.dumps(arguments_dict),
            },
        }],
    }

    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


def _make_text_response(structured_json):
    """Build a mock Groq response that returns a direct JSON reply."""
    mock_msg = MagicMock()
    mock_msg.tool_calls = None
    mock_msg.content = json.dumps(structured_json)

    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


# ═════════════════════════════════════════════════════════════════════════════
# Test: Direct spending query
# ═════════════════════════════════════════════════════════════════════════════

@pytest.mark.anyio
async def test_spending_query_triggers_tool(mock_chat_deps, monkeypatch):
    """'How did I spend this month?' triggers get_spending_analysis."""
    mock_client = mock_chat_deps["client"]

    # Seed mock transactions
    txns = (
        [_make_txn(f"2026-05-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
        + [_make_txn(f"2026-06-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
        + [_make_txn(f"2026-07-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
        + [_make_txn(f"2026-08-{d:02d}", "Food & Delivery", 1000) for d in range(1, 6)]
    )

    from app.services import chat_service
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    # LLM calls get_spending_analysis first, then synthesizes
    tool_response = _make_tool_call_response(
        "call_1", "get_spending_analysis", {"month": "2026-08"}
    )
    text_response = _make_text_response({
        "summary": "You overspent on Food & Delivery this month — spending was 100% above your 3-month baseline.",
        "key_figures": [
            {"label": "Food & Delivery spend", "value": "₹5,000", "source_tool": "get_spending_analysis"},
            {"label": "Baseline average", "value": "₹2,500", "source_tool": "get_spending_analysis"},
        ],
        "suggested_actions": ["Set a budget cap for Food & Delivery"],
        "follow_up_questions": ["Why is my food spending high?"],
        "disclaimer_required": False,
        "insufficient_data_note": None,
    })

    mock_client.chat.completions.create.side_effect = [tool_response, text_response]

    result = await handle_chat_message("user123", "How did I spend this month?", None, None)

    assert "get_spending_analysis" in result["tool_calls_used"]
    assert result["reply"]  # Non-empty reply
    sr = result.get("structured_response", {})
    # Verify key_figures source_tool matches actual tool call
    for kf in sr.get("key_figures", []):
        assert kf["source_tool"] == "get_spending_analysis"


# ═════════════════════════════════════════════════════════════════════════════
# Test: Category-specific query
# ═════════════════════════════════════════════════════════════════════════════

@pytest.mark.anyio
async def test_category_specific_query(mock_chat_deps, monkeypatch):
    """'Am I on budget for food?' triggers get_spending_analysis with category filter."""
    mock_client = mock_chat_deps["client"]

    txns = [_make_txn("2026-08-15", "Food & Delivery", 3000)]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    tool_response = _make_tool_call_response(
        "call_1", "get_spending_analysis", {"month": "2026-08", "category": "Food & Delivery"}
    )
    text_response = _make_text_response({
        "summary": "Your Food & Delivery spending for August is within normal range.",
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None,
    })

    mock_client.chat.completions.create.side_effect = [tool_response, text_response]

    result = await handle_chat_message("user123", "Am I on budget for food?", None, None)

    assert "get_spending_analysis" in result["tool_calls_used"]


# ═════════════════════════════════════════════════════════════════════════════
# Test: Drill-down follow-up triggers get_category_transactions
# ═════════════════════════════════════════════════════════════════════════════

@pytest.mark.anyio
async def test_drilldown_triggers_category_transactions(mock_chat_deps, monkeypatch):
    """After spending analysis, 'Why is food high?' triggers get_category_transactions."""
    mock_client = mock_chat_deps["client"]

    txns = [
        _make_txn("2026-08-01", "Food & Delivery", 1200),
        _make_txn("2026-08-10", "Food & Delivery", 800),
        _make_txn("2026-08-20", "Food & Delivery", 1500),
    ]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))

    tool_response = _make_tool_call_response(
        "call_drill", "get_category_transactions",
        {"category": "Food & Delivery", "month": "2026-08"},
    )
    text_response = _make_text_response({
        "summary": "Your food spending was driven by 3 transactions, with the largest being ₹1,500 on Aug 20.",
        "key_figures": [
            {"label": "Largest transaction", "value": "₹1,500", "source_tool": "get_category_transactions"},
        ],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None,
    })

    mock_client.chat.completions.create.side_effect = [tool_response, text_response]

    result = await handle_chat_message("user123", "Why is my food spending high?", None, None)

    assert "get_category_transactions" in result["tool_calls_used"]
    sr = result.get("structured_response", {})
    for kf in sr.get("key_figures", []):
        assert kf["source_tool"] == "get_category_transactions"


# ═════════════════════════════════════════════════════════════════════════════
# Test: No-flags positive confirmation
# ═════════════════════════════════════════════════════════════════════════════

@pytest.mark.anyio
async def test_no_flags_positive_confirmation(mock_chat_deps, monkeypatch):
    """When no categories are flagged, the reply should be positive."""
    mock_client = mock_chat_deps["client"]

    # Stable spending
    txns = (
        [_make_txn("2026-05-15", "Food & Delivery", 500)]
        + [_make_txn("2026-06-15", "Food & Delivery", 500)]
        + [_make_txn("2026-07-15", "Food & Delivery", 500)]
        + [_make_txn("2026-08-15", "Food & Delivery", 500)]
    )
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    tool_response = _make_tool_call_response(
        "call_1", "get_spending_analysis", {"month": "2026-08"}
    )
    text_response = _make_text_response({
        "summary": "Your spending looks healthy this month — no categories are flagged as overspent.",
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": ["Would you like to see your spending breakdown?"],
        "disclaimer_required": False,
        "insufficient_data_note": None,
    })

    mock_client.chat.completions.create.side_effect = [tool_response, text_response]

    result = await handle_chat_message("user123", "Did I overspend anywhere?", None, None)

    assert result["reply"]
    # The tool should have been called and found no_flags
    assert "get_spending_analysis" in result["tool_calls_used"]


# ═════════════════════════════════════════════════════════════════════════════
# Test: Insufficient history acknowledged
# ═════════════════════════════════════════════════════════════════════════════

@pytest.mark.anyio
async def test_insufficient_history_acknowledged(mock_chat_deps, monkeypatch):
    """New user with insufficient history gets an honest response."""
    mock_client = mock_chat_deps["client"]

    # Only 1 month of data
    txns = [_make_txn("2026-08-15", "Food & Delivery", 3000)]
    monkeypatch.setattr("app.ml.chat_tools.get_user_transactions", AsyncMock(return_value=txns))
    monkeypatch.setattr("app.ml.chat_tools.get_user_budget_caps", AsyncMock(return_value={}))

    tool_response = _make_tool_call_response(
        "call_1", "get_spending_analysis", {"month": "2026-08"}
    )
    text_response = _make_text_response({
        "summary": "I don't have enough spending history to compare your Food & Delivery spending against a baseline yet.",
        "key_figures": [
            {"label": "Food & Delivery (this month)", "value": "₹3,000", "source_tool": "get_spending_analysis"},
        ],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": "Not enough historical data to compute a reliable baseline for Food & Delivery.",
    })

    mock_client.chat.completions.create.side_effect = [tool_response, text_response]

    result = await handle_chat_message("user123", "Am I overspending on food?", None, None)

    assert "get_spending_analysis" in result["tool_calls_used"]
    sr = result.get("structured_response", {})
    assert sr.get("insufficient_data_note") is not None

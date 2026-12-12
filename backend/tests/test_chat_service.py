import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.llm_gateway import LLMGatewayError

from app.services.chat_service import handle_chat_message, MAX_TOOL_CALL_ROUNDS


def _wrap_as_gateway_response(mock_response, model_id="llama-3.3-70b-versatile"):
    """Wrap a mock response to return as a (response, model_id) tuple like the gateway."""
    return (mock_response, model_id)


@pytest.mark.anyio
async def test_routing_and_multiple_real_tools_share_one_history_read_per_turn(mock_chat_deps, monkeypatch, mongo_db):
    from bson import ObjectId
    from app.db import transactions_repository as repository

    uid = ObjectId()
    await mongo_db.transactions.insert_one({"_id": "expense", "user_id": uid, "date": "2026-10-03",
                                           "amount": 25, "is_expense": True, "category": "Food"})
    load = AsyncMock(wraps=repository._load_user_transactions)
    monkeypatch.setattr(repository, "_load_user_transactions", load)
    tools = []
    for name, args in [("get_category_trend", {"category": "Food"}),
                       ("get_category_transactions", {"category": "Food", "month": "2026-10"})]:
        tool = MagicMock()
        tool.id = name
        tool.function.name = name
        tool.function.arguments = json.dumps(args)
        tools.append(tool)
    tool_message = MagicMock(tool_calls=tools, content=None)
    tool_message.model_dump.return_value = {"role": "assistant", "content": None, "tool_calls": []}
    final_message = MagicMock(tool_calls=None, content=json.dumps({"summary": "Food spending is 25"}))
    responses = [_wrap_as_gateway_response(MagicMock(choices=[MagicMock(message=m)]))
                 for m in (tool_message, final_message)]
    for expected in (1, 2):
        mock_chat_deps["llm_call"].side_effect = list(responses)
        result = await handle_chat_message(str(uid), "Show Food transactions and trend in October 2026", None, None)
        assert set(result["tool_calls_used"]) == {"get_category_trend", "get_category_transactions"}
        assert load.await_count == expected


@pytest.mark.anyio
@pytest.mark.parametrize(("tool_verdict", "with_options"), [
    (None, False), ("not_recommended", False), ("recommended", False),
    ("not_recommended", True), ("recommended", True),
])
async def test_scheme_cards_require_this_turns_affordability_checked_tool(
    mock_chat_deps, monkeypatch, tool_verdict, with_options,
):
    from app.services import chat_service
    allowed = {"institution": "Checked Bank", "affordability": {"verdict": "recommended"}}
    model_payload = {"summary": "Checked schemes" if tool_verdict == "recommended" else "Take the invented loan",
                     "schemes": [{"institution": "Invented Bank"}], "suggested_actions": ["Apply now"],
                     "key_figures": [], "disclaimer_required": False}
    final_message = MagicMock()
    final_message.tool_calls = None
    final_message.content = json.dumps(model_payload)
    final_response = MagicMock()
    final_response.choices = [MagicMock(message=final_message)]
    responses = []
    if tool_verdict is not None:
        tool_result = {"verdict": tool_verdict, "reason": "Affordability check blocked this amount",
                       "recommended_schemes": [allowed]}
        if with_options:
            tool_result["available_schemes"] = [
                {"institution": "Published Bank", "product_name": "Test Loan", "loan_type": "personal"},
            ]
        monkeypatch.setitem(chat_service.TOOL_FUNCTIONS, "get_loan_schemes_tool", AsyncMock(return_value=tool_result))
        tool = MagicMock()
        tool.id = "schemes"
        tool.function.name = "get_loan_schemes_tool"
        tool.function.arguments = '{"loan_type":"personal","loan_amount":100000,"tenure_months":12}'
        message = MagicMock()
        message.tool_calls = [tool]
        message.content = None
        message.model_dump.return_value = {"role": "assistant", "content": None, "tool_calls": []}
        response = MagicMock()
        response.choices = [MagicMock(message=message)]
        responses.append(_wrap_as_gateway_response(response))
    responses.append(_wrap_as_gateway_response(final_response))
    mock_chat_deps["llm_call"].side_effect = responses
    result = await handle_chat_message("user123", "Show me personal loan schemes", None, None)
    structure = result["structured_response"]
    assert structure["schemes"] == ([allowed] if tool_verdict == "recommended" else [] if tool_verdict else None)
    if with_options:
        assert structure["loan_options"]["verdict"] == tool_verdict
        assert structure["loan_options"]["available_schemes"][0]["institution"] == "Published Bank"
        assert "blocked this amount" not in result["reply"]
        mock_chat_deps["llm_call"].assert_called_once()
    if tool_verdict != "recommended":
        assert "invented" not in structure["summary"].lower()
        assert structure["suggested_actions"] == []
        assert structure["disclaimer_required"] is True


@pytest.fixture
def mock_chat_deps(monkeypatch):
    mock_get = AsyncMock(return_value=None)
    mock_create = AsyncMock(return_value="new_conv_id")
    mock_append = AsyncMock()
    
    limiter = MagicMock()
    limiter.acquire.return_value = True
    
    monkeypatch.setattr("app.services.chat_service.get_conversation", mock_get)
    monkeypatch.setattr("app.services.chat_service.create_conversation", mock_create)
    monkeypatch.setattr("app.services.chat_service.append_messages", mock_append)
    monkeypatch.setattr("app.services.chat_service.get_chat_rate_limiter", lambda: limiter)
    monkeypatch.setenv("GROQ_API_KEY", "test_key")
    
    # Mock the gateway's call_llm_with_fallback instead of the Groq client directly
    mock_llm_call = MagicMock()
    monkeypatch.setattr("app.services.chat_service.call_llm_with_fallback", mock_llm_call)
    
    return {
        "get_conv": mock_get,
        "create_conv": mock_create,
        "append_msg": mock_append,
        "limiter": limiter,
        "llm_call": mock_llm_call,
    }



@pytest.mark.anyio
async def test_direct_reply(mock_chat_deps):
    mock_llm_call = mock_chat_deps["llm_call"]
    
    # Setup mock Groq response (no tool calls, returns strict JSON)
    mock_message = MagicMock()
    mock_message.tool_calls = None
    mock_message.content = json.dumps({
        "summary": "Hello there!",
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": ["Can you place a stock order for me?"],
        "disclaimer_required": False,
        "insufficient_data_note": None,
    })
    
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    mock_llm_call.return_value = _wrap_as_gateway_response(mock_response)

    result = await handle_chat_message("user123", "Hi", None, None)
    
    assert result["reply"] == "Hello there!"
    assert result["tool_calls_used"] is None
    assert result["conversation_id"] == "new_conv_id"
    assert result["structured_response"]["follow_up_questions"] == []


@pytest.mark.anyio
@pytest.mark.parametrize("question, expected", [
    ("What does the stock comparison chart measure?", "first trading date"),
    ("How do stock price gains differ from company profits?", "after expenses"),
    ("How does the app use my investment risk profile?", "goal horizon"),
    ("What does EMI mean?", "equated monthly instalment"),
])
async def test_supported_explanations_answer_without_tools_or_groq(
    mock_chat_deps, monkeypatch, question, expected,
):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    transactions = AsyncMock()
    monkeypatch.setattr("app.services.chat_service.get_user_transactions", transactions)
    response = await handle_chat_message("user123", question, None, None)
    assert expected in response["reply"]
    assert response["structured_response"]["follow_up_questions"] == []
    assert response["tool_calls_used"] is None
    transactions.assert_not_awaited()
    mock_chat_deps["llm_call"].assert_not_called()


@pytest.mark.anyio
async def test_single_tool_call(mock_chat_deps, monkeypatch):
    mock_llm_call = mock_chat_deps["llm_call"]
    
    mock_tool = AsyncMock(return_value={"monthly": []})
    monkeypatch.setitem(
        globals().get("app.services.chat_service.TOOL_FUNCTIONS", {}),
        "get_monthly_summary",
        mock_tool
    )
    from app.services import chat_service
    monkeypatch.setitem(chat_service.TOOL_FUNCTIONS, "get_monthly_summary", mock_tool)
    
    # 1st Groq response: calls tool
    mock_tool_call = MagicMock()
    mock_tool_call.id = "call_1"
    mock_tool_call.function.name = "get_monthly_summary"
    mock_tool_call.function.arguments = '{"month": "2026-05"}'
    
    mock_message_1 = MagicMock()
    mock_message_1.tool_calls = [mock_tool_call]
    mock_message_1.content = None
    mock_message_1.model_dump.return_value = {
        "role": "assistant",
        "tool_calls": [{"id": "call_1", "function": {"name": "get_monthly_summary", "arguments": '{"month": "2026-05"}'}}]
    }
    
    mock_choice_1 = MagicMock()
    mock_choice_1.message = mock_message_1
    mock_response_1 = MagicMock()
    mock_response_1.choices = [mock_choice_1]
    
    # 2nd Groq response: direct text in JSON
    mock_message_2 = MagicMock()
    mock_message_2.tool_calls = None
    mock_message_2.content = json.dumps({
        "summary": "Here is your summary.",
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None
    })
    mock_choice_2 = MagicMock()
    mock_choice_2.message = mock_message_2
    mock_response_2 = MagicMock()
    mock_response_2.choices = [mock_choice_2]
    
    mock_llm_call.side_effect = [
        _wrap_as_gateway_response(mock_response_1),
        _wrap_as_gateway_response(mock_response_2),
    ]
    
    result = await handle_chat_message("user123", "Get summary", None, None)
    
    assert result["reply"] == "Here is your summary."
    assert "get_monthly_summary" in result["tool_calls_used"]
    mock_tool.assert_called_once_with(month="2026-05", user_id="user123")


@pytest.mark.anyio
async def test_loop_cap(mock_chat_deps, monkeypatch):
    mock_llm_call = mock_chat_deps["llm_call"]
    
    from app.services import chat_service
    mock_tool = AsyncMock(return_value={"monthly": []})
    monkeypatch.setitem(chat_service.TOOL_FUNCTIONS, "dummy_tool", mock_tool)
    
    def make_tool_call_response(round_idx):
        mock_tc = MagicMock()
        mock_tc.id = f"call_{round_idx}"
        mock_tc.function.name = "dummy_tool"
        # Different arguments each time to test max loop cap
        mock_tc.function.arguments = json.dumps({"arg": round_idx})
        
        mock_msg = MagicMock()
        mock_msg.tool_calls = [mock_tc]
        mock_msg.content = None
        mock_msg.model_dump.return_value = {
            "role": "assistant",
            "tool_calls": [{"id": f"call_{round_idx}", "function": {"name": "dummy_tool", "arguments": json.dumps({"arg": round_idx})}}]
        }
        
        choice = MagicMock()
        choice.message = mock_msg
        resp = MagicMock()
        resp.choices = [choice]
        return resp
    
    # Return different tool calls up to MAX_TOOL_CALL_ROUNDS
    mock_llm_call.side_effect = [
        _wrap_as_gateway_response(make_tool_call_response(i))
        for i in range(MAX_TOOL_CALL_ROUNDS + 1)
    ]
    
    result = await handle_chat_message("user123", "Loop me", None, None)
    
    # Should exit after MAX_TOOL_CALL_ROUNDS with fallback
    assert result["reply"] == "I'm having trouble answering that - could you rephrase?"
    assert mock_llm_call.call_count == MAX_TOOL_CALL_ROUNDS


@pytest.mark.anyio
async def test_context_injection(mock_chat_deps, monkeypatch):
    mock_llm_call = mock_chat_deps["llm_call"]
    monkeypatch.setattr("app.services.chat_service._get_recommendation_evidence", lambda rec_id: {"some_data": 123})
    
    mock_message = MagicMock()
    mock_message.tool_calls = None
    mock_message.content = json.dumps({
        "summary": "Checked context.",
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None
    })
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    mock_llm_call.return_value = _wrap_as_gateway_response(mock_response)
    
    await handle_chat_message("user123", "Hi", None, {"recommendation_id": "rec-1"})
    
    # Verify the ephemeral messages sent to the gateway included the context
    call_kwargs = mock_llm_call.call_args
    messages = call_kwargs.kwargs.get("messages") or call_kwargs[1].get("messages")
    
    assert "Context for this turn" in messages[1]["content"]
    assert "rec-1" in messages[1]["content"]


@pytest.mark.anyio
async def test_rate_limit_error_handling(mock_chat_deps):
    """When the LLM gateway exhausts all models, chat_service returns a friendly error."""
    mock_llm_call = mock_chat_deps["llm_call"]
    mock_llm_call.side_effect = LLMGatewayError("All models failed", errors=[])
    
    result = await handle_chat_message("user123", "Hi", None, None)
    
    assert "trouble connecting" in result["reply"].lower()


@pytest.mark.anyio
async def test_multi_turn_history_persistence(mock_chat_deps):
    """Test that turn 2 with existing conversation_id properly appends to existing messages."""
    mock_llm_call = mock_chat_deps["llm_call"]
    mock_get = mock_chat_deps["get_conv"]
    mock_append = mock_chat_deps["append_msg"]
    
    # Existing conversation in DB
    existing_conv = {
        "_id": "conv_existing",
        "user_id": "user123",
        "messages": [
            {"role": "system", "content": "SYSTEM_PROMPT"},
            {"role": "user", "content": "Turn 1 prompt", "timestamp": "2026-09-12T00:00:00Z"},
            {
                "role": "assistant",
                "content": "Turn 1 answer",
                "structured_response": {
                    "summary": "Turn 1 answer",
                    "key_figures": [],
                    "suggested_actions": [],
                    "follow_up_questions": [],
                    "disclaimer_required": False,
                    "insufficient_data_note": None
                },
                "timestamp": "2026-09-12T00:00:05Z"
            }
        ]
    }
    mock_get.return_value = existing_conv
    
    mock_message = MagicMock()
    mock_message.tool_calls = None
    mock_message.content = json.dumps({
        "summary": "Turn 2 elaboration",
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None
    })
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock(choices=[mock_choice])
    mock_llm_call.return_value = _wrap_as_gateway_response(mock_response)
    
    result = await handle_chat_message("user123", "Turn 2 prompt", conversation_id="conv_existing", context=None)
    
    assert result["conversation_id"] == "conv_existing"
    assert result["reply"] == "Turn 2 elaboration"
    
    # Verify append_messages was called with only new messages (Turn 2 user and assistant)
    mock_append.assert_called_once()
    args, _ = mock_append.call_args
    conv_id, user_id, new_msgs = args
    assert conv_id == "conv_existing"
    assert len(new_msgs) == 2
    assert new_msgs[0]["role"] == "user"
    assert new_msgs[0]["content"] == "Turn 2 prompt"
    assert new_msgs[1]["role"] == "assistant"
    assert new_msgs[1]["content"] == "Turn 2 elaboration"


@pytest.mark.anyio
async def test_handle_chat_message_drops_hallucinated_figures(mock_chat_deps, monkeypatch):
    mock_llm_call = mock_chat_deps["llm_call"]
    from app.services import chat_service
    mock_tool = AsyncMock(return_value={"monthly": []})
    monkeypatch.setitem(chat_service.TOOL_FUNCTIONS, "get_monthly_summary", mock_tool)
    
    # First response: tool call
    tool_call_msg = MagicMock()
    tool_call_msg.content = None
    tool_call_mock = MagicMock()
    tool_call_mock.id = "call_mock_1"
    tool_call_mock.function.name = "get_monthly_summary"
    tool_call_mock.function.arguments = "{}"
    tool_call_msg.tool_calls = [tool_call_mock]
    tool_call_msg.model_dump.return_value = {"role": "assistant", "tool_calls": [{"id": "call_mock_1", "function": {"name": "get_monthly_summary", "arguments": "{}"}}]}
    
    # Second response: text with valid and invalid figures
    text_msg = MagicMock()
    text_msg.tool_calls = None
    structured_content = {
        "summary": "Here is your summary.",
        "key_figures": [
            {"label": "Valid", "value": "100", "source_tool": "get_monthly_summary"},
            {"label": "Invalid", "value": "200", "source_tool": "hallucinated_tool"}
        ],
        "suggested_actions": ["Action 1"],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None
    }
    text_msg.content = json.dumps(structured_content)
    
    mock_llm_call.side_effect = [
        _wrap_as_gateway_response(MagicMock(choices=[MagicMock(message=tool_call_msg)])),
        _wrap_as_gateway_response(MagicMock(choices=[MagicMock(message=text_msg)])),
    ]
    
    result = await handle_chat_message("user123", "Hello", None, None)
    
    assert result["tool_calls_used"] == ["get_monthly_summary"]
    structured_response = result["structured_response"]
    assert len(structured_response["key_figures"]) == 1
    assert structured_response["key_figures"][0]["source_tool"] == "get_monthly_summary"



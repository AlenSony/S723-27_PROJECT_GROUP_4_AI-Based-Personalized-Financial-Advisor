import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from groq import RateLimitError

from app.services.chat_service import handle_chat_message, MAX_TOOL_CALL_ROUNDS


@pytest.fixture
def mock_get_conversation(mocker):
    return mocker.patch("app.services.chat_service.get_conversation", return_value=None)


@pytest.fixture
def mock_create_conversation(mocker):
    return mocker.patch("app.services.chat_service.create_conversation", return_value="new_conv_id")


@pytest.fixture
def mock_append_messages(mocker):
    return mocker.patch("app.services.chat_service.append_messages")


@pytest.fixture
def mock_rate_limiter(mocker):
    limiter = MagicMock()
    limiter.acquire.return_value = True
    mocker.patch("app.services.chat_service.get_chat_rate_limiter", return_value=limiter)
    return limiter


@pytest.fixture
def mock_groq_client(mocker):
    # Mock os.environ to ensure API key is present
    mocker.patch.dict("os.environ", {"GROQ_API_KEY": "test_key"})
    mock_client = MagicMock()
    mocker.patch("app.services.chat_service.Groq", return_value=mock_client)
    return mock_client


@pytest.mark.asyncio
async def test_direct_reply(mock_get_conversation, mock_create_conversation, mock_groq_client, mock_rate_limiter):
    # Setup mock Groq response (no tool calls)
    mock_message = MagicMock()
    mock_message.tool_calls = None
    mock_message.content = "Hello there!"
    
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    mock_groq_client.chat.completions.create.return_value = mock_response

    result = await handle_chat_message("user123", "Hi", None, None)
    
    assert result["reply"] == "Hello there!"
    assert result["tool_calls_used"] is None
    assert result["conversation_id"] == "new_conv_id"


@pytest.mark.asyncio
async def test_single_tool_call(mock_get_conversation, mock_create_conversation, mock_groq_client, mock_rate_limiter, mocker):
    # Setup tool registry mock
    mock_tool = AsyncMock(return_value={"monthly": []})
    mocker.patch.dict("app.services.chat_service.TOOL_FUNCTIONS", {"get_monthly_summary": mock_tool})
    
    # 1st Groq response: calls tool
    mock_tool_call = MagicMock()
    mock_tool_call.function.name = "get_monthly_summary"
    mock_tool_call.function.arguments = '{"month": "2026-05"}'
    
    mock_message_1 = MagicMock()
    mock_message_1.tool_calls = [mock_tool_call]
    mock_message_1.content = None
    mock_message_1.model_dump.return_value = {"role": "assistant", "tool_calls": [{"function": {"name": "get_monthly_summary"}}]}
    
    mock_choice_1 = MagicMock()
    mock_choice_1.message = mock_message_1
    mock_response_1 = MagicMock()
    mock_response_1.choices = [mock_choice_1]
    
    # 2nd Groq response: direct text
    mock_message_2 = MagicMock()
    mock_message_2.tool_calls = None
    mock_message_2.content = "Here is your summary."
    mock_choice_2 = MagicMock()
    mock_choice_2.message = mock_message_2
    mock_response_2 = MagicMock()
    mock_response_2.choices = [mock_choice_2]
    
    mock_groq_client.chat.completions.create.side_effect = [mock_response_1, mock_response_2]
    
    result = await handle_chat_message("user123", "Get summary", None, None)
    
    assert result["reply"] == "Here is your summary."
    assert "get_monthly_summary" in result["tool_calls_used"]
    
    # Check tool was called with injected user_id (not just what was in args)
    mock_tool.assert_called_once_with(month="2026-05", user_id="user123")


@pytest.mark.asyncio
async def test_loop_cap(mock_get_conversation, mock_create_conversation, mock_groq_client, mock_rate_limiter, mocker):
    mock_tool = AsyncMock(return_value={"monthly": []})
    mocker.patch.dict("app.services.chat_service.TOOL_FUNCTIONS", {"dummy_tool": mock_tool})
    
    mock_tool_call = MagicMock()
    mock_tool_call.function.name = "dummy_tool"
    mock_tool_call.function.arguments = '{}'
    
    mock_message = MagicMock()
    mock_message.tool_calls = [mock_tool_call]
    mock_message.content = None
    mock_message.model_dump.return_value = {"role": "assistant"}
    
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    # Always return a tool call to simulate infinite loop
    mock_groq_client.chat.completions.create.return_value = mock_response
    
    result = await handle_chat_message("user123", "Loop me", None, None)
    
    # Should exit after MAX_TOOL_CALL_ROUNDS with fallback
    assert result["reply"] == "I'm having trouble answering that - could you rephrase?"
    assert mock_groq_client.chat.completions.create.call_count == MAX_TOOL_CALL_ROUNDS


@pytest.mark.asyncio
async def test_context_injection(mock_get_conversation, mock_create_conversation, mock_groq_client, mock_rate_limiter, mocker):
    mocker.patch("app.services.chat_service._get_recommendation_evidence", return_value={"some_data": 123})
    
    mock_message = MagicMock()
    mock_message.tool_calls = None
    mock_message.content = "Checked context."
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    mock_groq_client.chat.completions.create.return_value = mock_response
    
    await handle_chat_message("user123", "Hi", None, {"recommendation_id": "rec-1"})
    
    # Verify the ephemeral messages sent to Groq included the context
    call_args = mock_groq_client.chat.completions.create.call_args[1]
    messages = call_args["messages"]
    
    # System prompt is index 0
    # Context injection should be index 1
    assert "Context for this turn" in messages[1]["content"]
    assert "rec-1" in messages[1]["content"]


@pytest.mark.asyncio
async def test_rate_limit_error_handling(mock_get_conversation, mock_create_conversation, mock_groq_client, mock_rate_limiter, mocker):
    mock_groq_client.chat.completions.create.side_effect = RateLimitError(
        message="Rate limited", response=MagicMock(), body={}
    )
    
    result = await handle_chat_message("user123", "Hi", None, None)
    
    assert "rate limit" in result["reply"].lower()

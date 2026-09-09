import pytest
import json
from unittest.mock import patch, MagicMock
from app.services.chat_service import handle_chat_message
from app.ml.chat_response_schema import get_minimal_safe_structure

@pytest.mark.asyncio
@patch("app.services.chat_service.Groq")
@patch("app.services.chat_service.get_chat_rate_limiter")
@patch("app.services.chat_service.get_conversation")
@patch("app.services.chat_service.create_conversation")
async def test_handle_chat_message_drops_hallucinated_figures(
    mock_create_conv, mock_get_conv, mock_rate_limiter, mock_groq
):
    # Setup mocks
    mock_get_conv.return_value = None
    mock_create_conv.return_value = "new_conv_id"
    mock_limiter = MagicMock()
    mock_limiter.acquire.return_value = True
    mock_rate_limiter.return_value = mock_limiter
    
    mock_client = MagicMock()
    mock_groq.return_value = mock_client
    
    # First response: tool call
    tool_call_msg = MagicMock()
    tool_call_msg.content = None
    tool_call_mock = MagicMock()
    tool_call_mock.function.name = "get_monthly_summary"
    tool_call_mock.function.arguments = "{}"
    tool_call_msg.tool_calls = [tool_call_mock]
    tool_call_msg.model_dump.return_value = {"role": "assistant", "tool_calls": [{"function": {"name": "get_monthly_summary", "arguments": "{}"}}]}
    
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
    
    # Setup the mock to return tool call first, then text
    mock_client.chat.completions.create.side_effect = [
        MagicMock(choices=[MagicMock(message=tool_call_msg)]),
        MagicMock(choices=[MagicMock(message=text_msg)])
    ]
    
    # Mock the tool function
    with patch.dict("app.services.chat_service.TOOL_FUNCTIONS", {"get_monthly_summary": AsyncMock(return_value={"success": True})}):
        result = await handle_chat_message("user123", "Hello", None, None)
    
    assert result["tool_calls_used"] == ["get_monthly_summary"]
    
    structured_response = result["structured_response"]
    assert len(structured_response["key_figures"]) == 1
    assert structured_response["key_figures"][0]["source_tool"] == "get_monthly_summary"

class AsyncMock(MagicMock):
    async def __call__(self, *args, **kwargs):
        return super(AsyncMock, self).__call__(*args, **kwargs)

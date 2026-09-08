import pytest
from app.ml.chat_tools import (
    strip_user_id_from_schema,
    get_monthly_summary,
    get_category_trend,
    TOOL_FUNCTIONS,
    TOOL_SCHEMAS
)

@pytest.mark.asyncio
async def test_strip_user_id_from_schema():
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
    for schema in TOOL_SCHEMAS:
        params = schema.get("function", {}).get("parameters", {})
        props = params.get("properties", {})
        required = params.get("required", [])
        
        assert "user_id" not in props, f"Tool '{schema['function']['name']}' exposes user_id in properties!"
        assert "user_id" not in required, f"Tool '{schema['function']['name']}' exposes user_id in required!"


@pytest.mark.asyncio
async def test_get_monthly_summary_insufficient_data(mocker):
    """Test get_monthly_summary returns explicit insufficient_data when empty."""
    mocker.patch("app.ml.chat_tools.get_monthly_summaries", return_value=[])
    
    result = await get_monthly_summary("test_user")
    assert result.get("insufficient_data") is True
    assert "reason" in result


@pytest.mark.asyncio
async def test_get_category_trend_insufficient_data(mocker):
    """Test get_category_trend returns explicit insufficient_data when no txns."""
    mocker.patch("app.ml.chat_tools.get_user_transactions", return_value=[])
    
    result = await get_category_trend("test_user", "Food & Delivery")
    assert result.get("insufficient_data") is True
    assert "reason" in result

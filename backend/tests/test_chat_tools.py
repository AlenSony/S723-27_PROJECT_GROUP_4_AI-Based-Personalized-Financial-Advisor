import asyncio
from unittest.mock import AsyncMock
import pytest
from app.ml.chat_tools import (
    strip_user_id_from_schema,
    get_monthly_summary,
    get_category_trend,
    get_risk_profile,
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

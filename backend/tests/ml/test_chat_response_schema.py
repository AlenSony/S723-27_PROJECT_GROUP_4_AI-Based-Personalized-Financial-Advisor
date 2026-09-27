import pytest
from app.ml.chat_response_schema import validate_chat_response, get_minimal_safe_structure

def test_validate_chat_response_valid():
    parsed = {
        "summary": "Here is your summary.",
        "key_figures": [
            {"label": "Total Savings", "value": "₹1,000", "source_tool": "get_savings"}
        ],
        "suggested_actions": ["Save more"],
        "follow_up_questions": ["What is an emergency fund?"],
        "disclaimer_required": False,
        "insufficient_data_note": None
    }
    tool_calls_used = ["get_savings"]
    result = validate_chat_response(parsed, tool_calls_used)
    
    assert result["summary"] == "Here is your summary."
    assert len(result["key_figures"]) == 1
    assert result["key_figures"][0]["source_tool"] == "get_savings"
    assert result["suggested_actions"] == ["Save more"]
    assert result["follow_up_questions"] == ["What is an emergency fund?"]
    assert result["disclaimer_required"] is False
    assert result["insufficient_data_note"] is None

def test_validate_chat_response_drops_hallucinated_figures():
    parsed = {
        "summary": "Here is your summary.",
        "key_figures": [
            {"label": "Real Data", "value": "₹1,000", "source_tool": "real_tool"},
            {"label": "Fake Data", "value": "₹5,000", "source_tool": "fake_tool"}
        ]
    }
    tool_calls_used = ["real_tool"]
    result = validate_chat_response(parsed, tool_calls_used)
    
    assert len(result["key_figures"]) == 1
    assert result["key_figures"][0]["source_tool"] == "real_tool"

def test_validate_chat_response_truncates_lists():
    parsed = {
        "summary": "Summary.",
        "suggested_actions": ["1", "2", "3", "4"],
        "follow_up_questions": ["a", "b", "c", "d", "e"]
    }
    result = validate_chat_response(parsed, [])
    assert len(result["suggested_actions"]) == 3
    assert len(result["follow_up_questions"]) == 3

def test_validate_chat_response_defaults():
    parsed = {}
    result = validate_chat_response(parsed, [])
    
    assert result["summary"] == "I couldn't process that clearly - could you rephrase?"
    assert result["key_figures"] == []
    assert result["suggested_actions"] == []
    assert result["follow_up_questions"] == []
    assert result["disclaimer_required"] is True # default is True
    assert result["insufficient_data_note"] is None

def test_get_minimal_safe_structure():
    result = get_minimal_safe_structure("Custom reason")
    assert result["summary"] == "Custom reason"
    assert result["disclaimer_required"] is False
    assert result["key_figures"] == []

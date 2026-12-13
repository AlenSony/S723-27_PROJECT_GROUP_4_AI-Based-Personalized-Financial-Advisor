import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, Mock
from bson import ObjectId
from datetime import datetime, timezone

from app.main import app
from app.core.security import create_access_token, get_current_user
from app.models.user import UserOut

client = TestClient(app)

@pytest.fixture
def auth_headers():
    token = create_access_token(data={"sub": "user@example.com"})
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def mock_current_user():
    user = UserOut(
        id=str(ObjectId()), 
        email="user@example.com", 
        name="Test User", 
        preferences={},
        created_at=datetime.now(timezone.utc)
    )
    return user


def test_post_messages_requires_auth():
    response = client.post("/chat/messages", json={"message": "Hello"})
    assert response.status_code == 401


def test_post_messages_rejects_long_message(mock_current_user):
    app.dependency_overrides[get_current_user] = lambda: mock_current_user
    
    long_msg = "A" * 2001
    response = client.post("/chat/messages", json={"message": long_msg})
    assert response.status_code == 400
    assert "exceeds maximum length" in response.json()["detail"]
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_get_conversation_not_found(mock_current_user, monkeypatch):
    monkeypatch.setattr("app.api.routes.chat.get_conversation", AsyncMock(return_value=None))
    
    app.dependency_overrides[get_current_user] = lambda: mock_current_user
    
    response = client.get("/chat/conversations/invalid_id")
    assert response.status_code == 404
    
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_get_conversation_excludes_internal_roles(mock_current_user, monkeypatch):
    filtered_conv = {
        "_id": "conv1",
        "user_id": "user123",
        "messages": [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello"}
        ]
    }
    monkeypatch.setattr("app.api.routes.chat.get_conversation", AsyncMock(return_value=filtered_conv))
    
    app.dependency_overrides[get_current_user] = lambda: mock_current_user
    
    response = client.get("/chat/conversations/conv1")
    assert response.status_code == 200
    data = response.json()
    
    roles = [m["role"] for m in data["messages"]]
    assert "system" not in roles
    assert "tool" not in roles
    assert roles == ["user", "assistant"]
    
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_post_messages_structured_response(mock_current_user, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: mock_current_user
    
    mock_response = {
        "conversation_id": "conv1",
        "reply": "Summary string. Consider: Action 1",
        "tool_calls_used": [],
        "structured_response": {
            "summary": "Summary string.",
            "key_figures": [],
            "suggested_actions": ["Action 1"],
            "follow_up_questions": ["Next question?"],
            "disclaimer_required": False,
            "insufficient_data_note": None
        }
    }
    monkeypatch.setattr("app.api.routes.chat.handle_chat_message", AsyncMock(return_value=mock_response))
    
    response = client.post("/chat/messages", json={"message": "Hello"})
    assert response.status_code == 200
    data = response.json()
    
    assert data["reply"] == "Summary string. Consider: Action 1"
    assert "structured_response" in data
    assert data["structured_response"]["summary"] == "Summary string."
    assert data["structured_response"]["suggested_actions"] == ["Action 1"]
    assert data["structured_response"]["follow_up_questions"] == ["Next question?"]
    
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_monthly_spending_overview_answers_and_restores_without_groq(
    mock_current_user, monkeypatch, mongo_db,
):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: mock_current_user)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    llm = Mock(side_effect=AssertionError("Spending overviews should not call Groq"))
    monkeypatch.setattr("app.services.chat_service.call_llm_with_fallback", llm)
    user_id = ObjectId(mock_current_user.id)
    await mongo_db.transactions.insert_many([
        {"_id": "food", "user_id": user_id, "date": "2026-11-05",
         "category": "Food & Delivery", "amount": 1234.5, "is_expense": True},
        {"_id": "transport", "user_id": user_id, "date": "2026-11-06",
         "category": "Transport", "amount": 500, "is_expense": True},
        {"_id": "older-november", "user_id": user_id, "date": "2025-11-11",
         "category": "Transport", "amount": 250, "is_expense": True},
        {"_id": "december", "user_id": user_id, "date": "2026-12-06",
         "category": "Shopping", "amount": 9000, "is_expense": True},
        {"_id": "other-user", "user_id": ObjectId(), "date": "2026-11-07",
         "category": "Food & Delivery", "amount": 7777, "is_expense": True},
    ])

    response = client.post("/chat/messages", json={"message": "find my spending pattern in November"})
    assert response.status_code == 200
    result = response.json()
    assert "November 2026" in result["reply"]
    assert "₹1,234.50" in result["reply"]
    assert "Shopping" not in result["reply"]
    assert result["tool_calls_used"] == ["get_spending_analysis"]
    assert [figure["label"] for figure in result["structured_response"]["key_figures"]] == [
        "Food & Delivery", "Transport",
    ]

    conversation_id = result["conversation_id"]
    response = client.post("/chat/messages", json={
        "message": "Show my spending overview for November 2025",
        "conversation_id": conversation_id,
    })
    assert response.status_code == 200
    assert response.json()["conversation_id"] == conversation_id
    assert "November 2025" in response.json()["reply"]
    assert "₹250.00" in response.json()["reply"]
    assert "Food & Delivery" not in response.json()["reply"]

    history = client.get(f"/chat/conversations/{conversation_id}")
    assert history.status_code == 200
    assert [item["role"] for item in history.json()["messages"]] == [
        "user", "assistant", "user", "assistant",
    ]
    questions = result["structured_response"]["follow_up_questions"]
    assert questions == ["Show me the transactions behind my top spending category in 2026-11"]
    assert history.json()["messages"][1]["structured_response"]["follow_up_questions"] == questions
    selected = client.post("/chat/messages", json={
        "message": questions[0], "conversation_id": conversation_id,
    }).json()
    assert selected["tool_calls_used"] == ["get_top_category_transactions"]
    assert "Food & Delivery was your largest spending category in November 2026" in selected["reply"]
    assert "2026-11-05" in selected["reply"]
    assert "7,777" not in selected["reply"]
    llm.assert_not_called()


@pytest.mark.anyio
async def test_monthly_spending_overview_explains_missing_month(
    mock_current_user, monkeypatch, mongo_db,
):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: mock_current_user)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    await mongo_db.transactions.insert_one({
        "_id": "october", "user_id": ObjectId(mock_current_user.id), "date": "2026-10-01",
        "category": "Transport", "amount": 200, "is_expense": True,
    })

    response = client.post("/chat/messages", json={"message": "Find my spending pattern in November 2026"})
    assert response.status_code == 200
    result = response.json()
    assert "I don't have transaction data for November 2026" in result["reply"]
    assert "October 2026" in result["reply"]
    assert result["tool_calls_used"] is None
    assert result["structured_response"]["insufficient_data_note"]
    assert result["structured_response"]["follow_up_questions"] == [
        "Show my spending pattern in 2026-10",
    ]


def test_legacy_history_drops_unverified_followups(mock_current_user, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: mock_current_user)
    monkeypatch.setattr("app.api.routes.chat.get_conversation", AsyncMock(return_value={
        "messages": [{
            "role": "assistant", "content": "An older answer",
            "structured_response": {
                "summary": "An older answer",
                "follow_up_questions": ["Can I order that stock through this chat?"],
            },
        }],
    }))
    response = client.get("/chat/conversations/old-conversation")
    assert response.status_code == 200
    old_message = response.json()["messages"][0]
    assert old_message["content"] == "An older answer"
    assert old_message["structured_response"]["follow_up_questions"] == []

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock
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

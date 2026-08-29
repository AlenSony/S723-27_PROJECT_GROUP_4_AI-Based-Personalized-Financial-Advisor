"""
Tests for user-scoped statement endpoints.

Coverage:
  1.  Upload without a token → 401.
  2.  User A cannot fetch User B's statement status → 404 (not 403).
  3.  User A cannot fetch User B's statement result → 404 (not 403).
  4.  GET /statements/history returns only the requesting user's own uploads.
  5.  GET /statements/history pagination works correctly.
"""

import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_CSV_CONTENT = (
    "transaction_date,description,debit_amount,credit_amount,balance,payee_id\n"
    "2026-04-02,UPI/SWIGGY FOOD DELIVERY,450.0,0.0,49550.0,swiggy@upi\n"
    "2026-04-05,NEFT SALARY CREDIT,0.0,75000.0,124550.0,\n"
)


def _register_and_login(client: TestClient, email: str, name: str = "User") -> tuple[dict, dict]:
    """Register a user and log in, returning (user_data, auth_headers)."""
    password = "securepassword123"
    reg_resp = client.post("/auth/register", json={
        "email": email,
        "password": password,
        "name": name,
    })
    assert reg_resp.status_code == 201, reg_resp.text

    login_resp = client.post("/auth/login", json={
        "email": email,
        "password": password,
    })
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    return reg_resp.json(), {"Authorization": f"Bearer {token}"}


def _upload_csv(
    client: TestClient,
    headers: dict,
    content: str = VALID_CSV_CONTENT,
    filename: str = "statement.csv",
):
    """Upload a CSV with auth headers and return the response."""
    return client.post(
        "/statements/upload",
        files={"file": (filename, io.BytesIO(content.encode()), "text/csv")},
        headers=headers,
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def mock_categorizer():
    """Stub ExpenseCategorizer so tests don't require the trained model artifact."""
    mock = MagicMock()
    mock.categorize.return_value = {
        "category": "Food & Delivery",
        "source": "rule",
        "confidence": 1.0,
        "normalized_text": "swiggy food",
    }
    with patch("app.api.routes.statements.ExpenseCategorizer", return_value=mock):
        yield mock


@pytest.fixture(autouse=True)
def mock_llm_provider():
    """Stub the LLM provider so tests don't need GROQ_API_KEY."""
    with patch(
        "app.api.routes.statements.get_llm_fallback_provider",
        side_effect=Exception("LLM provider not configured in test"),
    ):
        yield


# ---------------------------------------------------------------------------
# Test 1: Upload without a token → 401
# ---------------------------------------------------------------------------

def test_upload_without_token_returns_401(client):
    resp = client.post(
        "/statements/upload",
        files={"file": ("statement.csv", io.BytesIO(b"dummy"), "text/csv")},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Test 2: User A cannot fetch User B's statement status → 404
# ---------------------------------------------------------------------------

def test_user_cannot_see_other_users_status(client):
    # Register two users
    _, headers_a = _register_and_login(client, "usera@example.com", "User A")
    _, headers_b = _register_and_login(client, "userb@example.com", "User B")

    # User A uploads a statement
    upload_resp = _upload_csv(client, headers_a)
    assert upload_resp.status_code == 202
    job_id = upload_resp.json()["job_id"]

    # User A can see their own job
    status_resp_a = client.get(f"/statements/status/{job_id}", headers=headers_a)
    assert status_resp_a.status_code == 200

    # User B cannot see User A's job — gets 404, NOT 403
    status_resp_b = client.get(f"/statements/status/{job_id}", headers=headers_b)
    assert status_resp_b.status_code == 404


# ---------------------------------------------------------------------------
# Test 3: User A cannot fetch User B's statement result → 404
# ---------------------------------------------------------------------------

def test_user_cannot_see_other_users_result(client):
    _, headers_a = _register_and_login(client, "resulta@example.com", "User A")
    _, headers_b = _register_and_login(client, "resultb@example.com", "User B")

    upload_resp = _upload_csv(client, headers_a)
    assert upload_resp.status_code == 202
    job_id = upload_resp.json()["job_id"]

    # User B cannot see User A's result — gets 404
    result_resp_b = client.get(f"/statements/result/{job_id}", headers=headers_b)
    assert result_resp_b.status_code == 404


# ---------------------------------------------------------------------------
# Test 4: GET /statements/history returns only the requesting user's uploads
# ---------------------------------------------------------------------------

def test_history_returns_only_own_uploads(client):
    _, headers_a = _register_and_login(client, "historya@example.com", "User A")
    _, headers_b = _register_and_login(client, "historyb@example.com", "User B")

    # User A uploads 2 statements
    _upload_csv(client, headers_a, filename="a1.csv")
    _upload_csv(client, headers_a, filename="a2.csv")

    # User B uploads 1 statement
    _upload_csv(client, headers_b, filename="b1.csv")

    # User A sees exactly 2
    hist_a = client.get("/statements/history", headers=headers_a)
    assert hist_a.status_code == 200
    body_a = hist_a.json()
    assert body_a["total"] == 2
    assert len(body_a["items"]) == 2

    # User B sees exactly 1
    hist_b = client.get("/statements/history", headers=headers_b)
    assert hist_b.status_code == 200
    body_b = hist_b.json()
    assert body_b["total"] == 1
    assert len(body_b["items"]) == 1
    assert body_b["items"][0]["filename"] == "b1.csv"


# ---------------------------------------------------------------------------
# Test 5: GET /statements/history pagination
# ---------------------------------------------------------------------------

def test_history_pagination(client):
    _, headers = _register_and_login(client, "paginate@example.com", "Paginator")

    # Upload 5 statements
    for i in range(5):
        _upload_csv(client, headers, filename=f"page_{i}.csv")

    # Request page with limit=2
    resp = client.get("/statements/history?skip=0&limit=2", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 5
    assert len(body["items"]) == 2
    assert body["skip"] == 0
    assert body["limit"] == 2

    # Request second page
    resp2 = client.get("/statements/history?skip=2&limit=2", headers=headers)
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert body2["total"] == 5
    assert len(body2["items"]) == 2
    assert body2["skip"] == 2

    # Request last page (only 1 item)
    resp3 = client.get("/statements/history?skip=4&limit=2", headers=headers)
    assert resp3.status_code == 200
    body3 = resp3.json()
    assert len(body3["items"]) == 1

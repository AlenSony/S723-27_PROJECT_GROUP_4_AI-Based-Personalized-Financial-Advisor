"""
Tests for the Authentication API.

Coverage:
  1.  Registration → 201, response has id/email/name/created_at, NO hashed_password.
  2.  Duplicate email registration → 409 (not a raw DB error).
  3.  Login with correct credentials → 200 + valid JWT; decoded sub == user id.
  4.  Login with wrong password → 401 with generic message.
  5.  Login with non-existent email → 401 with same generic message.
  6.  GET /auth/me without a token → 401.
  7.  GET /auth/me with an expired token → 401 with expiry-specific message.
  8.  GET /auth/me with a valid token → correct UserOut.
  9.  Registration with short password → 422 validation error.
"""

from datetime import timedelta

import pytest

from app.core.security import create_access_token, decode_access_token


# ---------------------------------------------------------------------------
# Test 1: Successful registration returns 201 + correct shape, no password hash
# ---------------------------------------------------------------------------

def test_register_success(client):
    resp = client.post("/auth/register", json={
        "email": "alice@example.com",
        "password": "strongpassword",
        "name": "Alice",
    })
    assert resp.status_code == 201, resp.text
    body = resp.json()

    # Required fields present
    assert "id" in body
    assert body["email"] == "alice@example.com"
    assert body["name"] == "Alice"
    assert "created_at" in body

    # hashed_password must NEVER appear in the response
    assert "hashed_password" not in body
    assert "password" not in body


# ---------------------------------------------------------------------------
# Test 2: Duplicate email → 409 Conflict (not a raw database error)
# ---------------------------------------------------------------------------

def test_register_duplicate_email(client):
    payload = {
        "email": "dup@example.com",
        "password": "strongpassword",
        "name": "First User",
    }
    resp1 = client.post("/auth/register", json=payload)
    assert resp1.status_code == 201

    # Same email again
    resp2 = client.post("/auth/register", json={
        "email": "dup@example.com",
        "password": "anotherpassword",
        "name": "Second User",
    })
    assert resp2.status_code == 409
    assert "already exists" in resp2.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Test 3: Login with correct credentials → valid JWT → correct sub
# ---------------------------------------------------------------------------

def test_login_success(client, registered_user):
    user_data, password = registered_user
    resp = client.post("/auth/login", json={
        "email": user_data["email"],
        "password": password,
    })
    assert resp.status_code == 200
    body = resp.json()

    assert "access_token" in body
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == user_data["email"]

    # Decode the token and verify the subject matches the user id
    payload = decode_access_token(body["access_token"])
    assert payload["sub"] == user_data["id"]


# ---------------------------------------------------------------------------
# Test 4: Login with wrong password → 401 with generic message
# ---------------------------------------------------------------------------

def test_login_wrong_password(client, registered_user):
    user_data, _ = registered_user
    resp = client.post("/auth/login", json={
        "email": user_data["email"],
        "password": "wrongpassword123",
    })
    assert resp.status_code == 401
    detail = resp.json()["detail"].lower()
    # Generic message — does NOT reveal whether the email exists
    assert "invalid email or password" in detail


# ---------------------------------------------------------------------------
# Test 5: Login with non-existent email → 401 with same generic message
# ---------------------------------------------------------------------------

def test_login_nonexistent_email(client):
    resp = client.post("/auth/login", json={
        "email": "nobody@example.com",
        "password": "anypassword123",
    })
    assert resp.status_code == 401
    detail = resp.json()["detail"].lower()
    assert "invalid email or password" in detail


# ---------------------------------------------------------------------------
# Test 6: GET /auth/me without a token → 401
# ---------------------------------------------------------------------------

def test_me_no_token(client):
    resp = client.get("/auth/me")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Test 7: GET /auth/me with expired token → 401 with expiry message
# ---------------------------------------------------------------------------

def test_me_expired_token(client, registered_user):
    user_data, _ = registered_user
    # Create a token that expired 1 hour ago
    expired_token = create_access_token(
        user_id=user_data["id"],
        expires_delta=timedelta(seconds=-3600),
    )
    resp = client.get("/auth/me", headers={
        "Authorization": f"Bearer {expired_token}",
    })
    assert resp.status_code == 401
    detail = resp.json()["detail"].lower()
    assert "expired" in detail


# ---------------------------------------------------------------------------
# Test 8: GET /auth/me with valid token → correct user
# ---------------------------------------------------------------------------

def test_me_valid_token(client, auth_headers, registered_user):
    user_data, _ = registered_user
    resp = client.get("/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == user_data["email"]
    assert body["name"] == user_data["name"]
    assert body["id"] == user_data["id"]
    assert "hashed_password" not in body


# ---------------------------------------------------------------------------
# Test 9: Registration with short password → 422 validation error
# ---------------------------------------------------------------------------

def test_register_short_password(client):
    resp = client.post("/auth/register", json={
        "email": "short@example.com",
        "password": "short",
        "name": "Short Password User",
    })
    assert resp.status_code == 422
    # Error message should mention password length
    body = resp.json()
    detail_text = str(body).lower()
    assert "8 characters" in detail_text or "at least" in detail_text


def test_account_details_update_and_removal(client, registered_user):
    user, password = registered_user
    headers = {"Authorization": f"Bearer {create_access_token(user['id'])}"}
    url = "/auth/me"

    assert client.patch(url, headers=headers, json={"name": "   "}).status_code == 422
    assert client.patch(url, headers=headers, json={"email": "new@example.com"}).status_code == 403
    updated = client.patch(url, headers=headers, json={
        "name": "  Updated Name  ",
        "email": "  NEW@example.com  ",
        "current_password": password,
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Updated Name"
    assert updated.json()["email"] == "new@example.com"
    assert "hashed_password" not in updated.json()
    assert client.post("/auth/login", json={
        "email": "new@example.com", "password": password,
    }).status_code == 200

    assert client.request("DELETE", url, headers=headers, json={
        "current_password": "incorrect",
    }).status_code == 403
    assert client.get(url, headers=headers).status_code == 200
    assert client.request("DELETE", url, headers=headers, json={
        "current_password": password,
    }).status_code == 204
    assert client.get(url, headers=headers).status_code == 401

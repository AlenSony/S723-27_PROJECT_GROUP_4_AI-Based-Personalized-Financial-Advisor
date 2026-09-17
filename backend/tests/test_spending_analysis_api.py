"""
Integration tests for the Spending Analytics API endpoints.

Uses the mongomock-motor autouse fixture from conftest.py — no real
MongoDB server required.  Seeds transactions directly into the mock
database and exercises the API through FastAPI's TestClient.
"""

import pytest
from datetime import datetime, timezone
from bson import ObjectId


# ── Helper: Seed transactions into mock DB ───────────────────────────────────

async def _seed_transactions(db, user_id: ObjectId, transactions: list[dict]):
    """Insert test transactions directly into the mock transactions collection."""
    docs = []
    for i, txn in enumerate(transactions):
        doc = {
            "_id": f"txn_{i:04d}",
            "user_id": user_id,
            "date": txn["date"],
            "description": txn.get("description", f"Test txn {i}"),
            "amount": txn["amount"],
            "is_expense": txn.get("is_expense", True),
            "category": txn.get("category", "Uncategorized"),
            "expense_pattern": txn.get("expense_pattern", "one_off"),
            "source": "rule",
            "confidence": 1.0,
            "payee_id": txn.get("payee_id", ""),
            "normalized_text": "",
            "financial_role": "Discretionary",
            "trust_tier": "full_weight",
            "rules_version": "1.0.0",
            "source_statement_ids": ["test_job_1"],
            "first_seen_at": datetime.now(tz=timezone.utc),
            "last_updated_at": datetime.now(tz=timezone.utc),
        }
        docs.append(doc)

    if docs:
        await db.transactions.insert_many(docs)


def _txn(date_str: str, category: str, amount: float, **kwargs) -> dict:
    """Convenience transaction builder for seeding."""
    return {"date": date_str, "category": category, "amount": amount, **kwargs}


# ═════════════════════════════════════════════════════════════════════════════
# Tests
# ═════════════════════════════════════════════════════════════════════════════

class TestSpendingSummaryEndpoint:
    """Tests for GET /analytics/spending-summary."""

    def test_requires_auth(self, client):
        """Endpoint returns 401 without auth headers."""
        resp = client.get("/analytics/spending-summary")
        assert resp.status_code == 401

    def test_empty_transactions(self, client, auth_headers):
        """User with no transactions gets a valid empty response."""
        resp = client.get(
            "/analytics/spending-summary?month=2026-08",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["categories"] == []
        assert "No transactions" in data["summary"]

    @pytest.mark.anyio
    async def test_with_seeded_transactions(self, client, auth_headers, registered_user, mongo_db):
        """Seeded transactions produce a valid spending analysis."""
        user_data, _ = registered_user
        user_id = ObjectId(user_data["id"])

        # Seed 3 months of history + current month.
        txns = (
            [_txn(f"2026-05-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
            + [_txn(f"2026-06-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
            + [_txn(f"2026-07-{d:02d}", "Food & Delivery", 500) for d in range(1, 6)]
            + [_txn(f"2026-08-{d:02d}", "Food & Delivery", 1000) for d in range(1, 6)]
        )
        await _seed_transactions(mongo_db, user_id, txns)

        resp = client.get(
            "/analytics/spending-summary?month=2026-08",
            headers=auth_headers,
        )
        assert resp.status_code == 200

        data = resp.json()
        assert data["month"] == "2026-08"
        assert len(data["categories"]) >= 1

        food = next(
            (c for c in data["categories"] if c["category"] == "Food & Delivery"),
            None,
        )
        assert food is not None
        assert food["total_spent"] == 5000.0  # 5 × 1000
        assert food["flagged"] is True  # doubled from baseline


class TestBudgetCapEndpoints:
    """Tests for PUT/GET/DELETE /analytics/budget-cap(s)."""

    def test_set_and_get_cap(self, client, auth_headers):
        """Setting a cap and retrieving it works."""
        # Set cap.
        resp = client.put(
            "/analytics/budget-cap",
            json={"category": "Food & Delivery", "amount": 5000},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["category"] == "Food & Delivery"
        assert resp.json()["amount"] == 5000

        # Get caps.
        resp = client.get("/analytics/budget-caps", headers=auth_headers)
        assert resp.status_code == 200
        caps = resp.json()["caps"]
        assert len(caps) == 1
        assert caps[0]["category"] == "Food & Delivery"
        assert caps[0]["amount"] == 5000

    def test_update_existing_cap(self, client, auth_headers):
        """Updating an existing cap overwrites it."""
        client.put(
            "/analytics/budget-cap",
            json={"category": "Food & Delivery", "amount": 5000},
            headers=auth_headers,
        )
        client.put(
            "/analytics/budget-cap",
            json={"category": "Food & Delivery", "amount": 7000},
            headers=auth_headers,
        )

        resp = client.get("/analytics/budget-caps", headers=auth_headers)
        caps = resp.json()["caps"]
        assert len(caps) == 1
        assert caps[0]["amount"] == 7000

    def test_delete_cap(self, client, auth_headers):
        """Deleting a cap removes it."""
        client.put(
            "/analytics/budget-cap",
            json={"category": "Transport", "amount": 3000},
            headers=auth_headers,
        )

        resp = client.request(
            "DELETE",
            "/analytics/budget-cap",
            json={"category": "Transport"},
            headers=auth_headers,
        )
        assert resp.status_code == 200

        resp = client.get("/analytics/budget-caps", headers=auth_headers)
        caps = resp.json()["caps"]
        transport_caps = [c for c in caps if c["category"] == "Transport"]
        assert len(transport_caps) == 0

    def test_delete_nonexistent_cap(self, client, auth_headers):
        """Deleting a non-existent cap returns 404."""
        resp = client.request(
            "DELETE",
            "/analytics/budget-cap",
            json={"category": "NonExistent"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_budget_caps_require_auth(self, client):
        """All budget cap endpoints require authentication."""
        assert client.get("/analytics/budget-caps").status_code == 401
        assert client.put(
            "/analytics/budget-cap",
            json={"category": "Food", "amount": 5000},
        ).status_code == 401


class TestSpendingHistoryEndpoint:
    """Tests for GET /analytics/spending-summary/history."""

    def test_requires_auth(self, client):
        """History endpoint requires authentication."""
        resp = client.get("/analytics/spending-summary/history")
        assert resp.status_code == 401

    def test_empty_history(self, client, auth_headers):
        """User with no cached analyses gets an empty list."""
        resp = client.get(
            "/analytics/spending-summary/history",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["summaries"] == []

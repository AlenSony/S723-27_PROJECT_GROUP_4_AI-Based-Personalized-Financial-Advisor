from datetime import date

from bson import ObjectId
import pytest

from app.db import spending_analysis_repository as cache
from app.db.transactions_repository import upsert_transactions


@pytest.fixture
def anyio_backend():
    return "asyncio"


def txn(day, amount):
    return {"date": day, "amount": amount, "is_expense": True,
            "category": "Food & Delivery", "description": f"Food {day} {amount}", "rules_version": "1.0.0"}


@pytest.mark.anyio
async def test_upload_invalidates_current_totals_and_dependent_historical_baselines(client, auth_headers, registered_user, mongo_db):
    owner = registered_user[0]["id"]
    await upsert_transactions(owner, "initial", [txn(f"2026-{month}-05", 100) for month in ("05", "06", "07")] + [txn("2026-08-05", 800)])
    def food():
        response = client.get("/analytics/spending-summary?month=2026-08", headers=auth_headers)
        assert response.status_code == 200, response.text
        return response.json()["categories"][0]
    assert food()["total_spent"] == 800
    assert food()["baseline_avg"] == 100
    await upsert_transactions(owner, "current-upload", [txn("2026-08-06", 200)])
    assert food()["total_spent"] == 1000
    await upsert_transactions(owner, "historical-upload", [txn("2026-07-06", 900)])
    assert food()["baseline_avg"] == 400


@pytest.mark.anyio
async def test_budget_changes_invalidate_analytics_history_and_dashboard(client, auth_headers, registered_user, mongo_db):
    owner = registered_user[0]["id"]
    await upsert_transactions(owner, "upload", [txn("2026-08-05", 800)])
    def summary():
        response = client.get("/analytics/spending-summary?month=2026-08", headers=auth_headers)
        assert response.status_code == 200, response.text
        return response.json()["categories"][0]
    assert summary()["flagged"] is False
    client.put("/analytics/budget-cap", headers=auth_headers, json={"category": "Food & Delivery", "amount": 500})
    assert summary()["rule_used"] == "budget_cap"
    client.put("/analytics/budget-cap", headers=auth_headers, json={"category": "Food & Delivery", "amount": 2000})
    assert client.get("/analytics/spending-summary/history", headers=auth_headers).json()["summaries"] == []
    # Dashboard must lazily rebuild instead of showing the old overspending flag.
    response = client.get("/api/v1/dashboard/summary?month=2026-08", headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["alerts"]["alerts"] == []
    assert summary()["budget_cap"] == 2000
    assert summary()["flagged"] is False
    deleted = client.request("DELETE", "/analytics/budget-cap", headers=auth_headers, json={"category": "Food & Delivery"})
    assert deleted.status_code == 200
    assert summary()["budget_cap"] is None


@pytest.mark.anyio
async def test_revision_fences_late_writes_and_invalidation_is_user_scoped(mongo_db):
    alice, bob = ObjectId(), ObjectId()
    payload = {"categories": [], "summary": "old"}
    await cache.upsert_spending_analysis(alice, "2026-08", payload)
    await cache.upsert_spending_analysis(bob, "2026-08", payload)
    revision = await cache.get_spending_analysis_revision(alice)
    await cache.invalidate_spending_analysis(alice)
    await cache.upsert_spending_analysis(alice, "2026-08", payload, data_revision=revision)
    assert await cache.get_spending_analysis(alice, "2026-08") is None
    assert await cache.get_spending_analysis_history(alice) == []
    assert await cache.get_spending_analysis(bob, "2026-08") is not None
    # Even a stale writer that slips past its pre-check remains invisible.
    await mongo_db.spending_analysis.insert_one({"user_id": alice, "month": "2026-08", "data_revision": revision,
        "cache_version": cache.SPENDING_CACHE_VERSION, "calendar_month": date.today().strftime("%Y-%m")})
    assert await cache.get_spending_analysis(alice, "2026-08") is None


@pytest.mark.anyio
async def test_cache_hit_and_calendar_or_format_changes(mongo_db, monkeypatch):
    from app.services import spending_analysis_service as service
    owner = str(ObjectId())
    await upsert_transactions(owner, "upload", [txn("2026-08-05", 800)])
    first = await service.get_or_compute_spending_analysis(owner, "2026-08")
    def forbidden(*args, **kwargs):
        pytest.fail("Unchanged analysis should use its valid cache")
    monkeypatch.setattr(service, "analyze_spending", forbidden)
    assert (await service.get_or_compute_spending_analysis(owner, "2026-08"))["categories"] == first["categories"]
    class NextMonth(date):
        @classmethod
        def today(cls):
            return cls(2099, 1, 1)
    monkeypatch.setattr(cache, "date", NextMonth)
    assert await cache.get_spending_analysis(owner, "2026-08") is None
    await cache.upsert_spending_analysis(owner, "2026-08", first, calendar_month="2026-11")
    assert await cache.get_spending_analysis(owner, "2026-08") is None


@pytest.mark.anyio
async def test_inflight_analysis_cannot_repopulate_cache_after_upload(mongo_db, monkeypatch):
    from app.services import spending_analysis_service as service
    owner = str(ObjectId())
    await upsert_transactions(owner, "first", [txn("2026-08-05", 800)])
    original_caps = service.get_user_budget_caps
    changed = False
    async def mutate_after_transaction_read(user_id):
        nonlocal changed
        if not changed:
            changed = True
            await upsert_transactions(owner, "concurrent-upload", [txn("2026-08-06", 200)])
        return await original_caps(user_id)
    monkeypatch.setattr(service, "get_user_budget_caps", mutate_after_transaction_read)
    await service.get_or_compute_spending_analysis(owner, "2026-08")
    assert await cache.get_spending_analysis(owner, "2026-08") is None
    fresh = await service.get_or_compute_spending_analysis(owner, "2026-08")
    assert fresh["categories"][0]["total_spent"] == 1000


@pytest.mark.anyio
async def test_legacy_cache_and_failed_bulk_write_are_invalidated(mongo_db, monkeypatch):
    owner = ObjectId()
    await mongo_db.spending_analysis.insert_one({"user_id": owner, "month": "2026-08", "categories": []})
    assert await cache.get_spending_analysis(owner, "2026-08") is None
    await cache.upsert_spending_analysis(owner, "2026-08", {"categories": []})
    async def failed_write(*args, **kwargs):
        raise RuntimeError("Unordered write may have partially completed")
    monkeypatch.setattr(type(mongo_db.transactions), "bulk_write", failed_write)
    with pytest.raises(RuntimeError, match="partially"):
        await upsert_transactions(owner, "failed", [txn("2026-08-05", 100)])
    assert await cache.get_spending_analysis(owner, "2026-08") is None

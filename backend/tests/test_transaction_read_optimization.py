import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from bson import ObjectId

from app.db import transactions_repository as repository
from app.db.transaction_read_scope import transaction_read_scope


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_scoped_reads_share_inflight_query_and_keep_results_independent(monkeypatch):
    uid = ObjectId()
    load = AsyncMock(return_value=[{"amount": 25}])
    monkeypatch.setattr(repository, "_load_user_transactions", load)
    with transaction_read_scope():
        first, second = await asyncio.gather(repository.get_user_transactions(uid), repository.get_user_transactions(str(uid)))
        first[0]["amount"] = 99
        assert second == [{"amount": 25}]
        assert await repository.get_user_transactions(uid) == second
        assert load.await_count == 1
        await repository.get_user_transactions(ObjectId())
        assert load.await_count == 2
    await repository.get_user_transactions(uid)
    assert load.await_count == 3


@pytest.mark.anyio
async def test_separate_requests_get_fresh_data_even_for_same_user(mongo_db):
    uid = ObjectId()

    async def request():
        with transaction_read_scope():
            return await repository.get_user_transactions(uid)

    assert await request() == []
    await mongo_db.transactions.insert_one({"_id": "new", "user_id": uid, "date": "2026-10-01"})
    first, second = await asyncio.gather(request(), request())
    assert first[0]["transaction_id"] == second[0]["transaction_id"] == "new"


@pytest.mark.anyio
async def test_failed_read_can_retry_and_scope_is_reset_on_exception(monkeypatch):
    uid = ObjectId()
    load = AsyncMock(side_effect=[RuntimeError("temporary"), [], []])
    monkeypatch.setattr(repository, "_load_user_transactions", load)
    with pytest.raises(ValueError), transaction_read_scope():
        with pytest.raises(RuntimeError):
            await repository.get_user_transactions(uid)
        assert await repository.get_user_transactions(uid) == []
        raise ValueError("exit request")
    assert await repository.get_user_transactions(uid) == []
    assert load.await_count == 3


@pytest.mark.anyio
async def test_dashboard_cache_miss_and_hit_each_read_history_once(monkeypatch, mongo_db):
    from app.api.routes.dashboard import get_dashboard_summary
    from app.models.user import UserOut

    uid = ObjectId()
    await mongo_db.transactions.insert_one({"_id": "expense", "user_id": uid, "date": "2026-10-03", "amount": 25, "is_expense": True, "category": "Food"})
    user = UserOut(id=str(uid), email="test@example.com", name="Test", created_at=datetime.now(timezone.utc))
    load = AsyncMock(wraps=repository._load_user_transactions)
    monkeypatch.setattr(repository, "_load_user_transactions", load)
    for expected in (1, 2):
        response = await get_dashboard_summary("2026-10", user)
        assert response.month == "2026-10"
        assert load.await_count == expected


@pytest.mark.anyio
async def test_dashboard_does_not_publish_snapshot_invalidated_during_load(monkeypatch):
    from app.api.routes.dashboard import get_dashboard_summary
    from app.db.spending_analysis_repository import invalidate_spending_analysis, get_spending_analysis
    from app.models.user import UserOut

    uid = str(ObjectId())

    async def racing_load(user_id):
        await invalidate_spending_analysis(uid)
        return [{"date": "2026-10-03", "amount": 25, "is_expense": True, "category": "Food"}]

    monkeypatch.setattr(repository, "_load_user_transactions", racing_load)
    user = UserOut(id=uid, email="test@example.com", name="Test", created_at=datetime.now(timezone.utc))
    await get_dashboard_summary("2026-10", user)
    assert await get_spending_analysis(uid, "2026-10") is None


@pytest.mark.anyio
async def test_cashflow_query_is_month_bounded_and_owner_scoped(mongo_db, monkeypatch):
    uid = ObjectId()
    await mongo_db.transactions.insert_many([
        {"_id": str(i), "user_id": owner, "date": day}
        for i, (owner, day) in enumerate([(uid, "2025-12-01"), (uid, "2025-12-31"), (uid, "2026-01-01"), (ObjectId(), "2025-12-20")])
    ])
    # Inspect the actual database filter, not an in-memory output filter.
    original = type(mongo_db.transactions).find
    filters = []

    def find(collection, query, *args, **kwargs):
        filters.append(query)
        return original(collection, query, *args, **kwargs)

    monkeypatch.setattr(type(mongo_db.transactions), "find", find)
    result = await repository.get_month_transactions(str(uid), "2025-12")
    assert [t["transaction_id"] for t in result] == ["0", "1"]
    assert filters == [{"user_id": uid, "date": {"$gte": "2025-12-01", "$lt": "2026-01-01"}}]


def test_partitioned_month_aggregation_preserves_refunds_and_pattern_exclusions():
    from app.ml.spending_analyzer import aggregate_monthly, group_transactions_by_month

    txns = [
        {"date": "2026-09-01", "amount": 50, "is_expense": True, "category": "Food"},
        {"date": "2026-09-02", "amount": 10, "is_expense": False, "category": "Food"},
        {"date": "2026-10-03", "amount": 100, "category": "Shopping", "expense_pattern": "one_off"},
        {"date": None, "amount": 1000},
    ]
    by_month = group_transactions_by_month(txns)
    assert set(by_month) == {"2026-09", "2026-10"}
    for month in by_month:
        assert aggregate_monthly(by_month[month], month) == aggregate_monthly(txns, month)

from copy import deepcopy

from bson import ObjectId
import pytest

from app.db.transaction_identity_migration import migrate_transaction_ids
from app.db.transactions_repository import upsert_transactions, get_user_transactions
from app.ml.transaction_id import assign_transaction_ids


@pytest.fixture
def anyio_backend():
    return "asyncio"


def legacy_record(owner):
    return {
        "_id": "legacy-hash", "user_id": owner, "date": "2026-05-15",
        "amount": 100.0, "is_expense": True, "payee_id": "merchant",
        "description": "Merchant", "normalized_text": "merchant",
        "category": "Shopping", "rules_version": "1.0.0",
        "source_statement_ids": ["old-job"], "first_seen_at": "original-time",
    }


@pytest.mark.anyio
async def test_dry_run_does_not_change_records(mongo_db):
    original = legacy_record(ObjectId())
    await mongo_db.transactions.insert_one(deepcopy(original))
    assert await migrate_transaction_ids(mongo_db) == {
        "legacy_count": 1, "migrated_count": 0, "apply": False,
    }
    assert await mongo_db.transactions.find_one({"_id": original["_id"]}) == original


@pytest.mark.anyio
async def test_migration_preserves_metadata_and_reupload_deduplicates(mongo_db):
    owner = ObjectId()
    original = legacy_record(owner)
    await mongo_db.transactions.insert_one(deepcopy(original))
    assert (await migrate_transaction_ids(mongo_db, apply=True))["migrated_count"] == 1
    assert (await migrate_transaction_ids(mongo_db, apply=True))["migrated_count"] == 0
    incoming = {k: v for k, v in original.items() if k not in {"_id", "user_id"}}
    assert await upsert_transactions(owner, "new-job", [incoming]) == {"new_count": 0, "duplicate_count": 1}
    docs = await get_user_transactions(owner)
    assert len(docs) == 1
    assert docs[0]["identity_version"] == 2
    assert docs[0]["first_seen_at"] == "original-time"
    assert set(docs[0]["source_statement_ids"]) == {"old-job", "new-job"}


@pytest.mark.anyio
async def test_interrupted_insert_before_delete_can_be_rerun(mongo_db):
    owner = ObjectId()
    original = legacy_record(owner)
    await mongo_db.transactions.insert_one(deepcopy(original))
    await upsert_transactions(owner, "new-job", [dict(original)])
    await migrate_transaction_ids(mongo_db, apply=True)
    docs = await get_user_transactions(owner)
    assert len(docs) == 1
    assert set(docs[0]["source_statement_ids"]) == {"old-job", "new-job"}


@pytest.mark.anyio
async def test_preflight_refuses_conflicting_owner_without_deleting_legacy(mongo_db):
    owner = ObjectId()
    original = legacy_record(owner)
    await mongo_db.transactions.insert_one(deepcopy(original))
    target = assign_transaction_ids([dict(original)], str(owner))[0]["transaction_id"]
    await mongo_db.transactions.insert_one({"_id": target, "user_id": ObjectId(), "identity_version": 2})
    with pytest.raises(ValueError, match="different owner"):
        await migrate_transaction_ids(mongo_db, apply=True)
    assert await mongo_db.transactions.find_one({"_id": original["_id"]}) == original

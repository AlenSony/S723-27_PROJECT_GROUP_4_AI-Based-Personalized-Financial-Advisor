"""Regression coverage for tenant isolation and statement deduplication."""

from copy import deepcopy

from bson import ObjectId
import pytest

from app.db.transactions_repository import (
    get_transactions_by_job_id, get_user_transactions, upsert_transactions,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def transaction(**changes):
    return {
        "date": "2026-05-15", "amount": 100.0, "is_expense": True,
        "payee_id": "merchant", "normalized_text": "merchant reference123",
        "description": "Merchant Reference123", "category": "Shopping",
        "source": "rule", "confidence": 1.0, "rules_version": "1.0.0",
        **changes,
    }


@pytest.mark.anyio
async def test_matching_transactions_belong_to_separate_users(mongo_db):
    alice, bob = ObjectId(), ObjectId()
    # Even a deliberately forged incoming ID must not select Alice's record.
    incoming = transaction()
    await upsert_transactions(alice, "alice-job", [incoming])
    bob_txn = transaction(transaction_id=incoming["transaction_id"], user_id=alice)
    assert await upsert_transactions(str(bob), "bob-job", [bob_txn]) == {
        "new_count": 1, "duplicate_count": 0,
    }
    alice_docs = await get_user_transactions(alice)
    bob_docs = await get_user_transactions(bob)
    assert len(alice_docs) == len(bob_docs) == 1
    assert alice_docs[0]["transaction_id"] != bob_docs[0]["transaction_id"]
    assert alice_docs[0]["source_statement_ids"] == ["alice-job"]
    assert bob_docs[0]["source_statement_ids"] == ["bob-job"]
    assert await get_transactions_by_job_id(bob, "alice-job") == []


@pytest.mark.anyio
async def test_overlapping_reuploads_preserve_both_identical_payments(mongo_db):
    owner = ObjectId()
    rows = [transaction(), transaction()]
    assert (await upsert_transactions(owner, "first", deepcopy(rows)))["new_count"] == 2
    for job in ["overlap", "overlap"]:
        assert await upsert_transactions(owner, job, deepcopy(rows)) == {
            "new_count": 0, "duplicate_count": 2,
        }
    docs = await get_user_transactions(owner)
    assert len(docs) == 2
    assert sum(t["amount"] for t in docs) == 200
    assert all(set(t["source_statement_ids"]) == {"first", "overlap"} for t in docs)


@pytest.mark.anyio
async def test_direction_account_and_reference_survive_storage(mongo_db):
    owner = ObjectId()
    rows = [transaction(), transaction(is_expense=False), transaction(account_id="account-b"),
            transaction(normalized_text="merchant reference456")]
    assert (await upsert_transactions(owner, "first", rows))["new_count"] == 4
    assert len(await get_user_transactions(owner)) == 4


@pytest.mark.anyio
async def test_legacy_record_cannot_be_claimed_by_another_user(mongo_db):
    alice, bob = ObjectId(), ObjectId()
    await mongo_db.transactions.insert_one({
        "_id": "legacy-id", "user_id": alice, **transaction(),
        "source_statement_ids": ["legacy-job"],
    })
    await upsert_transactions(bob, "new-job", [transaction(transaction_id="legacy-id")])
    legacy = await mongo_db.transactions.find_one({"_id": "legacy-id"})
    assert legacy["user_id"] == alice
    assert legacy["source_statement_ids"] == ["legacy-job"]


@pytest.mark.anyio
async def test_account_alias_and_narration_are_stored_as_literals(mongo_db):
    owner = ObjectId()
    row = transaction(account_id="$savings", description="$payment", normalized_text="$payment")
    await upsert_transactions(owner, "job", [row])
    doc = (await get_user_transactions(owner))[0]
    assert doc["account_id"] == "$savings"
    assert doc["description"] == doc["normalized_text"] == "$payment"

"""Offline migration of surviving legacy records to owner-scoped v2 IDs."""

from bson import ObjectId

from app.ml.transaction_id import assign_transaction_ids
from app.db.spending_analysis_repository import invalidate_spending_analysis


async def migrate_transaction_ids(db, *, apply: bool = False) -> dict:
    """Plan by default; apply only during maintenance with a database backup.

    Preflight all records before writing. Insert/merge the new record before
    removing the legacy one, making an interrupted run safe to rerun. This is
    not an online migration: writes and analytics must be stopped throughout.
    """
    legacy = await db.transactions.find({"identity_version": {"$ne": 2}}).to_list(length=None)
    plan = []
    for doc in legacy:
        owner = ObjectId(str(doc["user_id"]))
        new_doc = dict(doc)
        new_doc.pop("_id")
        assign_transaction_ids([new_doc], str(owner))
        new_id = new_doc.pop("transaction_id")
        if new_id == doc["_id"]:
            raise ValueError("A v2 ID is missing its identity_version; repair metadata before migration")
        new_doc["user_id"] = owner
        existing = await db.transactions.find_one({"_id": new_id})
        if existing is not None and existing.get("user_id") != owner:
            raise ValueError("Target ID has a different owner; migration stopped before writing")
        plan.append((doc, new_id, new_doc))

    if apply:
        for owner in {new_doc["user_id"] for _, _, new_doc in plan}:
            await invalidate_spending_analysis(owner, database=db)
        for old_doc, new_id, new_doc in plan:
            sources = new_doc.pop("source_statement_ids", [])
            await db.transactions.update_one(
                {"_id": new_id, "user_id": new_doc["user_id"]},
                {
                    "$setOnInsert": new_doc,
                    "$addToSet": {"source_statement_ids": {"$each": sources}},
                },
                upsert=True,
            )
            await db.transactions.delete_one({"_id": old_doc["_id"], "user_id": old_doc["user_id"]})

    return {"legacy_count": len(plan), "migrated_count": len(plan) if apply else 0, "apply": apply}

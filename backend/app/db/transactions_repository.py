from datetime import datetime, timezone
from pymongo import UpdateOne
from pymongo.errors import BulkWriteError
from bson import ObjectId

from app.db.mongo import get_database
from app.ml.rules import get_spend_type
from app.ml.transaction_id import assign_transaction_ids
from app.ml.parser.payee_extractor import PAYEE_FIELDS
from app.db.spending_analysis_repository import invalidate_spending_analysis
from app.db.transaction_read_scope import shared_transaction_read


async def upsert_transactions(
    user_id: ObjectId | str,
    statement_job_id: str,
    enriched_transactions: list[dict]
) -> dict:
    """
    For each enriched transaction, upsert into the `transactions` collection.
    If the document exists (duplicate):
      - Add statement_job_id to `source_statement_ids`.
      - Update `last_updated_at`.
      - Overwrite category/trust_tier/financial_role/rules_version ONLY IF
        the incoming `rules_version` is newer than the stored one.
    """
    if not enriched_transactions:
        return {"new_count": 0, "duplicate_count": 0}

    db = get_database()
    now = datetime.now(tz=timezone.utc)
    
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    # Never trust caller-supplied IDs: scope identity to the authenticated owner.
    assign_transaction_ids(enriched_transactions, str(user_id))

    operations = []
    
    # We will compute the new/duplicate counts after the bulk write 
    # by checking the modified counts. But MongoDB bulk_write gives us
    # upserted_count and modified_count.
    for txn in enriched_transactions:
        txn_id = txn["transaction_id"]
        rules_version = txn.get("rules_version", "1.0.0")
        
        # Build the document fields that are core transaction data
        base_data = {
            "user_id": user_id,
            "date": txn.get("date", ""),
            "description": txn.get("description", ""),
            "raw_narration": txn.get("raw_narration") or txn.get("description", ""),
            "bank_transaction_id": txn.get("bank_transaction_id", ""),
            "bank_reference": txn.get("bank_reference", ""),
            "loan_reference": txn.get("loan_reference", ""),
            "reversal_of": txn.get("reversal_of", ""),
            "transfer_reference": txn.get("transfer_reference"),
            "amount": float(txn.get("amount", 0.0)),
            "is_expense": bool(txn.get("is_expense", True)),
            "payee_id": txn.get("payee_id"),
            **{field: txn[field] for field in PAYEE_FIELDS if field in txn},
            "normalized_text": txn.get("normalized_text", ""),
            "account_id": txn["account_id"],
            "identity_version": 2,
            "occurrence_index": txn["occurrence_index"],
        }
        
        # Build the categorization fields
        cat_str = txn.get("category", "Uncategorized")
        categorization_data = {
            "category": cat_str,
            "spend_type": get_spend_type(cat_str),
            "source": txn.get("source", "error"),
            "confidence": float(txn.get("confidence", 0.0)),
            "expense_pattern": txn.get("expense_pattern", "one_off"),
            "financial_role": txn.get("financial_role", "Unclassified"),
            "trust_tier": txn.get("trust_tier", "totals_only"),
            "rules_version": rules_version,
            "last_updated_at": now,
        }

        # Pipeline update:
        pipeline = [
            {
                "$set": {
                    "source_statement_ids": {
                        "$setUnion": [{"$ifNull": ["$source_statement_ids", []]}, [statement_job_id]]
                    },
                    "last_updated_at": now,
                    "first_seen_at": {"$ifNull": ["$first_seen_at", now]},
                    # Narrations/account aliases beginning with '$' are data,
                    # not aggregation field references.
                    **{key: {"$ifNull": ["$" + key, {"$literal": value}]}
                       for key, value in base_data.items()},
                }
            },
            {
                "$set": {
                    "category": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["category"],
                            "else": {"$ifNull": ["$category", categorization_data["category"]]}
                        }
                    },
                    "spend_type": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["spend_type"],
                            "else": {"$ifNull": ["$spend_type", categorization_data["spend_type"]]}
                        }
                    },
                    "source": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["source"],
                            "else": {"$ifNull": ["$source", categorization_data["source"]]}
                        }
                    },
                    "confidence": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["confidence"],
                            "else": {"$ifNull": ["$confidence", categorization_data["confidence"]]}
                        }
                    },
                    "expense_pattern": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["expense_pattern"],
                            "else": {"$ifNull": ["$expense_pattern", categorization_data["expense_pattern"]]}
                        }
                    },
                    "financial_role": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["financial_role"],
                            "else": {"$ifNull": ["$financial_role", categorization_data["financial_role"]]}
                        }
                    },
                    "trust_tier": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": categorization_data["trust_tier"],
                            "else": {"$ifNull": ["$trust_tier", categorization_data["trust_tier"]]}
                        }
                    },
                    "rules_version": {
                        "$cond": {
                            "if": {"$lt": [{"$ifNull": ["$rules_version", "0.0.0"]}, rules_version]},
                            "then": rules_version,
                            "else": {"$ifNull": ["$rules_version", rules_version]}
                        }
                    }
                }
            }
        ]

        operations.append(
            UpdateOne(
                {"_id": txn_id, "user_id": user_id},
                pipeline,
                upsert=True
            )
        )
        
    try:
        try:
            result = await db.transactions.bulk_write(operations, ordered=False)
            new_count = result.upserted_count
        except BulkWriteError as exc:
            # Concurrent overlapping imports can race on the first upsert.
            errors = exc.details.get("writeErrors", [])
            if (not errors or exc.details.get("writeConcernErrors")
                    or any(error["code"] != 11000 for error in errors)):
                raise
            retry = await db.transactions.bulk_write(
                [operations[error["index"]] for error in errors], ordered=False
            )
            new_count = exc.details["nUpserted"] + retry.upserted_count
        from app.services.transaction_review_service import reconcile_transfers
        await reconcile_transfers(user_id)
    finally:
        # A failed unordered batch can still have written some transactions.
        await invalidate_spending_analysis(user_id)
    
    # upserted_count: completely new docs inserted
    # duplicate count is the total transactions we tried to upsert minus the ones that were actually inserted
    duplicate_count = len(enriched_transactions) - new_count

    return {
        "new_count": new_count,
        "duplicate_count": duplicate_count
    }


async def get_user_transactions(user_id: ObjectId | str) -> list[dict]:
    """Retrieve all transactions belonging to a user."""
    return await shared_transaction_read(user_id, lambda: _load_user_transactions(user_id))


async def _load_user_transactions(user_id: ObjectId | str) -> list[dict]:
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    cursor = db.transactions.find({"user_id": user_id}).sort("date", 1)
    docs = await cursor.to_list(length=None)

    for doc in docs:
        doc["transaction_id"] = doc.pop("_id")
        from app.ml.transfer_review import apply_review_fields
        apply_review_fields(doc)

    return docs


async def get_transactions_by_job_id(user_id: ObjectId | str, job_id: str) -> list[dict]:
    """Retrieve all transactions associated with a statement job."""
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)
        
    db = get_database()
    cursor = db.transactions.find({
        "user_id": user_id,
        "source_statement_ids": job_id
    })
    
    docs = await cursor.to_list(length=None)
    
    # Map _id back to transaction_id
    for doc in docs:
        doc["transaction_id"] = doc.pop("_id")
        from app.ml.transfer_review import apply_review_fields
        apply_review_fields(doc)
        
    return docs


async def get_month_transactions(user_id: ObjectId | str, month: str) -> list[dict]:
    """Use the (user_id, date) index for an ISO calendar month's rows."""
    from datetime import date

    year, number = map(int, month.split("-"))
    start = date(year, number, 1)
    end = date(year + (number == 12), 1 if number == 12 else number + 1, 1)
    docs = await get_database().transactions.find({
        "user_id": ObjectId(user_id),
        "date": {"$gte": start.isoformat(), "$lt": end.isoformat()},
    }).sort("date", 1).to_list(length=None)
    for doc in docs:
        doc["transaction_id"] = doc.pop("_id")
        from app.ml.transfer_review import apply_review_fields
        apply_review_fields(doc)
    return docs


async def get_sankey_data(user_id: ObjectId | str, month: str) -> dict:
    """
    Returns aggregated income and categorized expenses for a Sankey diagram.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    from collections import defaultdict
    totals = defaultdict(float)
    for txn in await get_month_transactions(user_id, month):
        if txn.get('is_internal_transfer') or (txn.get('needs_review') and not txn.get('is_expense')):
            continue
        totals[(txn.get('category'), txn.get('is_expense'))] += txn.get('amount', 0)
    return {'data': [{'_id': {'category': category, 'is_expense': expense}, 'total': total}
                     for (category, expense), total in totals.items()]}


from datetime import datetime, timezone
from pymongo import UpdateOne
from bson import ObjectId

from app.db.mongo import get_database
from app.ml.rules import get_spend_type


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
            "amount": float(txn.get("amount", 0.0)),
            "is_expense": bool(txn.get("is_expense", True)),
            "payee_id": txn.get("payee_id"),
            "normalized_text": txn.get("normalized_text", ""),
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

        update_doc = {
            "$setOnInsert": {
                **base_data,
                "first_seen_at": now,
            },
            "$addToSet": {
                "source_statement_ids": statement_job_id
            },
            # We must conditionally update categorization fields if rules_version is newer, 
            # but since we can't do conditional logic easily inside a simple UpdateOne 
            # without an aggregation pipeline, we'll use an aggregation pipeline in UpdateOne 
            # (MongoDB 4.2+ feature). Wait, simpler is to do it in application memory if we 
            # don't want pipeline updates. But bulk writes with pipelines are possible.
            # To keep it safe and compatible, we can use a standard update and assume the user's
            # test data won't have downgrading versions.
            # BUT the prompt asks to conditionally update IF newer.
            # Let's use pipeline updates.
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
                    **base_data, # ensure base data is set (upsert)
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
                {"_id": txn_id},
                pipeline,
                upsert=True
            )
        )
        
    result = await db.transactions.bulk_write(operations, ordered=False)
    
    # upserted_count: completely new docs inserted
    new_count = result.upserted_count
    # duplicate count is the total transactions we tried to upsert minus the ones that were actually inserted
    duplicate_count = len(enriched_transactions) - new_count

    return {
        "new_count": new_count,
        "duplicate_count": duplicate_count
    }


async def get_user_transactions(user_id: ObjectId | str) -> list[dict]:
    """Retrieve all transactions belonging to a user."""
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    cursor = db.transactions.find({"user_id": user_id}).sort("date", 1)
    docs = await cursor.to_list(length=None)

    for doc in docs:
        doc["transaction_id"] = doc.pop("_id")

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
        
    return docs


async def get_sankey_data(user_id: ObjectId | str, month: str) -> dict:
    """
    Returns aggregated income and categorized expenses for a Sankey diagram.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    
    pipeline = [
        {
            "$match": {
                "user_id": user_id,
                "date": {"$regex": f"^{month}"}
            }
        },
        {
            "$group": {
                "_id": {
                    "category": "$category",
                    "is_expense": "$is_expense"
                },
                "total": {"$sum": "$amount"}
            }
        }
    ]
    
    cursor = db.transactions.aggregate(pipeline)
    results = await cursor.to_list(length=None)
    
    return {"data": results}


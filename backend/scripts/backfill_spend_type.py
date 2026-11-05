import asyncio
import os
from motor.motor_asyncio import AsyncIOMotorClient
from app.ml.rules import RULES, _CATEGORY_TO_SPEND_TYPE, _CATEGORY_TO_ROLE, get_spend_type

async def run_backfill():
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGODB_DB_NAME", "financial_advisor")
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    # 1. Populate the categories collection
    print("Populating 'categories' collection...")
    for cat_name, spend_type in _CATEGORY_TO_SPEND_TYPE.items():
        role = _CATEGORY_TO_ROLE.get(cat_name, "Unclassified")
        await db.categories.update_one(
            {"_id": cat_name},
            {"$set": {
                "name": cat_name,
                "spend_type": spend_type,
                "financial_role": role
            }},
            upsert=True
        )
    print("Populated categories.")

    # 2. Backfill existing transactions
    print("Backfilling transactions...")
    cursor = db.transactions.find({"spend_type": {"$exists": False}})
    
    # We can do this in bulk
    from pymongo import UpdateOne
    operations = []
    
    async for txn in cursor:
        cat = txn.get("category", "Uncategorized")
        spend_type = get_spend_type(cat)
        operations.append(
            UpdateOne(
                {"_id": txn["_id"]},
                {"$set": {"spend_type": spend_type}}
            )
        )
    
    if operations:
        result = await db.transactions.bulk_write(operations, ordered=False)
        print(f"Updated {result.modified_count} transactions.")
    else:
        print("No transactions to update.")

    print("Backfill complete.")
    client.close()

if __name__ == "__main__":
    asyncio.run(run_backfill())

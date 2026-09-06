from datetime import datetime, timezone
from pymongo import UpdateOne
from bson import ObjectId

from app.db.mongo import get_database
from app.ml.financial_planning import classify_transfer_payees


async def recompute_payee_profiles(user_id: ObjectId | str) -> None:
    """
    Recomputes and upserts the user_payee_profiles for all Transfer-category transactions.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    # 1. Fetch all Transfer transactions for the user
    cursor = db.transactions.find({
        "user_id": user_id,
        "category": "Transfer"
    })
    
    transactions = await cursor.to_list(length=None)
    
    if not transactions:
        return

    # 2. Run the classification logic
    # classify_transfer_payees uses payee_id, amount, is_expense to determine the label.
    # We also want to compute occurrence_count, avg_amount, credit_ratio for the profile.
    # The existing function returns {payee_id: label}.
    # We'll compute the stats manually to store them, while using classify_transfer_payees for the label.
    
    labels = classify_transfer_payees(transactions)
    
    payee_stats = {}
    for txn in transactions:
        pid = txn.get("payee_id")
        if not pid:
            continue
            
        if pid not in payee_stats:
            payee_stats[pid] = {
                "count": 0,
                "total_amount": 0.0,
                "credit_count": 0
            }
            
        payee_stats[pid]["count"] += 1
        payee_stats[pid]["total_amount"] += abs(txn.get("amount", 0.0))
        if not txn.get("is_expense", True):
            payee_stats[pid]["credit_count"] += 1
            
    # 3. Upsert into user_payee_profiles
    operations = []
    for pid, stats in payee_stats.items():
        count = stats["count"]
        avg_amount = stats["total_amount"] / count if count > 0 else 0.0
        credit_ratio = stats["credit_count"] / count if count > 0 else 0.0
        label = labels.get(pid, "Social/Discretionary (Transfer)")
        
        # Calculate a pseudo confidence based on how established it is (for display/downstream)
        # e.g., if it has > 3 occurrences, confidence is 1.0, otherwise lower.
        confidence = 1.0 if count >= 3 else 0.5
        
        operations.append(
            UpdateOne(
                {"user_id": user_id, "payee_id": pid},
                {"$set": {
                    "label": label,
                    "occurrence_count": count,
                    "avg_amount": avg_amount,
                    "credit_ratio": credit_ratio,
                    "confidence": confidence,
                    "last_updated_at": now
                }},
                upsert=True
            )
        )
        
    if operations:
        await db.user_payee_profiles.bulk_write(operations, ordered=False)


async def get_payee_profiles(user_id: ObjectId | str) -> list[dict]:
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)
        
    db = get_database()
    cursor = db.user_payee_profiles.find({"user_id": user_id})
    return await cursor.to_list(length=None)

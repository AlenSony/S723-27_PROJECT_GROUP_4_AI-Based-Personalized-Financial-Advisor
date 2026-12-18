from datetime import datetime, timezone
from pymongo import UpdateOne
from bson import ObjectId

from app.db.mongo import get_database
from app.ml.financial_planning import LOAN_SUMMARY_FIELDS, classify_transfer_payees, compute_monthly_summary


async def recompute_monthly_summaries(user_id: ObjectId | str, affected_months: set[str]) -> None:
    """
    Recomputes and upserts monthly summaries for the specific affected months.
    """
    if not affected_months:
        return

    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    # 1. Determine global min and max dates to correctly flag partial months
    min_txn = await db.transactions.find_one(
        {"user_id": user_id, "date": {"$ne": ""}},
        sort=[("date", 1)]
    )
    max_txn = await db.transactions.find_one(
        {"user_id": user_id, "date": {"$ne": ""}},
        sort=[("date", -1)]
    )

    global_min_month = min_txn["date"][:7] if min_txn and len(min_txn["date"]) >= 7 else None
    global_max_month = max_txn["date"][:7] if max_txn and len(max_txn["date"]) >= 7 else None

    # We also might need to re-check all existing monthly_summaries to update their partial flag
    # if the global min/max changed. But the prompt specifically said:
    # "re-evaluate this flag for any previously-partial month that might now be complete"
    # To do this safely, we will just fetch all existing partial months from DB and add them to affected_months
    # so they are re-evaluated if they might have changed.
    existing_partial = await db.monthly_summaries.find(
        {"user_id": user_id, "is_partial_month": True},
        {"month": 1}
    ).to_list(length=None)
    
    for partial_doc in existing_partial:
        affected_months.add(partial_doc["month"])

    # 2. Pre-compute transfer payee labels from ALL user transactions so
    #    cross-month recurring payees are correctly classified even when
    #    recomputing a single month's summary.
    from app.db.transactions_repository import get_user_transactions
    all_txns = await get_user_transactions(user_id)
    # A counterpart arriving in a later upload can change an earlier month.
    affected_months.update(t['date'][:7] for t in all_txns if isinstance(t.get('date'), str) and len(t['date']) >= 7)
    all_transfer_txns = [t for t in all_txns if t.get("category") == "Transfer"]
    transfer_labels = classify_transfer_payees(all_transfer_txns)

    operations = []
    for month in affected_months:
        # Filter to just this month's transactions from the pre-fetched list.
        month_txns = [
            t for t in all_txns
            if isinstance(t.get("date", ""), str)
            and len(t["date"]) >= 7
            and t["date"][:7] == month
        ]
        
        # If a month somehow lost all transactions, we delete its summary
        if not month_txns:
            await db.monthly_summaries.delete_one({"user_id": user_id, "month": month})
            continue

        # run compute_monthly_summary which expects a list of dicts.
        # it returns a list of dictionaries with month aggregates. 
        # Since we just pass one month's txns, it returns a 1-item list.
        # Pass pre-computed transfer labels so classification uses the
        # full history, not just this month's data.
        summary_res = compute_monthly_summary(
            month_txns,
            transfer_payee_labels=transfer_labels,
        )
        if not summary_res:
            continue
            
        summary_doc = summary_res[0]
        
        # Manually override is_partial_month based on global bounds
        is_partial = (month == global_min_month or month == global_max_month)
        
        operations.append(
            UpdateOne(
                {"user_id": user_id, "month": month},
                {"$set": {
                    "is_partial_month": is_partial,
                    "total_income": summary_doc["total_income"],
                    "variable_income": summary_doc.get("variable_income", 0.0),
                    **{field: summary_doc[field] for field in LOAN_SUMMARY_FIELDS},
                    "salary_income": summary_doc.get("salary_income", 0.0), # compute_monthly_summary does not split this currently, we use total_income
                    "other_income": summary_doc.get("other_income", 0.0),
                    "total_essential": summary_doc["total_essential"],
                    "total_discretionary": summary_doc["total_discretionary"],
                    "total_savings": summary_doc["total_savings"],
                    "card_repayments": summary_doc.get("card_repayments", 0.0),
                    "total_recurring_obligation": summary_doc["total_recurring_obligation"],
                    "total_social_transfer": summary_doc["total_social_transfer"],
                    "total_unclassified_cash": summary_doc["total_unclassified_cash"],
                    "total_unclassified": summary_doc["total_unclassified"],
                    "net": summary_doc["net_expense"],
                    "savings_rate": summary_doc["savings_rate"],
                    "recomputed_at": now
                }},
                upsert=True
            )
        )
        
    if operations:
        await db.monthly_summaries.bulk_write(operations, ordered=False)


async def get_monthly_summaries(user_id: ObjectId | str) -> list[dict]:
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)
        
    db = get_database()
    cursor = db.monthly_summaries.find({"user_id": user_id}).sort("month", 1)
    return await cursor.to_list(length=None)


async def get_loan_monthly_summaries(user_id: ObjectId | str) -> list[dict]:
    """Read affordability inputs, deriving missing legacy fields from the ledger."""
    summaries = await get_monthly_summaries(user_id)
    missing = [
        row for row in summaries if any(row.get(field) is None for field in LOAN_SUMMARY_FIELDS)
    ]
    if missing:
        from app.db.transactions_repository import get_user_transactions
        ledger = await get_user_transactions(user_id)
        rebuilt = {row["month"]: row for row in compute_monthly_summary(ledger)}
        for row in missing:
            if month := rebuilt.get(row["month"]):
                row.update({field: month[field] for field in LOAN_SUMMARY_FIELDS})
    return summaries

from bson import ObjectId
from app.db.mongo import get_database
from app.db.spending_analysis_repository import invalidate_spending_analysis
from app.ml.transfer_review import detect_own_transfers


async def reconcile_transfers(user_id):
    uid = ObjectId(user_id)
    db = get_database()
    rows = await db.transactions.find({'user_id': uid}).to_list(length=None)
    pairs = detect_own_transfers(rows)
    for row in rows:
        match = pairs.get(row['_id'])
        if row.get('matched_transfer_id') != match:
            await db.transactions.update_one({'_id': row['_id'], 'user_id': uid}, {'$set': {'matched_transfer_id': match}})
    return {row['date'][:7] for row in rows if isinstance(row.get('date'), str) and len(row['date']) >= 7}


async def refresh_review_dependents(user_id):
    from app.db.monthly_summaries_repository import recompute_monthly_summaries
    from app.api.routes.risk_profile import recompute_profile_from_statements
    await invalidate_spending_analysis(user_id)
    months = await reconcile_transfers(user_id)
    await recompute_monthly_summaries(user_id, months)
    await recompute_profile_from_statements(user_id)

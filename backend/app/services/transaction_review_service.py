from collections import defaultdict

from bson import ObjectId
from app.db.mongo import get_database
from app.db.spending_analysis_repository import invalidate_spending_analysis
from app.ml.transfer_review import detect_own_transfers
from app.ml.category_suggestions import expense_identity, payee_rules
from app.ml.payment_context import payment_context


async def load_preferences(user_id):
    return await get_database().payee_category_preferences.find(
        {'user_id': ObjectId(user_id)}
    ).to_list(length=None)


async def reconcile_transfers(user_id, *, new_ids=frozenset(), apply_identity=None):
    uid = ObjectId(user_id)
    db = get_database()
    rows = await db.transactions.find({'user_id': uid}).to_list(length=None)
    pairs = detect_own_transfers(rows)
    rules = payee_rules(rows, await load_preferences(uid))
    context = payment_context(rows, rules, pairs)
    context_changes = defaultdict(list)
    changes = defaultdict(list)
    for row in rows:
        evidence = context.get(row['_id'], {})
        if (row.get('payment_context') or {}) != evidence:
            context_changes[tuple(evidence.items())].append(row['_id'])
        match = pairs.get(row['_id'])
        if row.get('matched_transfer_id') != match:
            await db.transactions.update_one({'_id': row['_id'], 'user_id': uid}, {'$set': {'matched_transfer_id': match}})
        # Only newly inserted transactions qualify for automatic learning.
        # Recheck past assignments on conflicts, pauses or new transfer pairs.
        previous = row.get('learned_category')
        new = row['_id'] in new_ids
        if not (new or previous or apply_identity):
            continue
        category = None
        if not match and not row.get('manual_category') and row.get('category') in ('Transfer', 'Uncategorized'):
            identity = expense_identity(row)
            rule = rules.get(identity)
            if rule and rule.automatic and not evidence.get('note') and (new or previous or identity == apply_identity):
                category = rule.category
        if previous != category:
            changes[category].append(row['_id'])
    for fields, ids in context_changes.items():
        query = {'user_id': uid, '_id': {'$in': ids}}
        update = {'$set': {'payment_context': dict(fields)}} if fields else {'$unset': {'payment_context': ''}}
        await db.transactions.update_many(query, update)
    for category, ids in changes.items():
        query = {'user_id': uid, '_id': {'$in': ids}}
        if category:
            query.update(manual_category=None, matched_transfer_id=None, is_expense=True,
                         category={'$in': ['Transfer', 'Uncategorized']})
            await db.transactions.update_many(query, {'$set': {'learned_category': category}})
        else:
            await db.transactions.update_many(query, {'$unset': {'learned_category': ''}})
    return {row['date'][:7] for row in rows if isinstance(row.get('date'), str) and len(row['date']) >= 7}


async def refresh_review_dependents(user_id, *, apply_identity=None):
    from app.db.monthly_summaries_repository import recompute_monthly_summaries
    from app.api.routes.risk_profile import recompute_profile_from_statements
    await invalidate_spending_analysis(user_id)
    months = await reconcile_transfers(user_id, apply_identity=apply_identity)
    await recompute_monthly_summaries(user_id, months)
    await recompute_profile_from_statements(user_id)

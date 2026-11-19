"""
Transaction endpoints - includes the categorization endpoint that wraps
ExpenseCategorizer for use by the Flutter app and by other agents in the graph.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.security import get_current_user
from app.models.user import UserOut
from app.db.mongo import get_database
from app.db.transactions_repository import get_user_transactions
from bson import ObjectId
from datetime import datetime, timezone
from app.ml.rules import _CATEGORY_TO_ROLE
from pydantic import BaseModel

from app.ml.categorizer import ExpenseCategorizer

router = APIRouter(prefix="/transactions", tags=["transactions"])

# Loaded once at import time, not per-request - the model file read is the
# expensive part, inference itself is cheap.
_categorizer = ExpenseCategorizer()


class CategorizeRequest(BaseModel):
    description: str


class CategorizeResponse(BaseModel):
    category: str | None
    spend_type: str | None = None
    source: str          # "rule" | "ml" | "needs_llm_fallback"
    confidence: float
    normalized_text: str
    ml_best_guess: str | None = None


class CorrectionRequest(BaseModel):
    transaction_id: str
    corrected_category: str


def _transaction_category(row: dict) -> str:
    return str(row.get('category') or 'Uncategorized')


@router.get('/categories')
async def transaction_categories(current_user: UserOut = Depends(get_current_user)):
    """All-history category totals from the authenticated owner's stored ledger."""
    rows = await get_user_transactions(current_user.id)
    categories = {}
    for row in rows:
        category = _transaction_category(row)
        item = categories.setdefault(category, {'category': category, 'count': 0, 'debits': 0.0, 'credits': 0.0})
        item['count'] += 1
        direction = 'debits' if row.get('is_expense', True) else 'credits'
        item[direction] += abs(float(row.get('amount') or 0))
    for item in categories.values():
        item['debits'] = round(item['debits'], 2)
        item['credits'] = round(item['credits'], 2)
    return {'categories': sorted(categories.values(), key=lambda c: (-c['debits'], c['category'])),
            'total': len(rows)}


@router.get('')
async def list_transactions(current_user: UserOut = Depends(get_current_user),
                            category: str | None = Query(None, max_length=200),
                            offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    """Paginated category drill-down, scoped to the same ledger as category totals."""
    rows = await get_user_transactions(current_user.id)
    if category is not None:
        rows = [row for row in rows if _transaction_category(row) == category]
    rows.sort(key=lambda r: (str(r.get('date') or ''), str(r.get('transaction_id') or '')), reverse=True)
    fields = ('transaction_id', 'date', 'description', 'amount', 'is_expense', 'account_id', 'needs_review')
    return {'transactions': [{**{k: row.get(k) for k in fields}, 'category': _transaction_category(row)}
                             for row in rows[offset:offset + limit]], 'total': len(rows)}


@router.post("/categorize", response_model=CategorizeResponse)
def categorize_transaction(payload: CategorizeRequest):
    """
    Categorizes a single transaction. If source == "needs_llm_fallback",
    the caller (orchestrator agent) should route this to the LLM few-shot
    fallback rather than showing an uncategorized transaction to the user.
    """
    result = _categorizer.categorize(payload.description)
    return CategorizeResponse(**result)


@router.post("/categorize/correct")
async def submit_correction(payload: CorrectionRequest, current_user: UserOut = Depends(get_current_user)):
    if payload.corrected_category not in _CATEGORY_TO_ROLE:
        raise HTTPException(422, 'Choose a supported category')
    db = get_database()
    query = {'_id': payload.transaction_id, 'user_id': ObjectId(current_user.id)}
    result = await db.transactions.update_one(query, {'$set': {
        'manual_category': payload.corrected_category,
        'corrected_at': datetime.now(timezone.utc),
    }})
    if not result.matched_count:
        raise HTTPException(404, 'Transaction not found')
    from app.services.transaction_review_service import refresh_review_dependents
    await refresh_review_dependents(current_user.id)
    return {'status': 'recorded', 'transaction_id': payload.transaction_id, 'category': payload.corrected_category}


@router.get('/review')
async def review_transactions(current_user: UserOut = Depends(get_current_user),
                              offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    rows = await get_user_transactions(current_user.id)
    # A manual decision completes review, including confirmed own-account
    # transfers. Keep it in the ledger/category views, not the pending queue.
    rows = [t for t in rows if not t.get('manual_category')
            and (t.get('needs_review') or t.get('is_internal_transfer'))]
    rows.sort(key=lambda t: (str(t.get('date') or ''), str(t.get('transaction_id') or '')), reverse=True)
    fields = ('transaction_id', 'date', 'description', 'amount', 'is_expense', 'account_id', 'category',
              'needs_review', 'is_internal_transfer', 'matched_transfer_id', 'manual_category')
    return {'transactions': [{k: t.get(k) for k in fields} for t in rows[offset:offset+limit]],
            'total': len(rows), 'categories': sorted(_CATEGORY_TO_ROLE)}

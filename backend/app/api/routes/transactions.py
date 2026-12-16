"""
Transaction endpoints - includes the categorization endpoint that wraps
ExpenseCategorizer for use by the Flutter app and by other agents in the graph.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.security import get_current_user
from app.models.user import UserOut
from app.db.mongo import get_database
from app.db.transactions_repository import get_month_transactions, get_user_transactions
from bson import ObjectId
from datetime import datetime, timezone
from app.ml.rules import _CATEGORY_TO_ROLE, get_financial_role
from pydantic import BaseModel, Field

from app.ml.categorizer import ExpenseCategorizer
from app.ml.financial_planning import is_loan_income
from app.ml.upi_review import UPI_MARKER, review_upi_payee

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


class BatchCorrectionRequest(BaseModel):
    changes: list[CorrectionRequest] = Field(min_length=1, max_length=200)


def _transaction_category(row: dict) -> str:
    return str(row.get('category') or 'Uncategorized')


async def _ledger_rows(user_id: str, month: str | None) -> list[dict]:
    if month is None:
        return await get_user_transactions(user_id)
    if month == '9999-12':
        raise HTTPException(422, 'Month is outside the supported date range.')
    return await get_month_transactions(user_id, month)


_MONTH_PATTERN = r'^[1-9][0-9]{3}-(0[1-9]|1[0-2])$'


@router.get('/categories')
async def transaction_categories(current_user: UserOut = Depends(get_current_user),
                                 month: str | None = Query(None, pattern=_MONTH_PATTERN)):
    """Category totals for the authenticated owner's full ledger or selected month."""
    rows = await _ledger_rows(current_user.id, month)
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
                            loan_evidence: bool = False,
                            month: str | None = Query(None, pattern=_MONTH_PATTERN),
                            offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    """Paginated category drill-down, scoped to the same ledger as category totals."""
    rows = await _ledger_rows(current_user.id, month)
    if category is not None:
        rows = [row for row in rows if _transaction_category(row) == category]
    rows.sort(key=lambda r: (str(r.get('date') or ''), str(r.get('transaction_id') or '')), reverse=True)
    fields = ('transaction_id', 'date', 'description', 'amount', 'is_expense', 'account_id', 'needs_review')
    transactions = []
    for row in rows[offset:offset + limit]:
        entry = {**{k: row.get(k) for k in fields}, 'category': _transaction_category(row)}
        if loan_evidence:
            if row.get('is_internal_transfer') or row.get('category') == 'Own Account Transfer':
                role = 'Between your own accounts'
            elif is_loan_income(row):
                role = 'Detected monthly income'
            elif row.get('category') == 'Loan/EMI' and row.get('is_expense'):
                role = 'Existing EMI and recorded debit'
            elif get_financial_role(entry['category']) == 'Essential' and row.get('category') != 'Loan/EMI':
                role = 'Essential expense' if row.get('is_expense') else 'Essential expense refund'
            elif get_financial_role(entry['category']) == 'Savings':
                role = 'Savings or investment'
            else:
                role = 'Recorded debit' if row.get('is_expense') else 'Other recorded credit'
            entry.update(loan_role=role, imported_category=row.get('imported_category'),
                         manual_category=row.get('manual_category'))
        transactions.append(entry)
    result = {'transactions': transactions, 'total': len(rows)}
    if loan_evidence:
        result['categories'] = sorted(_CATEGORY_TO_ROLE)
    return result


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


@router.post("/categorize/correct-batch")
async def submit_batch_correction(payload: BatchCorrectionRequest,
                                  current_user: UserOut = Depends(get_current_user)):
    changes = payload.changes
    ids = {change.transaction_id for change in changes}
    if len(ids) != len(changes) or any(change.corrected_category not in _CATEGORY_TO_ROLE for change in changes):
        raise HTTPException(422, 'Provide one supported category per transaction.')
    db = get_database()
    owner = {'user_id': ObjectId(current_user.id)}
    if await db.transactions.count_documents({**owner, '_id': {'$in': list(ids)}}) != len(ids):
        raise HTTPException(404, 'One or more transactions could not be found.')
    categories: dict[str, list[str]] = {}
    for change in changes:
        categories.setdefault(change.corrected_category, []).append(change.transaction_id)
    corrected_at = datetime.now(timezone.utc)
    for category, transaction_ids in categories.items():
        await db.transactions.update_many({**owner, '_id': {'$in': transaction_ids}}, {'$set': {
            'manual_category': category, 'corrected_at': corrected_at,
        }})
    from app.services.transaction_review_service import refresh_review_dependents
    await refresh_review_dependents(current_user.id)
    return {'status': 'recorded', 'count': len(ids)}


@router.get('/review')
async def review_transactions(current_user: UserOut = Depends(get_current_user),
                              group_upi: bool = False,
                              offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    rows = await get_user_transactions(current_user.id)
    # A manual decision completes review, including confirmed own-account
    # transfers. Keep it in the ledger/category views, not the pending queue.
    rows = [t for t in rows if not t.get('manual_category')
            and (t.get('needs_review') or t.get('is_internal_transfer'))]
    rows.sort(key=lambda t: (str(t.get('date') or ''), str(t.get('transaction_id') or '')), reverse=True)
    fields = ('transaction_id', 'date', 'description', 'amount', 'is_expense', 'account_id', 'category',
              'needs_review', 'is_internal_transfer', 'matched_transfer_id', 'manual_category')
    result = {'total': len(rows), 'categories': sorted(_CATEGORY_TO_ROLE)}
    if not group_upi:
        return {**result, 'transactions': [{k: t.get(k) for k in fields} for t in rows[offset:offset+limit]]}

    # Page whole groups in newest-first order so selecting a payee covers
    # all of its pending transactions in that direction.
    units: dict[tuple, list[dict]] = {}
    for row in rows:
        entry = {k: row.get(k) for k in fields}
        key = ('row', entry['transaction_id'])
        description = str(entry['description'] or '')
        if UPI_MARKER.search(description):
            payee_key, label = review_upi_payee(description, str(row.get('payee_id') or ''))
            entry.update(is_upi=True, review_payee_key=payee_key, review_payee_label=label)
            if payee_key:
                key = ('upi', payee_key, entry['is_expense'] is not False)
        units.setdefault(key, []).append(entry)
    page = list(units.values())[offset:offset + limit]
    return {**result, 'unit_total': len(units), 'transactions': [row for unit in page for row in unit]}

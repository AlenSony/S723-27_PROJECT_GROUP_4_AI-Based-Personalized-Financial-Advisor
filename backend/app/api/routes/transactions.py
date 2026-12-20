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
from app.ml.parser.payee_extractor import PAYEE_FIELDS
from app.ml.category_suggestions import (
    CREDIT_CATEGORIES, EXPENSE_CATEGORIES, allowed_categories, payee_identity, payee_rules, suggest_categories,
)
from app.services.transaction_review_service import load_preferences
from app.ml.upi_review import UPI_MARKER, review_transfer_label, review_upi_payee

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


class ReviewSearchRequest(BaseModel):
    search: str = Field(max_length=200)
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=100)


class AutomationRequest(BaseModel):
    transaction_id: str
    category: str | None  # null pauses automation and returns its assignments to review
    resume: bool = False
    merchant_name: str | None = Field(default=None, max_length=64)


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
    fields = ('transaction_id', 'date', 'description', 'amount', 'is_expense', 'account_id', 'needs_review', *PAYEE_FIELDS)
    transactions = []
    for row in rows[offset:offset + limit]:
        entry = {**{k: row.get(k) for k in fields}, 'category': _transaction_category(row)}
        if row.get('merchant_name'):
            entry['merchant_name'] = row['merchant_name']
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
    if payload.corrected_category in CREDIT_CATEGORIES:
        row = await db.transactions.find_one(query, {'is_expense': 1})
        if row and row.get('is_expense') is not False:
            raise HTTPException(422, 'Choose a debit category for this transaction.')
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
    credits = [change.transaction_id for change in changes if change.corrected_category in CREDIT_CATEGORIES]
    if credits and await db.transactions.count_documents(
        {**owner, '_id': {'$in': credits}, 'is_expense': False}
    ) != len(credits):
        raise HTTPException(422, 'Credit categories require incoming transactions.')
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
    return await _review_page(current_user.id, group_upi, offset, limit)


@router.get('/review/automation')
async def automatic_categories(current_user: UserOut = Depends(get_current_user)):
    history = await get_user_transactions(current_user.id)
    rules = payee_rules(history, await load_preferences(current_user.id))
    active = {}
    for row in history:
        key = payee_identity(row)
        rule = rules.get(key)
        inferred = row.get('source') in {'merchant_directory', 'behavioral'}
        if not key or (not inferred and (not rule or not rule.automatic)):
            continue
        if inferred:
            item = active.setdefault(key, {
                'transaction_id': row['transaction_id'], 'payee': key[1], 'is_expense': row['is_expense'],
                'category': row['category'], 'merchant_name': row.get('merchant_name'),
                'mode': row['source'], 'assigned_count': 0,
            })
            if item['category'] != row['category']:
                item['category'] = 'Multiple spending categories'
            item['assigned_count'] += 1
            continue
        item = active.setdefault(key, {
            'transaction_id': row['transaction_id'], 'payee': key[1], 'is_expense': row['is_expense'],
            'merchant_name': row.get('merchant_name'),
            'category': rule.category or ', '.join(label for _, _, label in rule.bands),
            'bands': [{'min': low, 'max': high, 'category': label} for low, high, label in rule.bands],
            'mode': rule.mode, 'confirmation_count': rule.confirmations, 'assigned_count': 0,
        })
        if row.get('source') == 'payee_rule':
            item['assigned_count'] += 1
    return {'rules': sorted(active.values(), key=lambda r: (-r['assigned_count'], r['payee']))}


@router.post('/review/automation')
async def set_automatic_category(payload: AutomationRequest, current_user: UserOut = Depends(get_current_user)):
    from app.services.transaction_review_service import refresh_review_dependents
    db = get_database()
    owner = ObjectId(current_user.id)
    row = await db.transactions.find_one({'user_id': owner, '_id': payload.transaction_id})
    if not row:
        raise HTTPException(404, 'Transaction not found')
    # Resolve the exact payee from the owner's ledger, never from a client label.
    key = payee_identity(row)
    if not key:
        raise HTTPException(422, 'A full UPI address or debit POS merchant is required.')
    preference = {'user_id': owner, 'kind': key[0], 'payee': key[1]}
    name = ' '.join((payload.merchant_name or '').split())
    if name and (not payload.category or key[0] == 'upi_credit' or '@' in name
                 or not any(ch.isalpha() for ch in name)):
        raise HTTPException(422, 'Enter a merchant name for a debit rule.')
    if payload.resume:
        learned = payee_rules(await get_user_transactions(current_user.id)).get(key)
        if payload.category is not None or not learned or not learned.automatic:
            raise HTTPException(409, 'There is no consistent learned category to resume.')
        removed = await db.payee_category_preferences.delete_one({**preference, 'category': None})
        if not removed.deleted_count:
            raise HTTPException(409, 'This rule is not paused.')
        await refresh_review_dependents(current_user.id)
        return {'status': 'enabled'}
    if payload.category is not None:
        if (payload.category not in allowed_categories(key) or row.get('matched_transfer_id')
                or row.get('manual_category') == 'Own Account Transfer'):
            raise HTTPException(422, 'Choose a supported category for this payment direction.')
        history = await get_user_transactions(current_user.id)
        evidence = payee_rules(history).get(key)
        if evidence and evidence.category != payload.category:
            raise HTTPException(409, 'Previous corrections disagree. Review this payee manually.')
    await db.payee_category_preferences.update_one(
        preference,
        {'$set': {'category': payload.category, 'merchant_name': name or None}}, upsert=True,
    )
    await refresh_review_dependents(current_user.id)
    return {'status': 'paused' if payload.category is None else 'enabled'}


@router.post('/review/search')
async def search_review_transactions(payload: ReviewSearchRequest,
                                     current_user: UserOut = Depends(get_current_user)):
    # Search text can contain account or payee details. Keep it out of the URL.
    query = ' '.join(payload.search.casefold().split())
    return await _review_page(current_user.id, True, payload.offset, payload.limit, query)


async def _review_page(user_id: str, group_upi: bool, offset: int, limit: int, query: str = '') -> dict:
    history = await get_user_transactions(user_id)
    preferences = await load_preferences(user_id)
    # A manual decision completes review, including confirmed own-account
    # transfers. Keep it in the ledger/category views, not the pending queue.
    rows = [t for t in history if not t.get('manual_category')
            and (t.get('needs_review') or t.get('is_internal_transfer'))]
    rows.sort(key=lambda t: (str(t.get('date') or ''), str(t.get('transaction_id') or '')), reverse=True)
    fields = ('transaction_id', 'date', 'description', 'amount', 'is_expense', 'account_id', 'category',
              'needs_review', 'is_internal_transfer', 'matched_transfer_id', 'manual_category', 'context_note', 'block_suggestion')
    optional = ('merchant_name', 'suggested_category', 'suggestion_source', 'model_score', *PAYEE_FIELDS)

    def review_entry(row):
        return {**{k: row.get(k) for k in fields}, **{k: row[k] for k in optional if k in row}}

    categories = sorted(_CATEGORY_TO_ROLE)
    if not group_upi:
        page = [review_entry(t) for t in rows[offset:offset + limit]]
        suggest_categories(history, page, preferences)
        return {'total': len(rows), 'categories': categories, 'transactions': page}

    # Form direction-specific groups before filtering, ranking or paging.
    units: dict[tuple, list[dict]] = {}
    for row in rows:
        entry = review_entry(row)
        key = ('row', entry['transaction_id'])
        description = str(entry['description'] or '')
        if UPI_MARKER.search(description):
            payee_key, label = review_upi_payee(description, str(row.get('payee_id') or ''))
            entry.update(is_upi=True, review_payee_key=payee_key, review_payee_label=label)
            if payee_key:
                key = ('upi', payee_key, entry['is_expense'] is not False)
        else:
            label = review_transfer_label(description)
            if label:
                entry['review_payee_label'] = label
                if description.strip().casefold().startswith('pos/'):
                    entry.update(is_pos=True, review_payee_key=label.casefold())
                    key = ('pos', label.casefold(), entry['is_expense'] is not False)
        if label := entry.get('merchant_name') or entry.get('payee_name'):
            entry['review_payee_label'] = label
        elif entry.get('payee_address_partial'):
            entry['review_payee_label'] = entry['payee_address'] + '…'
        units.setdefault(key, []).append(entry)

    groups = list(units.values())
    total = len(rows)
    if query:
        # Resolve shared names before filtering so a VPA-only row can also
        # be found by the payee name shown elsewhere in its group.
        for group in groups:
            _label_review_group(group)
        groups = [[entry for entry in group if _matches_review_search(entry, query)] for group in groups]
        groups = [group for group in groups if group]
        total = sum(map(len, groups))
    groups.sort(key=lambda group: (
        sum(bool(t['needs_review']) for t in group),
        str(group[0]['date'] or ''), str(group[0]['transaction_id'] or ''),
    ), reverse=True)
    if not query:
        for group in groups[offset:offset + limit]:
            _label_review_group(group)

    page = [row for group in groups[offset:offset + limit] for row in group]
    suggest_categories(history, page, preferences)
    largest = [sum(bool(t['needs_review']) for t in group) for group in groups[:10]]
    repeated = [n for n in largest if n > 1]
    return {'total': total, 'categories': categories, 'unit_total': len(groups), 'transactions': page,
            'expense_categories': sorted(EXPENSE_CATEGORIES), 'credit_categories': sorted(CREDIT_CATEGORIES),
            'priority_groups': len(repeated), 'priority_transactions': sum(repeated)}


def _label_review_group(group: list[dict]) -> None:
    payee = group[0].get('review_payee_key')
    if not payee or len(group) < 2:
        return
    name = next((row['review_payee_label'] for row in group
                 if row['review_payee_label'].casefold() != payee), None)
    if name:
        for row in group:
            if row['review_payee_label'].casefold() == payee:
                row['review_payee_label'] = name


def _matches_review_search(entry: dict, query: str) -> bool:
    fields = ('description', 'amount', 'account_id', 'review_payee_label', 'review_payee_key',
              'merchant_type', 'merchant_code', 'payee_name', 'payee_address', 'payee_bank', 'payment_reference')
    return any(query in ' '.join(str(entry[key]).casefold().split())
               for key in fields if entry.get(key) is not None)

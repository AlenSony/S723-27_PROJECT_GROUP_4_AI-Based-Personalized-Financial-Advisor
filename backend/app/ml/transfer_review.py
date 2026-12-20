"""Conservative matching of transfers across an owner's uploaded accounts."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import re

from .financial_events import branch_movement


def detect_own_transfers(transactions):
    groups = defaultdict(list)
    for txn in transactions:
        if txn.get('manual_category') and txn['manual_category'] != 'Own Account Transfer':
            continue
        if (txn.get('manual_category') or txn.get('category')) not in {'Transfer', 'Own Account Transfer'}:
            continue
        account = txn.get('account_id')
        branch = branch_movement(str(txn.get('description') or ''))
        if not isinstance(txn.get('is_expense'), bool):
            continue
        if not branch and (not account or account == 'default'):
            continue
        reference = txn.get('transfer_reference')
        if not reference:
            description = str(txn.get('description', '')).upper()
            match = re.search(r'\b(?:UTR|RRN|REF(?:ERENCE)?)[: /-]+([A-Z0-9]{8,30})\b', description)
            if not match:
                match = re.search(r'\bUPI(?:[_ -]?(?:IN|OUT)|/(?:CR|DR))/(\d{12})/', description)
            reference = match.group(1) if match else None
        if not reference and not branch:
            continue
        try:
            amount = Decimal(str(txn['amount']))
            day = date.fromisoformat(txn['date'])
            if not amount.is_finite() or amount <= 0:
                continue
        except (KeyError, ValueError, InvalidOperation):
            continue
        # A bank branch migration has two legs on the same account and
        # statement. Never use this exception for ordinary peer payments.
        token = (branch, account, day) if branch else str(reference).upper()
        groups[(str(txn.get('user_id', '')), token, amount)].append((txn, day))
    pairs = {}
    for rows in groups.values():
        # Ambiguous repeated references are never paired by arbitrary ordering.
        if len(rows) != 2:
            continue
        (left, day_a), (right, day_b) = rows
        if left['is_expense'] == right['is_expense'] or abs((day_a-day_b).days) > 3:
            continue
        if branch_movement(str(left.get('description') or '')):
            if not set(left.get('source_statement_ids') or []).intersection(right.get('source_statement_ids') or []):
                continue
        elif left['account_id'] == right['account_id']:
            continue
        a, b = left.get('_id', left.get('transaction_id')), right.get('_id', right.get('transaction_id'))
        pairs[a], pairs[b] = b, a
    return pairs


def apply_review_fields(txn):
    """Apply persisted user decisions without changing transaction identity."""
    txn.setdefault('imported_category', txn.get('category'))
    if 'payment_method' not in txn:
        from .parser.payee_extractor import extract_payee_details
        details = extract_payee_details(txn.get('description'), debit=txn.get('is_expense'))
        for key, value in details.items():
            if key != 'payee_id':
                txn.setdefault(key, value)
    manual = txn.get('manual_category')
    evidence = txn.get('payment_context') or {}
    eligible = (not txn.get('matched_transfer_id') and txn.get('category') in {'Transfer', 'Uncategorized'}
                and isinstance(txn.get('is_expense'), bool))
    learned = txn.get('learned_category') if eligible else None
    inferred = evidence.get('category') if eligible else None
    if evidence.get('merchant_name'):
        txn['merchant_name'] = evidence['merchant_name']
    if manual or learned or inferred:
        from app.ml.rules import get_financial_role, get_spend_type
        txn['category'] = manual or learned or inferred
        txn['financial_role'] = get_financial_role(txn['category'])
        txn['spend_type'] = get_spend_type(txn['category'])
        txn['source'] = ('user_correction' if manual else 'payee_rule' if learned
                         else evidence.get('source', 'payment_context'))
        txn['confidence'] = 1.0 if manual else 0.85
        txn['trust_tier'] = 'full_weight'
        if not manual and evidence.get('pattern'):
            txn['expense_pattern'] = evidence['pattern']
    txn['is_internal_transfer'] = txn.get('category') == 'Own Account Transfer' or (
        not txn.get('manual_category') and bool(txn.get('matched_transfer_id')))
    txn['needs_review'] = txn.get('category') in {'Transfer', 'Uncategorized'} and not txn['is_internal_transfer']
    if txn['is_internal_transfer']:
        txn['category'] = 'Own Account Transfer'
        txn['financial_role'] = 'Internal Transfer'
    elif txn['needs_review']:
        if evidence.get('suggestion'):
            txn['suggested_category'] = evidence['suggestion']
            txn['suggestion_source'] = evidence['source']
            txn['model_score'] = evidence['model_score']
        if evidence.get('note'):
            txn['context_note'] = evidence['note']
            txn['block_suggestion'] = evidence.get('block_suggestion', False)
        txn['financial_role'] = 'Unclassified' if txn.get('is_expense') else 'Unverified Credit'
        txn['trust_tier'] = 'totals_only'
    return txn

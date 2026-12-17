"""Conservative matching of transfers across an owner's uploaded accounts."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import re


def detect_own_transfers(transactions):
    groups = defaultdict(list)
    for txn in transactions:
        if txn.get('manual_category') or txn.get('category') != 'Transfer':
            continue
        account = txn.get('account_id')
        if not account or account == 'default' or not isinstance(txn.get('is_expense'), bool):
            continue
        reference = txn.get('transfer_reference')
        if not reference:
            match = re.search(r'\b(?:UTR|RRN|REF(?:ERENCE)?)[: /-]+([A-Z0-9]{8,30})\b', str(txn.get('description', '')).upper())
            reference = match.group(1) if match else None
        if not reference:
            continue
        try:
            amount = Decimal(str(txn['amount']))
            day = date.fromisoformat(txn['date'])
            if not amount.is_finite() or amount <= 0:
                continue
        except (KeyError, ValueError, InvalidOperation):
            continue
        groups[(str(txn.get('user_id', '')), str(reference).upper(), amount)].append((txn, day))
    pairs = {}
    for rows in groups.values():
        # Ambiguous repeated references are never paired by arbitrary ordering.
        if len(rows) != 2:
            continue
        (left, day_a), (right, day_b) = rows
        if left['account_id'] == right['account_id'] or left['is_expense'] == right['is_expense'] or abs((day_a-day_b).days) > 3:
            continue
        a, b = left.get('_id', left.get('transaction_id')), right.get('_id', right.get('transaction_id'))
        pairs[a], pairs[b] = b, a
    return pairs


def apply_review_fields(txn):
    """Apply persisted user decisions without changing transaction identity."""
    manual = txn.get('manual_category')
    learned = (txn.get('learned_category') if txn.get('is_expense') is True
               and not txn.get('matched_transfer_id') and txn.get('category') in {'Transfer', 'Uncategorized'}
               else None)
    if manual or learned:
        from app.ml.rules import get_financial_role, get_spend_type
        txn['category'] = manual or learned
        txn['financial_role'] = get_financial_role(txn['category'])
        txn['spend_type'] = get_spend_type(txn['category'])
        txn['source'] = 'user_correction' if manual else 'payee_rule'
        txn['confidence'] = 1.0
        txn['trust_tier'] = 'full_weight'
    txn['is_internal_transfer'] = txn.get('manual_category') == 'Own Account Transfer' or (
        not txn.get('manual_category') and bool(txn.get('matched_transfer_id')))
    txn['needs_review'] = txn.get('category') in {'Transfer', 'Uncategorized'} and not txn['is_internal_transfer']
    if txn['is_internal_transfer']:
        txn['category'] = 'Own Account Transfer'
        txn['financial_role'] = 'Internal Transfer'
    elif txn['needs_review']:
        txn['financial_role'] = 'Unclassified' if txn.get('is_expense') else 'Unverified Credit'
        txn['trust_tier'] = 'totals_only'
    return txn

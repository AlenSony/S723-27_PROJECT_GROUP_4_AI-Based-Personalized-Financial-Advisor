import pytest
from bson import ObjectId
from unittest.mock import AsyncMock
from app.ml.transfer_review import detect_own_transfers, apply_review_fields


@pytest.fixture
def anyio_backend():
    return 'asyncio'


def pair():
    return [dict(_id='a', user_id='owner', account_id='savings', date='2026-09-30', amount=1500,
                 is_expense=True, category='Transfer', description='IMPS REF ABCD12345678'),
            dict(_id='b', user_id='owner', account_id='current', date='2026-10-01', amount=1500,
                 is_expense=False, category='Transfer', description='IMPS REF ABCD12345678')]


def test_unique_reference_pair_across_months():
    assert detect_own_transfers(pair()) == {'a': 'b', 'b': 'a'}


@pytest.mark.parametrize('change', [dict(account_id='savings'), dict(account_id='default'),
    dict(user_id='other'), dict(amount=1499), dict(date='2026-10-10'),
    dict(description='UPI someone'), dict(is_expense=True), dict(manual_category='Rent')])
def test_ambiguous_or_unrelated_transfers_are_not_hidden(change):
    rows = pair()
    rows[1].update(change)
    assert detect_own_transfers(rows) == {}


def test_reused_reference_needs_review():
    rows = pair()
    rows.append({**rows[1], '_id': 'c'})
    assert detect_own_transfers(rows) == {}


def test_internal_and_unclear_transfers_do_not_inflate_financial_metrics():
    from app.ml.financial_planning import compute_monthly_summary
    from app.ml.income_detection import build_monthly_report
    from app.ml.spending_analyzer import aggregate_monthly
    from app.services.dashboard_service import transaction_amounts
    rows = [apply_review_fields({**t, 'matched_transfer_id': 'counterpart'}) for t in pair()]
    assert all(transaction_amounts(t) == (0, 0) for t in rows)
    assert all(s['net_expense'] == 0 and s['total_income'] == 0 for s in compute_monthly_summary(rows))
    assert build_monthly_report(rows)['monthly'] == []
    assert aggregate_monthly(rows, '2026-09')['categories'] == {}
    unclear = [apply_review_fields({**pair()[1], 'matched_transfer_id': None, 'payee_id': 'friend'}) for _ in range(4)]
    assert compute_monthly_summary(unclear)[0]['total_income'] == 0
    assert build_monthly_report(unclear)['monthly'][0]['total_income'] == 0


@pytest.mark.anyio
async def test_review_correction_is_owned_persistent_and_refreshes(client, auth_headers, registered_user, mongo_db, monkeypatch):
    from app.db.transactions_repository import get_user_transactions, upsert_transactions
    from app.db.spending_analysis_repository import get_spending_analysis_revision
    uid = registered_user[0]['id']
    rows = pair()
    for row in rows:
        row['user_id'] = ObjectId(uid)
    await mongo_db.transactions.insert_many(rows)
    recompute = AsyncMock(return_value=None)
    monkeypatch.setattr('app.api.routes.risk_profile.recompute_profile_from_statements', recompute)
    assert client.get('/transactions/review').status_code == 401
    response = client.get('/transactions/review', headers=auth_headers)
    assert response.json()['total'] == 2
    other = ObjectId()
    await mongo_db.transactions.insert_one({**rows[0], '_id': 'foreign', 'user_id': other})
    assert client.post('/transactions/categorize/correct', headers=auth_headers,
        json={'transaction_id': 'foreign', 'corrected_category': 'Rent'}).status_code == 404
    assert client.post('/transactions/categorize/correct', headers=auth_headers,
        json={'transaction_id': 'a', 'corrected_category': 'Invented'}).status_code == 422
    before = await get_spending_analysis_revision(uid)
    response = client.post('/transactions/categorize/correct', headers=auth_headers,
        json={'transaction_id': 'a', 'corrected_category': 'Rent'})
    assert response.status_code == 200
    assert await get_spending_analysis_revision(uid) > before
    assert recompute.await_count == 1
    effective = await get_user_transactions(uid)
    assert effective[0]['category'] == 'Rent'
    pending = client.get('/transactions/review', headers=auth_headers).json()
    assert pending['total'] == 1
    assert all(t['transaction_id'] != 'a' for t in pending['transactions'])
    assert effective[0]['source'] == 'user_correction'
    assert not effective[0]['is_internal_transfer']
    summary = await mongo_db.monthly_summaries.find_one({'user_id': ObjectId(uid), 'month': '2026-09'})
    assert summary['total_essential'] == 1500
    # Another user is untouched and changing a decision is supported.
    assert 'manual_category' not in await mongo_db.transactions.find_one({'_id': 'foreign'})
    assert client.post('/transactions/categorize/correct', headers=auth_headers,
        json={'transaction_id': 'a', 'corrected_category': 'Own Account Transfer'}).status_code == 200
    assert (await get_user_transactions(uid))[0]['is_internal_transfer']
    pending = client.get('/transactions/review', headers=auth_headers).json()
    assert all(t['transaction_id'] != 'a' for t in pending['transactions'])
    assert client.post('/transactions/categorize/correct', headers=auth_headers,
        json={'transaction_id': 'b', 'corrected_category': 'Own Account Transfer'}).status_code == 200
    assert client.get('/transactions/review', headers=auth_headers).json()['total'] == 0
    assert len(await get_user_transactions(uid)) == 2


@pytest.mark.anyio
async def test_upload_matches_existing_counterpart_and_preserves_corrections(mongo_db):
    from app.db.transactions_repository import upsert_transactions, get_user_transactions
    uid = ObjectId()
    debit, credit = pair()
    await upsert_transactions(uid, 'first', [debit])
    assert not (await get_user_transactions(uid))[0]['is_internal_transfer']
    await upsert_transactions(uid, 'second', [credit])
    rows = await get_user_transactions(uid)
    assert all(t['is_internal_transfer'] for t in rows)
    identity = rows[0]['transaction_id']
    await mongo_db.transactions.update_one({'_id': identity}, {'$set': {'manual_category': 'Rent'}})
    await upsert_transactions(uid, 'repeat', [{**debit, 'rules_version': '999'}])
    rows = await get_user_transactions(uid)
    assert len(rows) == 2
    assert rows[0]['category'] == 'Rent'
    assert not any(t['is_internal_transfer'] for t in rows)

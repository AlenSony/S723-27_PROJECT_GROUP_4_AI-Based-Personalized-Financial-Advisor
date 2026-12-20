import pytest
from bson import ObjectId
from unittest.mock import AsyncMock
from app.ml.transfer_review import detect_own_transfers, apply_review_fields
from app.ml.upi_review import review_transfer_label, review_upi_payee
from app.ml.category_suggestions import suggest_expense_categories


@pytest.mark.parametrize('original,description,category,expected', [
    ('POS/Corner Shop/Card ending 4471', 'POS/CORNER SHOP/Card ending 9921', 'Groceries', 'Groceries'),
    ('POS/Corner Shop/Card ending 4471', 'NEFT/N12345678/Corner Shop', 'Groceries', None),
    ('POS/Unknown Merchant/4471', 'POS/UNKNOWN MERCHANT/9921', 'Rent', None),
    ('UPI/DR/1234/Person/SBIN/sample123/Paid', 'UPI/DR/5678/Person/SBIN/sample123/Paid', 'Rent', None),
    ('UPI/DR/1234/Person/SBIN/sample@upi/Paid', 'UPI/sample@upi', 'Salary/Income', None),
    ('UPI/DR/1234/Person/SBIN/sample@upi/Paid', 'UPI/sample@upi', 'Own Account Transfer', None),
])
def test_personalized_suggestions_require_a_stable_identity_and_expense_category(
    original, description, category, expected
):
    history = [{'is_expense': True, 'description': original, 'manual_category': category}]
    pending = {'is_expense': True, 'description': description, 'category': 'Transfer', 'needs_review': True}
    suggest_expense_categories(history, [pending])
    assert pending.get('suggested_category') == expected


@pytest.mark.parametrize('description,stored,expected', [
    ('UPI/412345678901/Payment to Ravi.Kumar@okicici', 'UPI/412345678901',
     ('ravi.kumar@okicici', 'ravi.kumar@okicici')),
    ('UPI-Sample Store-sample.shop@paytm-ORDER ID 42', '', ('sample.shop@paytm', 'Sample Store')),
    ('UPI/sample-one@bank2', 'one@bank', ('sample-one@bank2', 'sample-one@bank2')),
    ('UPI/P2M/1234/Sample Store/sample@upi/Paid', '', ('sample@upi', 'Sample Store')),
    ('UPI/CR/1234/Sample  Person/SBIN/sample123/Paid', '', ('sample person/sbin/sample123', 'Sample Person')),
    ('UPI/DR/1234/Sample Person/SBIN/-/ask other@ybl', 'other@ybl', (None, 'Sample Person')),
    ('UPI/DR/1234/Sample Person', '', (None, 'Sample Person')),
    ('UPI/DR/1234/Sample Person/SBIN/UPI', '', (None, 'Sample Person')),
    ('UPI/DR/1234/Sample Person/SBIN/12345678', '', (None, 'Sample Person')),
    ('UPI Transfer', ' sample@upi ', ('sample@upi', 'sample@upi')),
    ('UPI/from a@ybl to b@ybl', 'a@ybl', (None, 'Payee unavailable')),
    ('UPI payment contact help@example.com', 'help@example', (None, 'Payee unavailable')),
    ('UPI/12345678', 'UPI/12345678', (None, 'Payee unavailable')),
])
def test_review_payee_identity(description, stored, expected):
    assert review_upi_payee(description, stored) == expected


@pytest.mark.parametrize('description,expected', [
    ('POS/AMAZON RETAIL/Card ending 4471', 'AMAZON RETAIL'),
    ('NEFT/N123456789/Ravi Kumar', 'Ravi Kumar'),
    ('IMPS/123456/FROM A/C XX5678', None),
    ('ATM WDL', None),
])
def test_individual_review_label(description, expected):
    assert review_transfer_label(description) == expected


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


def test_confirming_a_misclassified_own_transfer_matches_its_other_leg():
    rows = pair()
    rows[0].update(category="Loan/EMI", manual_category="Own Account Transfer")
    assert detect_own_transfers(rows) == {'a': 'b', 'b': 'a'}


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


@pytest.mark.anyio
async def test_pos_batch_learning_pause_survives_future_imports(
    client, auth_headers, registered_user, mongo_db, monkeypatch
):
    from app.db.transactions_repository import upsert_transactions, get_transactions_by_job_id
    monkeypatch.setattr('app.api.routes.risk_profile.recompute_profile_from_statements', AsyncMock())
    uid = ObjectId(registered_user[0]['id'])
    base = dict(user_id=uid, description='POS/Corner Market/Card ending 1234', is_expense=True,
                category='Uncategorized', date='2026-05-01', amount=200)
    await mongo_db.transactions.insert_many([
        *[{**base, '_id': str(i), 'date': f'2026-05-0{i}'} for i in range(1, 4)],
        {**base, '_id': 'foreign', 'user_id': ObjectId()},
        {**base, '_id': 'single', 'date': '2026-05-10', 'description': 'POS/Other Shop/1234'},
    ])
    review = client.get('/transactions/review?group_upi=true&limit=1', headers=auth_headers).json()
    assert [row['transaction_id'] for row in review['transactions']] == ['3', '2', '1']
    assert all(row['is_pos'] for row in review['transactions'])
    response = client.post('/transactions/categorize/correct-batch', headers=auth_headers, json={
        'changes': [{'transaction_id': str(i), 'corrected_category': 'Groceries'} for i in range(1, 4)]})
    assert response.status_code == 200
    later = {**base, 'description': 'POS/CORNER MARKET/Card ending 9999', 'date': '2026-06-04'}
    await upsert_transactions(uid, 'before', [later])
    assert (await get_transactions_by_job_id(uid, 'before'))[0]['category'] == 'Groceries'
    assert client.post('/transactions/review/automation', headers=auth_headers,
                       json={'transaction_id': '1', 'category': None}).status_code == 200
    await upsert_transactions(uid, 'after', [{**later, 'date': '2026-06-05'}])
    for job in ('before', 'after'):
        assert (await get_transactions_by_job_id(uid, job))[0]['needs_review']
    page = client.get('/transactions/review?group_upi=true&limit=1', headers=auth_headers).json()
    assert len(page['transactions']) == 2
    assert all(row['learning_mode'] == 'paused' and row['confirmation_count'] == 3
               for row in page['transactions'])


@pytest.mark.anyio
async def test_always_and_undo_respect_owner_direction_and_transfer_matches(
    client, auth_headers, registered_user, mongo_db, monkeypatch
):
    from app.db.transactions_repository import get_user_transactions, upsert_transactions
    monkeypatch.setattr('app.api.routes.risk_profile.recompute_profile_from_statements', AsyncMock())
    uid = ObjectId(registered_user[0]['id'])
    base = dict(user_id=uid, description='UPIOUT/123456789012/shop@upi/Paid', is_expense=True,
                category='Transfer', date='2026-09-15', amount=80)
    await mongo_db.transactions.insert_many([
        {**base, '_id': 'pending'}, {**base, '_id': 'confirmed', 'manual_category': 'Rent'},
        {**base, '_id': 'other', 'user_id': ObjectId()}, {**base, '_id': 'credit', 'is_expense': False},
        {**base, '_id': 'known', 'category': 'Shopping'},
        {**base, '_id': 'partial', 'description': 'UPIOUT/123456789012/shop@/Paid'},
        {**base, '_id': 'own', 'account_id': 'one', 'transfer_reference': '12345678'},
        {**base, '_id': 'own-credit', 'account_id': 'two', 'transfer_reference': '12345678', 'is_expense': False},
    ])
    path = '/transactions/review/automation'

    def set_rule(txid, category):
        return client.post(path, headers=auth_headers, json={'transaction_id': txid, 'category': category})

    assert client.get(path).status_code == 401
    assert set_rule('other', 'Rent').status_code == 404
    assert set_rule('credit', 'Rent').status_code == 422
    assert set_rule('pending', 'Salary/Income').status_code == 422
    assert set_rule('partial', 'Rent').status_code == 422
    assert set_rule('pending', 'Shopping').status_code == 409
    assert set_rule('pending', 'Rent').status_code == 200
    await upsert_transactions(uid, 'next', [{**base, 'date': '2026-10-01'}])
    rules = client.get(path, headers=auth_headers).json()['rules']
    assert len(rules) == 1 and rules[0]['assigned_count'] == 2
    rows = {t['transaction_id']: t for t in await get_user_transactions(uid)}
    assert rows['pending']['source'] == 'payee_rule'
    assert rows['confirmed']['source'] == 'user_correction'
    assert rows['own']['is_internal_transfer'] and rows['credit']['needs_review']
    assert rows['known']['category'] == 'Shopping' and rows['partial']['needs_review']
    assert set_rule(rules[0]['transaction_id'], None).status_code == 200
    await upsert_transactions(uid, 'another', [{**base, 'date': '2026-11-01'}])
    assert client.get(path, headers=auth_headers).json()['rules'] == []
    rows = await get_user_transactions(uid)
    assert not any(t.get('learned_category') for t in rows)
    assert sum(t['category'] == 'Rent' for t in rows) == 1
    assert not (await mongo_db.transactions.find_one({'_id': 'other'})).get('learned_category')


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


@pytest.mark.anyio
async def test_review_search_filters_pending_rows_before_pagination(
    client, auth_headers, registered_user, mongo_db
):
    owner = ObjectId(registered_user[0]['id'])
    base = {'user_id': owner, 'category': 'Transfer', 'amount': 750.25, 'is_expense': True}
    await mongo_db.transactions.insert_many([
        *[{**base, '_id': f'recent-{i}', 'description': 'Generic transfer', 'date': '2026-12-01'}
          for i in range(12)],
        {**base, '_id': 'handle-only', 'date': '2026-11-04',
         'description': 'UPI/412345678901/Payment to sample@upi'},
        {**base, '_id': 'named', 'date': '2026-11-03', 'account_id': 'Monthly savings',
         'description': 'UPI/DR/123456789012/Sample Shop/SBIN/sample@upi/Rent & bills'},
        {**base, '_id': 'credit', 'date': '2026-11-02', 'is_expense': False,
         'description': 'UPI/CR/123456789012/Sample Shop/SBIN/sample@upi/Refund'},
        {**base, '_id': 'foreign', 'user_id': ObjectId(),
         'description': 'UPI/412345678901/Payment to sample@upi'},
        {**base, '_id': 'corrected', 'manual_category': 'Rent',
         'description': 'UPI/412345678901/Payment to sample@upi'},
        {**base, '_id': 'categorized', 'category': 'Rent',
         'description': 'UPI/412345678901/Payment to sample@upi'},
    ])

    path = '/transactions/review/search'
    assert client.post(path, json={'search': 'sample@upi'}).status_code == 401
    unfiltered = client.get('/transactions/review?group_upi=true&limit=12', headers=auth_headers).json()
    # The older pair has more pending rows than any of the recent singles.
    assert [row['transaction_id'] for row in unfiltered['transactions'][:2]] == ['handle-only', 'named']
    assert (unfiltered['priority_groups'], unfiltered['priority_transactions']) == (1, 2)
    assert len(unfiltered['transactions']) == 13

    def search(query, offset=0):
        response = client.post(path, headers=auth_headers, json={'search': query, 'offset': offset, 'limit': 1})
        assert response.status_code == 200
        return response.json()

    first = search('  SAMPLE   SHOP  ')
    assert (first['total'], first['unit_total']) == (3, 2)
    assert [row['transaction_id'] for row in first['transactions']] == ['handle-only', 'named']
    second = search('sample@upi', offset=1)
    assert [row['transaction_id'] for row in second['transactions']] == ['credit']
    for query in ['Rent & bills', 'Monthly savings']:
        matched = search(query)
        assert (matched['total'], matched['unit_total']) == (1, 1)
        assert [row['transaction_id'] for row in matched['transactions']] == ['named']
    assert search('750.25')['total'] == 15
    no_matches = search('unknown payee')
    assert (no_matches['total'], no_matches['unit_total'], no_matches['transactions']) == (0, 0, [])


@pytest.mark.anyio
async def test_grouped_review_pages_and_batch_correction(client, auth_headers, registered_user, mongo_db, monkeypatch):
    uid = ObjectId(registered_user[0]['id'])
    base = {
        'category': 'Transfer', 'amount': 100, 'user_id': uid,
        'description': 'UPI/DR/123456789012/Sample Person/BANK/sample@upi/Paid',
        'is_expense': True,
    }
    await mongo_db.transactions.insert_many([
        {**base, '_id': 'new-debit', 'date': '2026-10-05',
         'description': 'UPI/412345678901/Payment to SAMPLE@upi', 'payee_id': 'UPI/412345678901'},
        {**base, '_id': 'credit', 'date': '2026-10-04', 'is_expense': False,
         'description': base['description'].replace('/DR/', '/CR/')},
        {**base, '_id': 'old-debit', 'date': '2026-09-01'},
        {**base, '_id': 'foreign', 'date': '2026-10-06', 'user_id': ObjectId()},
    ])
    first = client.get('/transactions/review?group_upi=true&limit=1', headers=auth_headers).json()
    assert first['unit_total'] == 2 and first['total'] == 3
    assert [row['transaction_id'] for row in first['transactions']] == ['new-debit', 'old-debit']
    assert first['transactions'][0]['review_payee_label'] == 'Sample Person'
    second = client.get('/transactions/review?group_upi=true&limit=1&offset=1', headers=auth_headers).json()
    assert [row['transaction_id'] for row in second['transactions']] == ['credit']

    from app.services.transaction_review_service import refresh_review_dependents
    refresh = AsyncMock(wraps=refresh_review_dependents)
    monkeypatch.setattr('app.services.transaction_review_service.refresh_review_dependents', refresh)
    monkeypatch.setattr('app.api.routes.risk_profile.recompute_profile_from_statements', AsyncMock())
    def correct(ids, category='Rent'):
        return client.post('/transactions/categorize/correct-batch', headers=auth_headers, json={
            'changes': [{'transaction_id': id, 'corrected_category': category} for id in ids],
        })
    assert correct(['new-debit', 'foreign']).status_code == 404
    assert 'manual_category' not in await mongo_db.transactions.find_one({'_id': 'new-debit'})
    assert correct(['new-debit', 'old-debit']).json()['count'] == 2
    assert refresh.await_count == 1
    assert await mongo_db.transactions.count_documents({'user_id': uid, 'manual_category': 'Rent'}) == 2
    assert client.get('/transactions/review?group_upi=true', headers=auth_headers).json()['total'] == 1
    report = client.get('/statements/summary', headers=auth_headers).json()
    assert report['monthly'][-1]['expenditure_by_category'] == {'Rent': 100}
    assert report['monthly'][-1]['total_income'] == 0
    assert correct(['credit'], 'Salary/Income').status_code == 200
    report = client.get('/statements/summary', headers=auth_headers).json()
    assert report['monthly'][-1]['total_income'] == 100
    overview = client.get('/auth/me/financial-overview', headers=auth_headers).json()
    assert overview['monthly'][-1]['total_income'] == 100
    assert overview['monthly'][-1]['total_essential'] == 100

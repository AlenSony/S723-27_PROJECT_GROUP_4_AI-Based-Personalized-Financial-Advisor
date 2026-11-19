import asyncio
from bson import ObjectId


def test_transaction_browsing_requires_auth(client):
    assert client.get('/transactions/categories').status_code == 401
    assert client.get('/transactions?category=Food').status_code == 401


def test_categories_and_pages_are_owner_scoped_and_direction_aware(client, auth_headers, registered_user, mongo_db):
    uid = ObjectId(registered_user[0]['id'])
    async def seed():
        await mongo_db.transactions.insert_many([
            {'_id': 'food-1', 'user_id': uid, 'category': 'Food', 'description': 'Lunch', 'date': '2026-09-01', 'amount': 200, 'is_expense': True},
            {'_id': 'food-2', 'user_id': uid, 'category': 'Food', 'description': 'Dinner', 'date': '2026-10-02', 'amount': 350, 'is_expense': True},
            {'_id': 'refund', 'user_id': uid, 'category': 'Food', 'description': 'Refund', 'date': '2026-10-03', 'amount': 100, 'is_expense': False},
            {'_id': 'rent', 'user_id': uid, 'category': 'Rent', 'description': 'Rent', 'date': '2026-10-01', 'amount': 10000, 'is_expense': True},
            {'_id': 'unknown', 'user_id': uid, 'category': '', 'description': 'Unknown', 'date': '2026-10-01', 'amount': 20, 'is_expense': True},
            {'_id': 'other', 'user_id': ObjectId(), 'category': 'Food', 'description': 'Other owner', 'date': '2026-10-04', 'amount': 999999, 'is_expense': True},
        ])
    asyncio.run(seed())
    response = client.get('/transactions/categories', headers=auth_headers)
    assert response.status_code == 200
    categories = {c['category']: c for c in response.json()['categories']}
    assert response.json()['total'] == 5
    assert categories['Food'] == {'category': 'Food', 'count': 3, 'debits': 550, 'credits': 100}
    assert categories['Uncategorized']['count'] == 1
    first = client.get('/transactions', params={'category': 'Food', 'offset': 0, 'limit': 2}, headers=auth_headers)
    assert first.status_code == 200
    assert first.json()['total'] == 3
    assert [r['transaction_id'] for r in first.json()['transactions']] == ['refund', 'food-2']
    second = client.get('/transactions?category=Food&offset=2&limit=2', headers=auth_headers).json()
    assert [r['transaction_id'] for r in second['transactions']] == ['food-1']
    assert all('user_id' not in row for row in first.json()['transactions'])
    assert client.get('/transactions?category=Missing', headers=auth_headers).json() == {'transactions': [], 'total': 0}
    assert client.get('/transactions?category=Uncategorized', headers=auth_headers).json()['transactions'][0]['transaction_id'] == 'unknown'

    monthly = client.get('/transactions/categories?month=2026-10', headers=auth_headers)
    assert monthly.status_code == 200
    assert monthly.json()['total'] == 4
    assert next(c for c in monthly.json()['categories'] if c['category'] == 'Food') == {
        'category': 'Food', 'count': 2, 'debits': 350, 'credits': 100,
    }
    monthly_food = client.get('/transactions?month=2026-10&category=Food&limit=1', headers=auth_headers)
    assert monthly_food.status_code == 200
    assert monthly_food.json()['total'] == 2
    assert [r['transaction_id'] for r in monthly_food.json()['transactions']] == ['refund']


def test_transaction_page_bounds_are_validated(client, auth_headers):
    assert client.get('/transactions?offset=-1', headers=auth_headers).status_code == 422
    assert client.get('/transactions?limit=101', headers=auth_headers).status_code == 422
    assert client.get('/transactions/categories?month=2026-13', headers=auth_headers).status_code == 422

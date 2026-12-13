import pytest


def test_plan_requires_auth(client):
    assert client.get('/investment-plan').status_code == 401
    assert client.post('/investment-plan', json={}).status_code == 401


def test_save_reload_update_and_account_isolation(client, auth_headers):
    assert client.get('/investment-plan', headers=auth_headers).json() == {'plan': None}
    preferences = {
        'monthly_budget': 12500.50, 'goal_name': 'Home deposit',
        'target_amount': 800000, 'initial_amount': 100000,
        'monthly_sip': 12000, 'months': 48, 'annual_return_pct': 6,
        'monthly_income': 50000, 'annual_income_growth_pct': 5, 'reminder_day': 15,
    }
    response = client.post('/investment-plan', json=preferences, headers=auth_headers)
    assert response.status_code == 200
    saved = response.json()['plan']
    assert saved['updated_at']
    assert {k: saved[k] for k in preferences} == preferences
    assert client.get('/investment-plan', headers=auth_headers).json()['plan'] == saved

    preferences['monthly_budget'] = 9000
    preferences['reminder_day'] = None
    assert client.post('/investment-plan', json=preferences, headers=auth_headers).status_code == 200
    assert client.get('/investment-plan', headers=auth_headers).json()['plan']['monthly_budget'] == 9000
    assert client.get('/investment-plan', headers=auth_headers).json()['plan']['reminder_day'] is None

    other = {'email': 'other-plan@example.com', 'password': 'securepassword123', 'name': 'Other'}
    assert client.post('/auth/register', json=other).status_code == 201
    token = client.post('/auth/login', json=other).json()['access_token']
    other_headers = {'Authorization': f'Bearer {token}'}
    assert client.get('/investment-plan', headers=other_headers).json() == {'plan': None}
    assert client.post('/investment-plan', json={'goal_name': 'Other goal'}, headers=other_headers).status_code == 200
    assert client.get('/investment-plan', headers=auth_headers).json()['plan']['goal_name'] == 'Home deposit'


@pytest.mark.parametrize('invalid', [
    {'monthly_budget': -1}, {'monthly_sip': -1}, {'monthly_sip': 'NaN'},
    {'initial_amount': 'Infinity'}, {'months': 0}, {'months': 601}, {'months': 1.5},
    {'months': True}, {'annual_return_pct': -21}, {'annual_return_pct': 31},
    {'target_amount': 0}, {'goal_name': '   '}, {'goal_name': 'x' * 81},
    {'monthly_income': 0}, {'annual_income_growth_pct': 31},
    {'reminder_day': 29}, {'reminder_day': 1.5},
    {'user_id': 'someone-else'}, {'allocations': [{'asset': 'stock', 'amount': 1000}]},
])
def test_invalid_or_computed_fields_are_not_saved(client, auth_headers, invalid):
    assert client.post('/investment-plan', json=invalid, headers=auth_headers).status_code == 422
    assert client.get('/investment-plan', headers=auth_headers).json() == {'plan': None}


def test_zero_and_negative_return_scenarios_can_be_saved(client, auth_headers):
    for rate in (0, -5):
        response = client.post('/investment-plan', json={
            'monthly_budget': None, 'monthly_sip': 0,
            'target_amount': None, 'annual_return_pct': rate,
        }, headers=auth_headers)
        assert response.status_code == 200
        assert response.json()['plan']['annual_return_pct'] == rate

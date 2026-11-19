"""Opt-in real-Groq/public-market smoke test; ALL account data is synthetic.

Run from backend: .venv/Scripts/python.exe scripts/smoke_test_investment_chat.py
Uses in-memory MongoDB and never opens the production database or local API.
"""
import asyncio
import json
import os
from pathlib import Path
import sys
import uuid
import warnings
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def emit(label, value):
    print(label + ': ' + json.dumps(value, default=str, ensure_ascii=False), flush=True)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / '.env')
    assert os.getenv('GROQ_API_KEY'), 'A configured Groq model is required'
    os.environ.update(MARKET_DATA_DEMO_MODE='false', INVESTMENT_ANALYSIS_DEMO_MODE='false',
                      MARKET_UNIVERSE_SYMBOLS='TCS.NS,INFY.NS,HDFCBANK.NS,TMPV.NS,RELIANCE.NS',
                      MARKET_SCAN_DISABLE_BG='true')
    warnings.filterwarnings('ignore', category=DeprecationWarning)
    from mongomock_motor import AsyncMongoMockClient
    import app.db.mongo as mongo
    mongo._client = AsyncMongoMockClient()
    mongo._database = mongo._client['synthetic_chat_e2e_only']
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.investment_analysis_service import run_market_scan
    from app.services import recommendation_engine as engine
    from app.ml.risk_tolerance_config import TOLERANCE_QUESTIONS
    from bson import ObjectId

    # Observe genuine calls; do not stub the model or change fallback behavior.
    narrations, fallback_calls = [], []
    real_gateway = engine.call_llm_with_fallback
    real_fallback = engine._generate_narrative_fallback
    engine._NARRATIVE_CACHE.clear()

    def observed_gateway(*args, **kwargs):
        response, model = real_gateway(*args, **kwargs)
        content = response.choices[0].message.content
        parsed = json.loads(content or '{}')
        text = parsed.get('narrative') if isinstance(parsed, dict) else None
        assert isinstance(text, str) and text.strip(), 'Model returned no valid narrative'
        narrations.append({'model': model, 'narrative': text.strip()})
        emit('LIVE NARRATION', narrations[-1])
        return response, model

    def observed_fallback(result):
        fallback_calls.append(True)
        return real_fallback(result)

    engine.call_llm_with_fallback = observed_gateway
    engine._generate_narrative_fallback = observed_fallback

    scan = run_market_scan(force=True)
    emit('LIVE PUBLIC MARKET SCAN', {k: scan.get(k) for k in (
        'completed_at', 'candidates_attempted', 'candidates_succeeded', 'candidates_failed', 'is_demo_mode')})
    assert not scan['is_demo_mode'] and scan['candidates_succeeded'] == 5
    client = TestClient(app)  # No lifespan: database remains exclusively in memory.
    password = uuid.uuid4().hex
    registered = client.post('/auth/register', json={
        'email': 'synthetic-chat-e2e@example.test', 'password': password, 'name': 'Synthetic Chat Test'})
    assert registered.status_code == 201, registered.text
    uid = ObjectId(registered.json()['id'])
    login = client.post('/auth/login', json={'email': 'synthetic-chat-e2e@example.test', 'password': password})
    assert login.status_code == 200, login.text
    headers = {'Authorization': 'Bearer ' + login.json()['access_token']}

    async def seed():
        cursor = datetime.now(timezone.utc).date().replace(day=1)
        for _ in range(3):
            cursor = (cursor - timedelta(days=1)).replace(day=1)
            await mongo._database.monthly_summaries.insert_one({
                'user_id': uid, 'month': cursor.strftime('%Y-%m'), 'is_partial_month': False,
                'total_income': 150000, 'salary_income': 150000, 'other_income': 0,
                'total_essential': 25000, 'total_discretionary': 15000,
                'total_recurring_obligation': 10000, 'total_savings': 30000,
                'total_social_transfer': 0, 'total_unclassified': 0,
                'total_unclassified_cash': 0, 'net': 50000,
            })
    asyncio.run(seed())
    answers = {q['id']: max(q['options'], key=lambda option: option[1])[0] for q in TOLERANCE_QUESTIONS}
    payload = {'financial_declaration': {
        'monthly_income': 150000, 'employment_type': 'govt', 'essential_expenses': 25000,
        'monthly_emi': 10000, 'liquid_savings': 400000, 'existing_investments': 500000,
        'dependents': 0, 'has_health_insurance': True, 'has_life_insurance': True, 'age': 30},
        'tolerance_responses': answers,
        'goals': [{'goal_type': 'wealth_growth', 'target_amount': 1200000,
                   'horizon_years': 5, 'may_need_early_withdrawal': False}]}

    def assess():
        response = client.post('/risk-profile/assess', headers=headers, json=payload)
        assert response.status_code == 200, response.text
        profile = response.json()
        emit('SYNTHETIC PROFILE', {k: profile.get(k) for k in (
            'final_category', 'confidence', 'needs_reassessment', 'guidance', 'goals')})
        return profile

    assert assess()['guidance']['status'] == 'plan_goals'
    baseline = client.get('/market-analysis/recommendations', headers=headers)
    assert baseline.status_code == 200, baseline.text
    baseline = baseline.json()
    assert narrations and not fallback_calls, 'Investment narration used a fallback'
    assert baseline['narrative'] == narrations[-1]['narrative']
    assert baseline['risk_category_used'] == 'Moderate', 'Five-year goal cap not enforced'
    assert baseline['allocation']['total_monthly'] > 0

    async def last_tool(conversation_id):
        conv = await mongo._database.chat_conversations.find_one({'_id': conversation_id, 'user_id': uid})
        calls = [m for m in conv['messages'] if m.get('role') == 'tool'
                 and m.get('name') == 'get_investment_recommendations']
        assert calls, 'No investment tool evidence persisted'
        return json.loads(calls[-1]['content'])

    conversation_id = None
    checks = []

    def ask(question, expected_category='Moderate', blocked=False):
        nonlocal conversation_id
        response = client.post('/chat/messages', headers=headers,
                               json={'message': question, 'conversation_id': conversation_id})
        emit('QUESTION', question)
        emit('CHAT', {'status': response.status_code, 'reply': response.json().get('reply'),
                      'tool_calls_used': response.json().get('tool_calls_used')})
        assert response.status_code == 200, response.text
        body = response.json()
        assert 'get_investment_recommendations' in (body.get('tool_calls_used') or []), 'Real model did not invoke investment tool'
        conversation_id = body['conversation_id']
        tool = asyncio.run(last_tool(conversation_id))
        check = {'question': question, 'status': tool.get('recommendation_status'),
                 'filters': tool.get('filters'), 'risk_category': tool.get('risk_category_used'),
                 'picks': [r['symbol'] for r in tool.get('top_recommendations', [])],
                 'scan_completed_at': tool.get('scan_completed_at')}
        emit('TOOL EVIDENCE', check)
        assert tool['risk_category_used'] == expected_category
        assert tool['scan_completed_at'] == scan['completed_at'] and not tool['is_demo_mode']
        assert body['structured_response']['disclaimer_required'] is True
        if blocked:
            assert tool['recommendation_status'] == 'blocked' and not tool['top_recommendations']
            assert not body['structured_response']['key_figures']
            assert 'Investment planning paused' in body['reply']
            assert 'TCS.NS' not in body['reply'] and 'HDFCBANK.NS' not in body['reply']
        else:
            assert tool['recommendation_status'] == 'ready', tool
            assert tool['top_recommendations'], 'No current eligible recommendations returned'
            assert all(r['suitability_status'] in ('suitable', 'caution') for r in tool['top_recommendations'])
        checks.append(check)

    ask('Show technology stocks suited to my risk profile.')
    ask('Should I invest in HDFCBANK.NS? Use my risk profile and current market data.')
    ask('How should I allocate my investable surplus?')

    async def change_unclear_spending(amount):
        await mongo._database.monthly_summaries.update_many(
            {'user_id': uid}, {'$set': {'total_unclassified': amount}})
    asyncio.run(change_unclear_spending(40000))
    assert assess()['guidance']['status'] == 'verify_finances'
    ask('Show technology stocks suited to my risk profile again.', blocked=True)

    asyncio.run(change_unclear_spending(0))
    payload['goals'][0]['horizon_years'] = 1
    payload['goals'][0]['target_amount'] = 120000
    assert assess()['guidance']['status'] == 'plan_goals'
    ask('Show large-cap stocks suited to my profile now.', expected_category='Conservative')
    assert len(narrations) >= 2 and not fallback_calls, 'Narration did not consistently use the model'
    emit('FINAL REPORT', {'synthetic_data_only': True, 'live_model': True,
                          'live_narrations': len(narrations), 'narration_fallbacks': len(fallback_calls),
                          'checks': checks})
    print('PASS: real model, real public market data, synthetic accounts only; no production database connection.', flush=True)


if __name__ == '__main__':
    main()

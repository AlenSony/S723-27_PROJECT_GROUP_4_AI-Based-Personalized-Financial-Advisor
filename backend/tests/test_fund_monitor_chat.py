"""Fund chat and holdings must use current, account-scoped inputs."""
import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.ml.intent_router import is_fund_question
from app.services import chat_service, fund_chat, fund_monitor
from app.services.fund_monitor import monitor
from app.services.fund_recommendations import recommend_funds
from test_mutual_funds import TODAY, MONTHS, PLAN, snapshot, history


def market():
    data = snapshot()
    for f in data["funds"]:
        issuer = {119091: "HDFC", 120389: "Axis", 119110: "HDFC"}.get(f["code"], "Other")
        f.update(name=f"{issuer} {f['category']} Fund", nav=100, return_1y=5, cagr_3y=6, cagr_5y=7)
    return data


def holding(code, units, cost=None):
    return dict(code=code, units=units, cost=cost)


def report(positions, data=None, profile=None, today=TODAY):
    data = data or market()
    mix = recommend_funds(profile or {"final_category": "Conservative"}, MONTHS, PLAN, data, today)
    return monitor(positions, mix, data, today)


def test_rebalance_directs_fresh_money_to_underweight_categories():
    positions = [holding(119110, 90, 8000), holding(120389, 10, 1500)]
    result = report(positions)
    assert result["status"] == "review"
    assert (result["total"], result["cost"], result["gain"]) == (10000, 9500, 500)
    assert [c["actual_pct"] for c in result["categories"]] == [90, 10]
    assert [c["drift"] for c in result["categories"]] == [30, -30]
    assert [c["amount"] for c in result["categories"]] == [0, 5000]
    assert result["unallocated"] == 0
    assert positions[0]["units"] == 90


def test_category_grouping_and_incomplete_cost():
    result = report([holding(119110, 55, 6000), holding(145536, 5), holding(120389, 40)])
    assert result["status"] == "balanced"
    assert result["gain"] is None and result["holdings"][0]["gain"] == -500
    assert [c["amount"] for c in result["categories"]] == [3000, 2000]


def test_at_limit_and_minimum_sip():
    assert report([holding(119110, 65), holding(120389, 35)])["status"] == "review"
    # The post-SIP target is ₹9000 in overnight, leaving only ₹50 to add.
    result = report([holding(119110, 89.5), holding(120389, 10.5)])
    assert result["unallocated"] == 50
    assert sum(c["amount"] for c in result["categories"]) == 4950
    assert result["categories"][0]["amount"] == 0


def test_risk_and_price_guards():
    held = [holding(119063, 100)]
    result = report(held)
    assert result["holdings"][0]["risk_flag"]
    assert result["categories"][-1]["target_pct"] == 0
    assert result["categories"][-1]["amount"] == 0
    assert result["status"] == "review"
    for profile in [{"confidence":"low"}, {"final_category":"Moderate","needs_reassessment":True}]:
        result = report(held, profile=profile)
        assert result["total"] == 10000 and not result["categories"]
        assert result["budget"] is None
    result = report(held, today=TODAY+timedelta(days=3))
    assert result["status"] == "unpriced" and result["total"] is None
    data = market()
    data["funds"] = [x for x in data["funds"] if x["code"] != 119063]
    result = report([*held, holding(119110,50)], data)
    assert result["total"] is None and not result["categories"]


@pytest.fixture
def environment(monkeypatch, mongo_db):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(chat_service, "get_chat_rate_limiter", lambda: MagicMock(acquire=lambda: True))
    monkeypatch.setattr(chat_service, "call_llm_with_fallback", MagicMock(side_effect=AssertionError()))
    monkeypatch.setattr(fund_monitor, "today_ist", lambda: TODAY)
    monkeypatch.setattr(fund_chat, "today_ist", lambda: TODAY)
    profile = AsyncMock(return_value={"final_category":"Conservative"})
    monkeypatch.setattr(fund_monitor, "get_current_risk_profile", profile)
    monkeypatch.setattr(fund_monitor, "get_monthly_summaries", AsyncMock(return_value=MONTHS))
    data = market()
    data["series"] = {str(f["code"]): history() for f in data["funds"]
                      if f["category"] in ("Overnight", "Liquid")}
    asyncio.run(mongo_db.fund_snapshots.insert_one(data))
    return profile


def test_holdings_are_private_and_updates_are_absolute(client, auth_headers, environment):
    path = "/mutual-funds/holdings"
    assert client.get(path).status_code == 401
    assert client.post(path, json=holding(119110, 1)).status_code == 401
    assert client.delete(path+"/119110").status_code == 401
    for bad in (holding(0,1),holding(119110,-1),holding(119110,0),holding(119110,1,-3),
                dict(holding(119110,1), user_id="other"),dict(holding(119110,1), nav=10)):
        assert client.post(path, json=bad, headers=auth_headers).status_code == 422
    for amount in (1,12.5):
        assert client.post(path, json=holding(119110,amount,1000),headers=auth_headers).is_success
    response = client.get(path, headers=auth_headers)
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json()["total"] == 1250
    assert len(response.json()["holdings"]) == 1
    other = dict(email="tracker@example.com",password="securepassword123",name="Other")
    assert client.post("/auth/register",json=other).status_code == 201
    token = client.post("/auth/login",json=other).json()["access_token"]
    other_headers = {"Authorization":f"Bearer {token}"}
    assert client.get(path, headers=other_headers).json()["holdings"] == []
    assert client.delete(path+"/119110",headers=other_headers).is_success
    assert client.get(path, headers=auth_headers).json()["gain"] == 250
    assert client.delete(path+"/119110",headers=auth_headers).is_success
    assert client.get(path, headers=auth_headers).json()["holdings"] == []


def send(client, headers, message, conversation=None):
    response = client.post("/chat/messages",headers=headers,
                           json={"message":message,"conversation_id":conversation})
    assert response.is_success, response.text
    assert response.json()["structured_response"]["fund_action"]
    return response.json()


def test_public_chat_comparisons_fees_and_context(client,auth_headers,environment):
    result = send(client,auth_headers,"Compare HDFC Liquid Fund and Axis Liquid Fund over 5 years")
    attachment = result["structured_response"]["fund_action"]
    assert attachment["codes"] == [119091,120389] and attachment["months"] == 60
    assert "CAGR" in result["reply"]
    history_path = "/chat/conversations/"+result["conversation_id"]
    restored = client.get(history_path,headers=auth_headers).json()["messages"][-1]
    assert restored["structured_response"]["fund_action"] == attachment
    follow = send(client,auth_headers,"Compare these funds",result["conversation_id"])
    assert follow["structured_response"]["fund_action"]["codes"] == [119091,120389]
    fees = send(client,auth_headers,"Which funds have the lowest expense ratios?")
    assert "expense 0.1%" in fees["reply"]
    ter = send(client,auth_headers,"Which mutual funds have the lowest TER?")
    assert ter["structured_response"]["fund_action"]["codes"] == fees["structured_response"]["fund_action"]["codes"]
    assert "choose" in send(client,auth_headers,"Compare two mutual funds")["reply"].lower()
    assert "Choose" in send(client,auth_headers,"Compare HDFC Liquid and Axis Technology Fund")["reply"]
    assert "Net asset value" in send(client,auth_headers,"What is NAV?")["reply"]
    assert "annual cost" in send(client,auth_headers,"What is an expense ratio?")["reply"]
    assert "NAV" in send(client,auth_headers,"What is a SIP?")["reply"]
    replay = send(client,auth_headers,"Backtest ₹2,000 SIP for Axis Liquid Fund for 1 year")
    assert "₹24,000" in replay["reply"]
    missing = send(client,auth_headers,"Backtest ₹2,000 SIP for AMFI 119063 for 1 year")
    assert "complete NAV history" in missing["reply"]
    environment.assert_not_awaited()
    chat_service.call_llm_with_fallback.assert_not_called()


def test_recommendations_goal_check_and_rebalancing_chat(client,auth_headers,environment):
    payload = dict(PLAN.model_dump(),target_amount=800000)
    assert client.post("/investment-plan",headers=auth_headers,json=payload).is_success
    result = send(client,auth_headers,"How should I distribute ₹4,000 across mutual funds?")
    action = result["structured_response"]["fund_action"]
    assert action["split"] == [2400,1600]
    preview = send(client,auth_headers,"How should I split 3000 across mutual funds for my portfolio?")
    assert preview["structured_response"]["fund_action"]["split"] == [1800,1200]
    assert "Conservative" in result["reply"]
    why = send(client, auth_headers, "Why these?", result["conversation_id"])
    assert "ranked first" in why["reply"] and "₹4,000" in why["reply"]
    assert client.get("/investment-plan",headers=auth_headers).json()["plan"]["monthly_sip"] == 5000
    goal = send(client,auth_headers,"Can I achieve my retirement goal with my current SIP?")
    assert "gap" in goal["reply"] and "₹200,000" in goal["reply"] and "Education" in goal["reply"]
    assert "no saved retirement goal" in goal["reply"]
    replay = send(client,auth_headers,"Backtest my SIP mix for 1 year")
    assert replay["structured_response"]["fund_action"]["split"] == [3000,2000]
    assert "₹60,000" in replay["reply"]
    assert client.post("/mutual-funds/holdings",json=holding(119110,100),headers=auth_headers).is_success
    review = send(client,auth_headers,"Rebalance my mutual fund portfolio")
    assert "₹10,000" in review["reply"] and "₹5,000" in review["reply"]
    assert review["structured_response"]["fund_action"]["kind"] == "monitor"
    status = client.get("/mutual-funds/recommendations", headers=auth_headers).json()
    assert status["holdings_status"] == "review" and "holdings" not in status
    environment.return_value = dict(final_category="Aggressive",confidence="low")
    blocked = send(client,auth_headers,"Which mutual funds suit my risk profile?")
    assert "paused" in blocked["reply"]
    assert blocked["structured_response"]["fund_action"]["codes"] == []
    chat_service.call_llm_with_fallback.assert_not_called()


def test_unexpected_validation_errors_are_private(monkeypatch):
    monkeypatch.setattr(fund_chat, "latest_snapshot", AsyncMock(side_effect=ValueError("private data")))
    result = asyncio.run(fund_chat.fund_reply("Compare mutual funds", "id", None))
    assert "private data" not in str(result)


@pytest.mark.parametrize(("text", "expected"), [
    ("sip for 3 years", None),
    ("invest 5000 in mutual funds", 5000),
    ("distribute 2.5k across funds", 2500),
    ("₹5 lakh goal with ₹2,000 monthly", 2000),
    ("backtest rs. 500 sip", 500),
])
def test_monthly_sip_amount(text, expected):
    assert fund_chat._amount(text) == expected


@pytest.mark.parametrize("query",["Compare HDFC Bank vs TCS","Build an emergency fund","Which ETF performed best?"])
def test_other_topics_stay_out_of_fund_chat(query):
    assert not is_fund_question(query)

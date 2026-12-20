"""Investment chat uses current, owner-scoped and risk-gated market results."""
import json
import threading
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId

from app.ml.chat_tools import get_investment_recommendations, TOOL_SCHEMAS
from app.ml.intent_router import classify_intent, extract_slots, Intent
from app.services.investment_chat import (
    InvestmentFilters, build_investment_tool_result, build_investment_chat_response,
)
from app.services.recommendation_engine import generate_recommendations
from test_chat_service import mock_chat_deps


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def market_result(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    candidates = [
        {"symbol": "TCS.NS", "name": "Tata Consultancy Services", "opportunity_score": 85,
         "risk_level": "low", "sector": "Technology", "bucket": "Large-Cap Equity"},
        {"symbol": "HDFCBANK.NS", "name": "HDFC Bank", "opportunity_score": 80,
         "risk_level": "moderate", "sector": "Financial Services", "bucket": "Large-Cap Equity"},
        {"symbol": "RISKY.NS", "name": "Risky Company", "opportunity_score": 99,
         "risk_level": "very_high", "sector": "Technology", "bucket": "Mid/Small-Cap Equity"},
    ]
    summaries = [{"month": m, "total_income": 100000, "total_essential": 20000,
                  "total_recurring_obligation": 10000, "total_discretionary": 15000,
                  "total_savings": 30000, "is_partial_month": False}
                 for m in ("2026-08", "2026-09", "2026-10")]
    result = generate_recommendations(str(ObjectId()), summaries,
                                      {"final_category": "Moderate", "confidence": "high"},
                                      candidates, [])
    result["scan_completed_at"] = "2026-11-19T08:00:00+00:00"
    return result


@pytest.mark.parametrize("text", [
    "Show technology stocks suited to my risk profile",
    "Which stocks should I invest in?", "Compare stocks for my portfolio",
    "How should I allocate my investable surplus?", "Should I invest in TCS.NS?",
    "Show large-cap investment recommendations",
    "Recommend a mutual fund for my retirement goal",
    "Which of those should I buy?",
    "Show me stocks based on my income",
])
def test_investment_requests_route_to_investment_tool(text):
    slots = extract_slots(text, "2026-10")
    assert classify_intent(text, slots).intent == Intent.INVESTMENT_RECOMMENDATIONS


@pytest.mark.parametrize("text", ["What is an ETF?", "What is a stock?", "Compare spending in June and July"])
def test_literacy_and_spending_are_not_forced_to_investment_tool(text):
    assert classify_intent(text, extract_slots(text, "2026-10")).intent != Intent.INVESTMENT_RECOMMENDATIONS


@pytest.mark.parametrize("text,intent", [
    ("What are the highest profitable stocks right now?", Intent.MARKET_RESEARCH),
    ("Highest profitable stocks right now", Intent.MARKET_RESEARCH),
    ("Show the top 3 Nifty stocks today", Intent.MARKET_RESEARCH),
    ("Compare TCS.NS and INFY.NS for me", Intent.MARKET_RESEARCH),
    ("Compare TCS and Infosys", Intent.MARKET_RESEARCH),
    ("What is the price of TCS?", Intent.MARKET_RESEARCH),
    ("Should I buy TCS?", Intent.INVESTMENT_RECOMMENDATIONS),
    ("What is an ETF?", Intent.INVESTMENT_EDUCATION),
    ("How do I invest in mutual funds?", Intent.INVESTMENT_EDUCATION),
    ("How do stock price gains differ from company profits?", Intent.INVESTMENT_EDUCATION),
])
def test_general_investment_question_routes(text, intent):
    assert classify_intent(text, extract_slots(text, "2026-10")).intent == intent


@pytest.mark.anyio
async def test_public_ranking_skips_profile_and_uses_one_market_session(mock_chat_deps, monkeypatch):
    from app.services import chat_service, market_research_chat

    def row(symbol, move, date="2026-12-11", sector="Technology"):
        return {"symbol": symbol, "name": symbol, "price_change_pct": move,
                "price_change_period": "1D", "data_timestamp": f"{date}T10:00:00Z",
                "sector": sector}

    scan = AsyncMock(return_value={
        "candidates": [
            row("INFY.NS", 2.5), row("TCS.NS", 4.5), row("NEGATIVE.NS", -2),
            row("OLD.NS", 10.0, date="2026-12-10"), row("ETF.NS", 25.0, sector="Midcap ETF"),
        ],
        "completed_at": "2026-12-12T06:20:01+00:00",
        "is_demo_mode": True,
        "is_stale": True,
    })
    monkeypatch.setattr(market_research_chat, "get_latest_scan_snapshot", scan)
    transactions = AsyncMock(side_effect=AssertionError("Private transaction read"))
    agent = AsyncMock(side_effect=AssertionError("Personal recommendations tool"))
    monkeypatch.setattr(chat_service, "get_user_transactions", transactions)
    monkeypatch.setattr("app.agents.investment_agent.run_investment_agent", agent)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    response = await chat_service.handle_chat_message(
        "owner", "What are the highest profitable stocks right now?", None, None,
    )

    reply = response["reply"]
    assert reply.index("TCS.NS") < reply.index("INFY.NS")
    assert "+4.50% price change" in reply
    assert "11 Dec 2026 IST" in reply and "12 Dec 2026 at 11:50 IST" in reply
    assert "Demo data" in reply and "cached market data" in reply
    assert all(symbol not in reply for symbol in ("OLD.NS", "ETF.NS", "NEGATIVE.NS"))
    assert "Investment planning paused" not in reply
    scan.assert_awaited_once_with(force=False)
    transactions.assert_not_awaited()
    agent.assert_not_awaited()
    mock_chat_deps["llm_call"].assert_not_called()
    persisted = mock_chat_deps["create_conv"].call_args.args[1]
    assert persisted[-1]["content"] == reply


@pytest.mark.anyio
async def test_investment_education_uses_no_financial_tools(mock_chat_deps, monkeypatch):
    from app.services import chat_service

    transactions = AsyncMock(side_effect=AssertionError("Private transaction read"))
    monkeypatch.setattr(chat_service, "get_user_transactions", transactions)
    answer = {"summary": "An ETF is a fund that trades on an exchange."}
    message = SimpleNamespace(tool_calls=None, content=json.dumps(answer))
    llm = mock_chat_deps["llm_call"]
    llm.return_value = (SimpleNamespace(choices=[SimpleNamespace(message=message)]), "test-model")

    result = await chat_service.handle_chat_message("owner", "What is an ETF?", None, None)

    assert result["reply"] == answer["summary"]
    assert result["tool_calls_used"] is None
    llm.assert_called_once()
    assert llm.call_args.kwargs["tools"] is None
    transactions.assert_not_awaited()


@pytest.mark.anyio
async def test_market_research_respects_ticker_sector_and_metric(mock_chat_deps, monkeypatch):
    from app.services import chat_service, market_research_chat

    rows = [
        {"symbol": "TCS.NS", "name": "Tata Consultancy Services Ltd", "sector": "Information Technology",
         "latest_price": 3200, "price_change_pct": 3, "price_change_period": "1D", "opportunity_score": 70},
        {"symbol": "INFY.NS", "name": "Infosys Ltd", "sector": "Technology",
         "latest_price": 1500, "price_change_pct": 2, "price_change_period": "1D", "opportunity_score": 90},
        {"symbol": "SBIN.NS", "name": "State Bank of India", "sector": "Financial Services",
         "latest_price": 800, "price_change_pct": 6, "price_change_period": "1D", "opportunity_score": 95},
    ]
    monkeypatch.setattr(
        market_research_chat, "get_latest_scan_snapshot", AsyncMock(return_value={"candidates": rows}),
    )
    monkeypatch.setattr(
        market_research_chat, "get_cached_scan_snapshot", AsyncMock(return_value={"candidates": rows}),
    )
    comparison = await chat_service.handle_chat_message("owner", "Compare TCS and Infosys", None, None)
    assert "TCS.NS" in comparison["reply"] and "INFY.NS" in comparison["reply"]
    assert "SBIN.NS" not in comparison["reply"]
    assert comparison["structured_response"]["stock_comparison"] == {
        "symbols": ["TCS.NS", "INFY.NS"], "period": "3mo",
    }
    sector_ranking = await chat_service.handle_chat_message(
        "owner", "Top 1 technology stock by opportunity score today", None, None,
    )
    assert "INFY.NS" in sector_ranking["reply"] and "90.0/100" in sector_ranking["reply"]
    assert "TCS.NS" not in sector_ranking["reply"] and "SBIN.NS" not in sector_ranking["reply"]
    mock_chat_deps["llm_call"].assert_not_called()


def test_chat_api_persists_comparison_attachment_and_checks_tickers(client, auth_headers, monkeypatch):
    from app.services import market_research_chat

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(
        market_research_chat, "get_cached_scan_snapshot", AsyncMock(return_value={"candidates": []}),
    )
    response = client.post(
        "/chat/messages", headers=auth_headers,
        json={"message": "TCS vs Infosys over the past year"},
    )
    assert response.status_code == 200
    body = response.json()
    attachment = {"symbols": ["TCS.NS", "INFY.NS"], "period": "1y"}
    assert body["structured_response"]["stock_comparison"] == attachment
    history = client.get(f"/chat/conversations/{body['conversation_id']}", headers=auth_headers)
    assert history.status_code == 200
    assert history.json()["messages"][-1]["structured_response"]["stock_comparison"] == attachment
    questions = body["structured_response"]["follow_up_questions"]
    assert questions == ["What does the stock comparison chart measure?"]
    explanation = client.post(
        "/chat/messages", headers=auth_headers,
        json={"message": questions[0], "conversation_id": body["conversation_id"]},
    )
    assert explanation.status_code == 200
    assert "first trading date" in explanation.json()["reply"]
    assert explanation.json()["structured_response"]["follow_up_questions"] == []

    unknown = client.post(
        "/chat/messages", headers=auth_headers,
        json={"message": "Compare TCS.NS, INFY.NS, and UNKNOWN.NS."},
    )
    assert unknown.status_code == 200
    assert unknown.json()["structured_response"]["stock_comparison"] is None
    assert "check the symbol" in unknown.json()["reply"].lower()


@pytest.mark.parametrize("filters,expected", [
    ({"symbols": ["TCS"]}, ["TCS.NS"]),
    ({"query": "tata"}, ["TCS.NS"]),
    ({"sector": "Information Technology"}, ["TCS.NS"]),
    ({"sector": "banking"}, ["HDFCBANK.NS"]),
    ({"asset_class": "Large-Cap Equity", "limit": 1}, ["TCS.NS"]),
    ({"risk_level": "low"}, ["TCS.NS"]),
    ({"risk_level": "very_high"}, []),
    ({"symbols": ["RISKY.NS"]}, []),
    ({"query": "not in this scan"}, []),
])
def test_filters_narrow_eligible_picks_without_relaxing_risk(market_result, filters, expected):
    result = build_investment_tool_result(market_result, InvestmentFilters(**filters))
    assert [r["symbol"] for r in result["top_recommendations"]] == expected
    assert result["recommendation_status"] == ("ready" if expected else "no_matches")
    assert market_result["recommendations"]  # filtering must not mutate shared cache


@pytest.mark.parametrize("cause", ["verification", "no_profile", "no_financial_data", "no_surplus"])
def test_blocked_plans_never_reuse_ranked_picks(market_result, cause):
    if cause == "verification":
        market_result["warnings"] = ["Investment planning paused: verify your income."]
    elif cause == "no_profile":
        market_result["has_risk_profile"] = False
    elif cause == "no_financial_data":
        market_result["surplus"]["sufficient_data"] = False
    else:
        market_result["allocation"]["total_monthly"] = 0
    result = build_investment_tool_result(market_result, InvestmentFilters())
    rendered = build_investment_chat_response(result)
    assert result["recommendation_status"] == "blocked"
    assert result["top_recommendations"] == []
    assert "TCS.NS" not in rendered["summary"]
    assert rendered["key_figures"] == []
    assert rendered["disclaimer_required"] is True


def test_render_preserves_constraints_freshness_scores_and_rupees(market_result):
    market_result["is_demo_mode"] = True
    market_result["is_stale"] = True
    market_result["warnings"] = ["Goal risk limit: use the shorter horizon."]
    result = build_investment_tool_result(market_result, InvestmentFilters(symbols=["TCS"]))
    response = build_investment_chat_response(result)
    assert "DEMO MODE" in response["summary"]
    assert "cached market snapshot" in response["summary"]
    assert market_result["scan_completed_at"] in response["summary"]
    assert "Goal risk limit" in response["summary"]
    assert "TCS.NS" in response["summary"]
    assert "RISKY.NS" not in response["summary"]
    assert "₹30,000.00" in response["key_figures"][1]["value"]
    assert "Monthly allocation" in response["summary"]
    assert market_result["disclaimer"] in response["summary"]


def test_investment_schema_has_filters_and_hides_user_identity():
    schema = next(s["function"] for s in TOOL_SCHEMAS if s["function"]["name"] == "get_investment_recommendations")
    assert "user_id" not in schema["parameters"]["properties"]
    assert {"symbols", "query", "sector", "asset_class", "limit"} <= schema["parameters"]["properties"].keys()


@pytest.mark.anyio
async def test_tool_calls_agent_for_authenticated_owner_and_handles_failure(market_result, monkeypatch):
    agent = AsyncMock(return_value=market_result)
    monkeypatch.setattr("app.agents.investment_agent.run_investment_agent", agent)
    result = await get_investment_recommendations("owner", sector="IT", limit=1)
    agent.assert_awaited_once_with("owner")
    assert result["top_recommendations"][0]["symbol"] == "TCS.NS"
    assert (await get_investment_recommendations("owner", limit=100))["recommendation_status"] == "invalid_request"
    agent.side_effect = RuntimeError("private database details")
    failure = await get_investment_recommendations("owner")
    assert failure["recommendation_status"] == "unavailable"
    assert "private" not in json.dumps(failure)


def _llm_tool_response(arguments):
    tool = MagicMock()
    tool.id = "investment-call"
    tool.function.name = "get_investment_recommendations"
    tool.function.arguments = json.dumps(arguments)
    message = MagicMock(tool_calls=[tool], content=None)
    message.model_dump.return_value = {
        "role": "assistant", "tool_calls": [{"id": tool.id, "type": "function",
            "function": {"name": tool.function.name, "arguments": tool.function.arguments}}],
    }
    return SimpleNamespace(choices=[SimpleNamespace(message=message)]), "test-model"


@pytest.mark.anyio
@pytest.mark.parametrize("blocked", [False, True])
async def test_chat_uses_this_turns_tool_instead_of_old_picks(market_result, mock_chat_deps, monkeypatch, blocked):
    from app.services import chat_service
    monkeypatch.setattr(chat_service, "get_user_transactions", AsyncMock(return_value=[]))
    # Resume an existing conversation with the retired prompt and stale picks.
    mock_chat_deps["get_conv"].return_value = {"_id": "existing", "messages": [
        {"role": "system", "content": "NEVER recommend a specific product or fund"},
        {"role": "assistant", "content": "Buy OLD.NS now"},
    ]}
    if blocked:
        market_result["warnings"] = ["Investment planning paused: update your assessment."]
    agent = AsyncMock(return_value=market_result)
    monkeypatch.setattr("app.agents.investment_agent.run_investment_agent", agent)
    mock_chat_deps["llm_call"].return_value = _llm_tool_response({"sector": "IT", "limit": 1, "user_id": "attacker"})
    response = await chat_service.handle_chat_message("owner", "Show technology stocks suited to my risk profile", "existing", None)
    agent.assert_awaited_once_with("owner")
    assert response["tool_calls_used"] == ["get_investment_recommendations"]
    assert "OLD.NS" not in response["reply"]
    assert ("TCS.NS" in response["reply"]) is not blocked
    assert ("Investment planning paused" in response["reply"]) is blocked
    call = mock_chat_deps["llm_call"].call_args.kwargs
    assert call["tool_choice"]["function"]["name"] == "get_investment_recommendations"
    assert len(call["messages"]) == 2
    assert "Extract the investment filters" in call["messages"][0]["content"]
    assert call["messages"][1]["content"] == "Show technology stocks suited to my risk profile"
    assert "OLD.NS" not in json.dumps(call["messages"])
    assert [schema["function"]["name"] for schema in call["tools"]] == ["get_investment_recommendations"]
    assert response["structured_response"]["disclaimer_required"] is True
    persisted = mock_chat_deps["append_msg"].call_args.args[2]
    assert any(m["role"] == "tool" for m in persisted)


@pytest.mark.anyio
async def test_ignored_tool_choice_cannot_produce_invented_picks(mock_chat_deps, monkeypatch):
    from app.services import chat_service
    monkeypatch.setattr(chat_service, "get_user_transactions", AsyncMock(return_value=[]))
    message = SimpleNamespace(tool_calls=None, content=json.dumps({"summary": "Buy INVENTED.NS", "disclaimer_required": False}))
    mock_chat_deps["llm_call"].return_value = (SimpleNamespace(choices=[SimpleNamespace(message=message)]), "test-model")
    response = await chat_service.handle_chat_message("owner", "Which stocks should I invest in?", None, None)
    assert "INVENTED" not in response["reply"]
    assert "couldn't verify" in response["reply"]


@pytest.mark.anyio
async def test_allocation_followup_extracts_filters_without_old_financial_context(market_result, mock_chat_deps, monkeypatch):
    from app.services import chat_service
    monkeypatch.setattr(chat_service, "get_user_transactions", AsyncMock(return_value=[]))
    mock_chat_deps["get_conv"].return_value = {"_id": "existing", "messages": [
        {"role": "system", "content": chat_service.SYSTEM_PROMPT},
        {"role": "user", "content": "Show technology stocks"},
        {"role": "tool", "name": "get_investment_recommendations", "content": '{"old_income":987654,"old_risk":"Aggressive"}'},
        {"role": "assistant", "content": "An old allocation"},
    ]}
    agent = AsyncMock(return_value=market_result)
    monkeypatch.setattr("app.agents.investment_agent.run_investment_agent", agent)
    mock_chat_deps["llm_call"].return_value = _llm_tool_response({})
    question = "How should I allocate my investable surplus?"
    response = await chat_service.handle_chat_message("owner", question, "existing", None)
    agent.assert_awaited_once_with("owner")
    request = mock_chat_deps["llm_call"].call_args.kwargs
    assert len(request["messages"]) == 2
    assert request["messages"][1] == {"role": "user", "content": question}
    assert "987654" not in json.dumps(request["messages"])
    assert "old_risk" not in json.dumps(request["messages"])
    assert "no filters" in request["messages"][0]["content"]
    assert "Monthly allocation" in response["reply"]


@pytest.mark.anyio
async def test_api_and_chat_agent_share_cache_and_offload_sync_work(market_result, client, auth_headers, registered_user, monkeypatch):
    from app.services import personalized_recommendations_service as service
    from app.agents.investment_agent import run_investment_agent
    owner = registered_user[0]["id"]
    loop_thread = threading.get_ident()
    worker_threads = []
    def generate(**kwargs):
        worker_threads.append(threading.get_ident())
        result = deepcopy(market_result)
        result["user_id"] = kwargs["user_id"]
        return result
    monkeypatch.setattr(service, "get_current_risk_profile", AsyncMock(return_value={"final_category": "Moderate"}))
    monkeypatch.setattr(service, "get_monthly_summaries", AsyncMock(return_value=[]))
    monkeypatch.setattr(service, "get_latest_scan_snapshot", AsyncMock(return_value={"candidates": [], "completed_at": market_result["scan_completed_at"]}))
    monkeypatch.setattr(service, "get_market_data_provider", lambda: SimpleNamespace(get_history=lambda *args: ([], "INR")))
    monkeypatch.setattr(service, "generate_recommendations", generate)
    from_agent = await run_investment_agent(owner)
    from_api = client.get("/market-analysis/recommendations", headers=auth_headers)
    assert from_api.status_code == 200
    assert from_api.json() == from_agent
    assert len(worker_threads) == 1
    assert worker_threads[0] != loop_thread


@pytest.mark.anyio
async def test_recommendations_cache_follows_market_snapshot(market_result, monkeypatch):
    from app.services import personalized_recommendations_service as service

    owner = str(ObjectId())
    scan = {"candidates": [], "completed_at": "2026-11-19T08:00:00+00:00"}
    monkeypatch.setattr(service, "get_current_risk_profile", AsyncMock(return_value=None))
    monkeypatch.setattr(service, "get_monthly_summaries", AsyncMock(return_value=[]))
    monkeypatch.setattr(service, "get_latest_scan_snapshot", AsyncMock(return_value=scan))
    monkeypatch.setattr(
        service, "get_market_data_provider",
        lambda: SimpleNamespace(get_history=lambda *args: ([], "INR")),
    )
    generate = MagicMock(
        side_effect=lambda **kwargs: dict(deepcopy(market_result), user_id=kwargs["user_id"]),
    )
    monkeypatch.setattr(service, "generate_recommendations", generate)

    old = await service.get_personalized_recommendations(owner)
    assert await service.get_personalized_recommendations(owner) == old
    assert generate.call_count == 1

    scan["is_stale"] = True
    stale = await service.get_personalized_recommendations(owner)
    assert stale["is_stale"] is True
    assert stale["scan_completed_at"] == old["scan_completed_at"]
    assert generate.call_count == 2

    scan.update(completed_at="2026-11-20T08:00:00+00:00", is_stale=False)
    updated = await service.get_personalized_recommendations(owner)
    assert updated["scan_completed_at"] == scan["completed_at"]
    assert updated["is_stale"] is False
    assert generate.call_count == 3

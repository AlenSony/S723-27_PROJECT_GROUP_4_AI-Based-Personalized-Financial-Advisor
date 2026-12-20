"""Exercise real async entry points with synchronous, deliberately slow narrators."""

import asyncio
import json
import threading
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId

from test_chat_service import mock_chat_deps


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def assert_responsive(invoke, install, value):
    loop_thread = threading.get_ident()
    entered = threading.Event()
    release = threading.Event()
    worker_threads = []

    def slow(**kwargs):
        worker_threads.append(threading.get_ident())
        entered.set()
        # Bound the wait so regressions fail without hanging the suite.
        release.wait(2)
        return value

    install(slow)
    task = asyncio.create_task(invoke())
    try:
        async with asyncio.timeout(3):
            while not entered.is_set():
                await asyncio.sleep(0)
        # If slow ran on the event loop it would have timed out before we got here.
        assert not task.done()
        assert len(worker_threads) == 1
        assert worker_threads[0] != loop_thread
    finally:
        release.set()
        await task


@pytest.mark.anyio
@pytest.mark.parametrize("phase", ["tools", "final"])
async def test_chat_llm_does_not_block_event_loop(mock_chat_deps, monkeypatch, phase):
    from app.services import chat_service as service

    message = MagicMock(tool_calls=None, content=json.dumps({"summary": "Safe response"}))
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    if phase == "final":
        monkeypatch.setattr(service, "TOOL_SCHEMAS", [])
    monkeypatch.setattr(service, "get_user_transactions", AsyncMock(return_value=[]))
    await assert_responsive(
        lambda: service.handle_chat_message(str(ObjectId()), "Review my spending", None, None),
        lambda slow: monkeypatch.setattr(service, "call_llm_with_fallback", slow),
        (response, "test-model"),
    )


@pytest.mark.anyio
@pytest.mark.parametrize("recompute", [False, True])
async def test_risk_narration_does_not_block_event_loop(monkeypatch, recompute):
    from app.api.routes import risk_profile as route
    from app.models.user import UserOut

    user = UserOut(id=str(ObjectId()), email="test@example.com", name="Test", created_at=datetime.now(timezone.utc))
    if recompute:
        monkeypatch.setattr(route, "get_current_risk_profile", AsyncMock(return_value={"tolerance_responses": {}}))
        invoke = lambda: route.recompute_profile_from_statements(user.id)
    else:
        invoke = lambda: route.assess_risk_profile(route.RiskAssessRequest(), user)
    await assert_responsive(invoke,
        lambda slow: monkeypatch.setattr(route, "generate_risk_explanation", slow), "Explanation")


@pytest.mark.anyio
async def test_scheme_narration_does_not_block_event_loop(monkeypatch):
    from app.agents.loan_based_recommendation_agent import loan_recommendation as route
    from app.agents.loan_based_recommendation_agent import scheme_synthesis

    schemes = [{"institution": "Test Bank", "product_name": "Personal", "loan_type": "personal",
                "interest_rate": 0, "emi": 100, "total_cost": 1200}]
    monkeypatch.setattr(route, "_get_affordable_scheme_result", AsyncMock(return_value=(
        {"schemes": schemes, "available_schemes": schemes, "message": "Eligible", "verdict": "recommended"},
        {"monthly_reliable_income": 10000, "existing_fixed_obligations": 0})))
    await assert_responsive(
        lambda: route.get_loan_schemes(route.SchemeRecommendationRequest(loan_type="personal", loan_amount=1000, tenure_months=12), SimpleNamespace(id=str(ObjectId()))),
        lambda slow: monkeypatch.setattr(scheme_synthesis, "synthesize_loan_schemes", slow),
        ("Comparison", schemes),
    )

from datetime import date, datetime, timezone
from bson import ObjectId

import pytest

from app.api.routes.risk_profile import _extract_financial_inputs
from app.db.risk_profile_repository import normalize_legacy_profile_doc
from app.ml.financial_evidence import recent_statement_months
from app.ml.risk_profiler import build_risk_profile


@pytest.fixture
def anyio_backend():
    return "asyncio"


def summary(month, **changes):
    return {"month": month, "total_income": 50000, "total_essential": 20000,
            "total_recurring_obligation": 5000, "net": 30000, "total_savings": 5000,
            "total_unclassified": 0, "total_unclassified_cash": 0, **changes}


def test_evidence_window_skips_partial_future_duplicate_and_invalid_months():
    rows = [summary(month) for month in ("2026-04", "2026-05", "2026-06", "2026-07", "2026-07", "2026-11")]
    rows += [summary("2026-08", total_income=float("nan")),
             summary("2026-09", is_partial_month=True), summary("2026-10", total_essential=None),
             summary("bad")]
    selected, coverage = recent_statement_months(rows, today=date(2026, 11, 18))
    assert [row["month"] for row in selected] == ["2026-05", "2026-06", "2026-07"]
    assert coverage["status"] == "current"
    assert recent_statement_months(rows[:1], today=date(2026, 11, 18))[1]["status"] == "stale"
    assert recent_statement_months([rows[3], rows[4]], today=date(2026, 11, 18))[1]["status"] == "insufficient"


@pytest.mark.parametrize(("cash", "expenses", "unknown", "declared_income", "status"), [
    (100000, 30000, 0, 50000, "adjust_goals"),
    (100000, 49000, 0, 50000, "cash_flow_first"),
    (10000, 30000, 0, 50000, "build_reserves"),
    (100000, 30000, 12000, 50000, "verify_finances"),
    (100000, 30000, 0, 90000, "verify_finances"),
])
def test_guidance_reflects_cash_flow_goals_and_confidence(recent_complete_months, cash, expenses, unknown, declared_income, status):
    inputs = _extract_financial_inputs([
        summary(month, net=expenses, total_unclassified=unknown) for month in recent_complete_months
    ])
    profile = build_risk_profile("user", {}, inputs,
        {"monthly_income": declared_income, "liquid_savings": cash},
        [{"goal_type": "education", "target_amount": 120000, "horizon_years": 1},
         {"goal_type": "home", "target_amount": 240000, "horizon_years": 2}])
    guidance = profile["guidance"]
    assert guidance["status"] == status
    assert guidance["combined_monthly_goal_need"] == 20000
    assert guidance["monthly_cash_surplus"] == (None if status == "verify_finances" else 45000 - expenses)
    assert profile["goals"][0]["effective_category"] == "Conservative"


def test_saved_guidance_loses_confidence_when_statements_age_out():
    profile = normalize_legacy_profile_doc({
        "confidence": "medium", "next_reassessment_due": datetime(2099, 1, 1, tzinfo=timezone.utc),
        "evidence": {"statement_coverage": {"status": "current", "months": ["2000-01"]},
                     "monthly_cash_surplus": 15000, "emergency_fund_months": 6},
    })
    assert profile["confidence"] == "low"
    assert profile["guidance"]["statement_coverage"]["status"] == "stale"
    assert profile["guidance"]["monthly_cash_surplus"] is None


def test_overdue_assessment_withholds_guidance_even_with_recent_statements(recent_complete_months):
    profile = normalize_legacy_profile_doc({
        "confidence": "medium", "next_reassessment_due": datetime(2000, 1, 1, tzinfo=timezone.utc),
        "evidence": {"statement_coverage": {"status": "current", "months": recent_complete_months[-3:]},
                     "monthly_cash_surplus": 15000, "emergency_fund_months": 6},
    })
    assert profile["needs_reassessment"]
    assert profile["guidance"]["status"] == "verify_finances"
    assert profile["guidance"]["monthly_cash_surplus"] is None


@pytest.mark.anyio
async def test_stale_history_cannot_recommend_loans(client, auth_headers, registered_user, mongo_db):
    from app.ml.chat_tools import get_loan_schemes_tool

    user_id = registered_user[0]["id"]
    await mongo_db.monthly_summaries.insert_many([
        {**summary(month), "user_id": ObjectId(user_id)}
        for month in ("2000-01", "2000-02", "2000-03")
    ])
    await mongo_db.loan_schemes.insert_one({
        "loan_type": "personal", "institution": "Bank", "product_name": "Personal",
        "interest_rate_min": 0, "interest_rate_max": 0,
    })
    response = client.get("/loan-recommendation/all-schemes?loan_type=personal&loan_amount=10000&tenure_months=12",
                          headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["verdict"] == "insufficient_data"
    assert response.json()["schemes"] == []
    chat = await get_loan_schemes_tool(user_id, "personal", 10000, 12)
    assert chat["recommended_schemes"] == []

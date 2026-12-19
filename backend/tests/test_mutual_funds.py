import asyncio
from datetime import date, timedelta

import httpx
import pytest

from app.services import fund_monitor
from app.api.routes.investment_plan import PlanPreferences
from app.services import fund_data
from app.services.fund_data import SCHEMES, SNAPSHOT, monthly_terms, nav_metrics
from app.services.fund_recommendations import MIX, rank_category, recommend_funds

TODAY = date(2026, 12, 18)
DAY = TODAY.isoformat()
PLAN = PlanPreferences(months=120, monthly_sip=5000, goal_name="Education")
MONTHS = [dict(total_income=50000, total_essential=10000, total_savings=10000)] * 6
TERMS = "Minimum amount: SIP - Monthly = Rs. 500 | In multiples of: Re. 1/- | Minimum instalments: SIP Monthly - 6"


def snapshot():
    funds = []
    for i, (code, (isin, category)) in enumerate(SCHEMES.items()):
        risk = {"Nifty 50 index": "Very High", "Flexi cap": "Very High",
                "Conservative hybrid": "Moderately High", "Money market": "Moderate"}.get(category, "Low")
        funds.append(dict(code=code, isin=isin, category=category, amc=str(i % 3), risk=risk,
                          sip_terms=[(100, 6)], nav_date=DAY, disclosure_date=DAY, expense_date=DAY,
                          expense_pct=0.1 + i / 100, monthly=[0.005 + i / 10000] * 36,
                          drawdown_pct=0.1, history_days=1800))
    return dict(_id=SNAPSHOT, funds=funds, updated=DAY)


def history():
    return [{"date": (TODAY - timedelta(days=i)).isoformat(), "nav": 2000 - i}
            for i in range(1850)]


def test_reader_verifies_identity_and_skips_unknown_terms():
    detail = dict(scheme_code=145536, isin=SCHEMES[145536][0], scheme_plan="Direct",
                  scheme_name="Example Overnight Fund Direct Growth", amc="Example", is_active=True,
                  ter=dict(date=DAY, direct=0.16), ssd=dict(status="filed", terms_sip=TERMS),
                  amfi_daily=dict(riskometer="Low", aum_date=DAY, benchmark="Example"))
    nav = dict(scheme_code=145536, isin=detail["isin"], data=history(), first_available_date="2017-10-01")
    result = fund_data.read_fund(detail, nav, TODAY)
    assert result["sip_terms"] == [(500, 6)]
    assert len(result["monthly"]) == 36
    assert result["drawdown_pct"] == 0
    assert result["return_1y"] == pytest.approx(100 * (2000 / 1635 - 1), abs=0.001)
    for change in [dict(isin="other"), dict(scheme_plan="Regular"), dict(is_active=False),
                   dict(ter=dict(date=DAY, direct=-1)), dict(ssd=dict(status="filed", terms_sip=""))]:
        with pytest.raises(ValueError):
            fund_data.read_fund({**detail, **change}, nav, TODAY)
    with pytest.raises(ValueError):
        fund_data.read_fund(detail, dict(nav, isin="other"), TODAY)


def test_installment_tiers_and_multiples():
    assert monthly_terms(TERMS.replace("Monthly = Rs. 500", "D-25/W-25/M-25/Q-25")) == [(25, 6)]
    tiered = ("Minimum amount: SIP MSIP - Rs. 100 | In multiples of: For SIP Re. 1/- | "
              "Minimum instalments: WSIP and MSIP: between Rs.300 to Rs.499 in value - 20 "
              "between Rs.500 to Rs.999 in value - 12 equal to or greater than Rs 1,000 in value - 6")
    assert monthly_terms(tiered) == [(300, 20), (500, 12), (1000, 6)]
    with pytest.raises(ValueError):
        monthly_terms(TERMS.replace("Re. 1", "Re. 100"))
    with pytest.raises(ValueError):
        monthly_terms(tiered.replace("Rs.499", "Rs.399"))


def test_short_missing_and_invalid_history():
    rows = history()
    assert nav_metrics(rows[:1300], TODAY)["cagr_5y"] is None
    for invalid in (rows[:200], rows[10:], rows[:30] + rows[70:],
                    [dict(rows[0], nav="NaN")] + rows[1:], rows + rows[:1]):
        with pytest.raises(ValueError):
            nav_metrics(invalid, TODAY)


def test_cache_is_daily_and_keeps_previous_snapshot_on_failure(monkeypatch, mongo_db):
    calls = []

    async def download(client, today):
        calls.append(today)
        if len(calls) > 1:
            raise httpx.ReadTimeout("offline")
        return snapshot()

    async def check():
        db = mongo_db.fund_snapshots
        await fund_data.refresh_once(db, TODAY)
        await fund_data.refresh_once(db, TODAY)
        assert calls == [TODAY]
        with pytest.raises(httpx.ReadTimeout):
            await fund_data.refresh_once(db, TODAY + timedelta(days=1))
        assert (await db.find_one({"_id": SNAPSHOT}))["updated"] == DAY

    monkeypatch.setattr(fund_data, "download_snapshot", download)
    asyncio.run(check())


@pytest.mark.parametrize("category", list(MIX))
def test_profile_mixes_and_odd_rupee_totals(category):
    result = recommend_funds(dict(final_category=category), MONTHS,
                             PlanPreferences(months=120, monthly_sip=5003), snapshot(), TODAY)
    assert result["status"] == "ready"
    assert [f["category"] for f in result["funds"]] == list(MIX[category])
    assert sum(f["monthly_amount"] for f in result["funds"]) == 5003
    assert result["remaining"] == 0
    assert all(0 <= f["score"] <= 100 and "monthly" not in f for f in result["funds"])
    assert len({f["amc"] for f in result["funds"]}) >= 2


def test_scoring_ties_and_cost_preference():
    a, b = snapshot()["funds"][:2]
    cheap = dict(b, expense_pct=0.05, monthly=a["monthly"])
    for peers in ([a, cheap], [cheap, a]):
        best, other = rank_category(peers, set())
        assert best[1] == cheap and best[0] > other[0]


def test_explains_preference_for_a_different_fund_house():
    data = snapshot()
    for f in data["funds"]:
        f["amc"] = "House A"
        if f["category"] == "Liquid":
            f["monthly"] = [0.005] * 36
            f["expense_pct"] = 0.11
        if f["code"] == 119091:
            f["amc"] = "House B"
            f["expense_pct"] = 0.12
    result = recommend_funds(dict(final_category="Conservative"), MONTHS, PLAN, data, TODAY)
    assert [p["amc"] for p in result["funds"]] == ["House A", "House B"]
    assert "similarly scored" in result["funds"][1]["reason"]
    next(f for f in data["funds"] if f["code"] == 119091)["monthly"] = [-0.001] * 36
    result = recommend_funds(dict(final_category="Conservative"), MONTHS, PLAN, data, TODAY)
    assert result["funds"][1]["amc"] == "House A"


def test_horizon_withdrawal_and_affordability_caps():
    profile = dict(final_category="Aggressive", guidance=dict(monthly_cash_surplus=3100.70))
    plan = PlanPreferences(months=48, monthly_sip=5000, monthly_budget=4200)
    result = recommend_funds(profile, MONTHS, plan, snapshot(), TODAY)
    assert result["profile"] == "Moderate" and result["allocated"] == 3100
    assert result["scenario"]["monthly_sip"] == 3100
    profile.update(goals=[dict(horizon_years=10, may_need_early_withdrawal=True)])
    result = recommend_funds(profile, MONTHS, PLAN, snapshot(), TODAY)
    assert result["profile"] == "Conservative"
    assert recommend_funds(dict(final_category="Moderate"), MONTHS, plan, snapshot(), TODAY)["budget"] == 4200


def test_never_reassign_unavailable_or_over_risk_portion():
    data = snapshot()
    for fund in data["funds"]:
        if fund["category"] == "Overnight":
            fund["risk"] = "Very High"
    result = recommend_funds(dict(final_category="Conservative"), MONTHS, PLAN, data, TODAY)
    assert result["allocated"] == 2000 and result["remaining"] == 3000
    assert result["scenario"]["monthly_sip"] == 2000
    assert all(f["category"] == "Liquid" for f in result["funds"])
    assert result["warnings"]


def test_short_goal_respects_minimum_number_of_instalments():
    data = snapshot()
    for f in data["funds"]:
        f["sip_terms"] = [(300, 20), (500, 12), (1000, 6)]
    for amount, expected in [(500, "unmatched"), (1000, "ready")]:
        plan = PlanPreferences(months=9, monthly_sip=amount)
        result = recommend_funds(dict(final_category="Aggressive"), MONTHS, plan, data, TODAY)
        assert result["status"] == expected
        if result["funds"]:
            assert result["funds"][0]["min_sip"] == 1000


@pytest.mark.parametrize("profile,months,plan,status", [
    (None, MONTHS, PLAN, "profile"),
    (dict(confidence="low"), MONTHS, PLAN, "profile"),
    (dict(guidance={"status": "review_debt"}), MONTHS, PLAN, "profile"),
    ({}, MONTHS[:2], PLAN, "statements"),
    ({}, [dict(m, total_savings=0) for m in MONTHS], PLAN, "reserves"),
    (dict(guidance={"monthly_cash_surplus": 0}), MONTHS, PLAN, "cash_flow"),
    ({}, MONTHS, None, "plan"),
    ({}, MONTHS, PlanPreferences(monthly_budget=0, monthly_sip=5000), "plan"),
    ({}, MONTHS, PlanPreferences(months=5, monthly_sip=5000), "plan"),
])
def test_blocked_profiles(profile, months, plan, status):
    if profile is not None:
        profile["final_category"] = "Moderate"
    result = recommend_funds(profile, months, plan, snapshot(), TODAY)
    assert result["status"] == status and result["funds"] == [] and result["budget"] == 0
    assert "scenario" not in result


def test_no_stale_recommendations():
    for data in (None, snapshot()):
        result = recommend_funds(dict(final_category="Moderate"), MONTHS, PLAN, data,
                                 TODAY + timedelta(days=3))
        assert result["status"] == "data" and not result["funds"]


def test_private_route_uses_authenticated_plan(client, auth_headers, monkeypatch, mongo_db):
    path = "/mutual-funds/recommendations"
    assert client.get(path).status_code == 401

    async def profile(user_id):
        return {"final_category": "Moderate"}

    async def summaries(user_id):
        return MONTHS

    monkeypatch.setattr(fund_monitor, "get_current_risk_profile", profile)
    monkeypatch.setattr(fund_monitor, "get_monthly_summaries", summaries)
    monkeypatch.setattr(fund_monitor, "today_ist", lambda: TODAY)
    asyncio.run(mongo_db.fund_snapshots.insert_one(snapshot()))
    assert client.get(path, headers=auth_headers).json()["status"] == "plan"
    assert client.post("/investment-plan", headers=auth_headers, json=PLAN.model_dump()).is_success
    response = client.get(path, headers=auth_headers)
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json()["allocated"] == 5000
    assert response.json()["scenario"] == {
        "goal_name": "Education", "monthly_sip": 5000, "months": 120,
        "annual_return_pct": 0, "annual_income_growth_pct": 0,
        "target_amount": None, "initial_amount": 0,
    }
    assert "series" not in response.json()

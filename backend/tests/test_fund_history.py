import asyncio
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.api.routes import mutual_funds
from app.services.fund_data import SCHEMES, SNAPSHOT
from app.services.fund_history import HistoryRequest, backtest, _xirr

TODAY = date(2026, 12, 18)
CODES = [119110, 120389]


def sample():
    funds = []
    series = {}
    for i, code in enumerate(CODES):
        category = SCHEMES[code][1]
        fields = dict(code=code, name=f"Demo {category}", category=category,
                      nav=100, risk="Low", expense_pct=0.1, nav_date=TODAY.isoformat(),
                      expense_date=TODAY.isoformat(), disclosure_date=TODAY.isoformat())
        funds.append(fields)
        rows = []
        for offset in range(1860):
            day = TODAY - timedelta(days=offset)
            if day.weekday() < 5:
                # The second scheme loses half its value on the final day.
                nav = 50 if i and day >= date(2026, 11, 30) else 100
                rows.append(dict(date=day.isoformat(), nav=nav))
        series[str(code)] = rows
    return dict(_id=SNAPSHOT, updated=TODAY.isoformat(), funds=funds, series=series)


def request(**kwargs):
    return HistoryRequest(**dict(dict(codes=CODES, monthly_sip=5000, months=12), **kwargs))


def test_common_dates_and_independent_sips():
    data = sample()
    # One missing purchase date moves both purchases to the next common date.
    data["series"]["119110"] = [r for r in data["series"]["119110"] if r["date"] != "2025-12-01"]
    result = backtest(data, TODAY, request())
    assert result["dates"][0] == date(2025, 11, 28)
    assert result["dates"][-1] == date(2026, 11, 30)
    assert result["buy_dates"][0] == date(2025, 12, 2)
    assert result["buy_dates"][-1] == date(2026, 11, 2)
    assert len(result["dates"]) == 13
    assert result["portfolio"] is None
    flat, falling = result["funds"]
    assert flat["purchases"][-1] == dict(amount=5000, units=600, nav=100)
    assert flat["values"] == result["invested"]
    assert flat["gain"] == flat["xirr"] == 0
    assert falling["returns"][-1] == -50
    assert falling["invested"] == 60000
    assert falling["value"] == 30000
    assert falling["gain"] == -30000
    assert falling["xirr"] < 0


def test_combined_portfolio_never_double_counts_sips():
    result = backtest(sample(), TODAY, request(split=[3000, 2000]))
    assert result["portfolio"]["invested"] == 60000
    assert result["portfolio"]["value"] == 48000
    assert result["portfolio"]["gain"] == -12000
    assert result["portfolio"]["values"][-1] == 48000
    assert result["funds"][0]["invested"] == 36000
    assert result["funds"][1]["invested"] == 24000


@pytest.mark.parametrize("months,total", [(12, 60000), (36, 198600), (60, 366306)])
def test_annual_increase_and_dates(months, total):
    result = backtest(sample(), TODAY, request(codes=CODES[:1], months=months, day=5, annual_step_pct=10))
    assert len(result["buy_dates"]) == months
    assert all(d.day >= 5 and d.weekday() < 5 for d in result["buy_dates"])
    assert result["invested"][-1] == total
    assert result["funds"][0]["value"] == total
    if months > 12:
        assert result["funds"][0]["purchases"][12]["amount"] == 5500


def test_annualized_cashflow_return():
    assert _xirr([(date(2025, 1, 1), 1000)], date(2026, 1, 1), 1100) == 10
    assert _xirr([(date(2025, 1, 1), 1000)], date(2026, 1, 1), 900) == -10


@pytest.mark.parametrize("invalid", [
    {"codes": []}, {"codes": [119110, 119110]}, {"codes": [1]},
    {"codes": list(SCHEMES)[:5]}, {"monthly_sip": -1}, {"day": 26},
    {"months": 1000}, {"annual_step_pct": float("nan")}, {"annual_step_pct": 31},
    {"split": [4000, 500]}, {"split": [5000]}, {"split": [0, 5000]},
])
def test_validate_scenario(invalid):
    with pytest.raises(ValidationError):
        request(**invalid)


def test_reject_missing_and_stale_prices():
    data = sample()
    with pytest.raises(ValueError):
        backtest(data, TODAY + timedelta(days=4), request())
    rows = data["series"]["119110"]
    data["series"]["119110"] = [r for r in rows if not r["date"].startswith("2026-05")]
    with pytest.raises(ValueError, match="common closing NAV"):
        backtest(data, TODAY, request())
    data["series"]["119110"] = [r for r in rows if not "2026-05-25" <= r["date"] <= "2026-05-31"]
    with pytest.raises(ValueError, match="purchase NAV"):
        backtest(data, TODAY, request(day=25))
    rows[0]["nav"] = 0
    with pytest.raises(ValueError, match="Invalid NAV"):
        backtest(data, TODAY, request())


def test_research_does_not_require_a_plan_or_profile(client, auth_headers, monkeypatch, mongo_db):
    monkeypatch.setattr(mutual_funds, "today_ist", lambda: TODAY)
    asyncio.run(mongo_db.fund_snapshots.insert_one(sample()))
    path = "/mutual-funds"
    payload = request().model_dump()
    assert client.get(path + "/catalogue").status_code == 401
    assert client.post(path + "/history", json=payload).status_code == 401
    rows = client.get(path + "/catalogue", headers=auth_headers).json()["funds"]
    assert [r["code"] for r in rows] == CODES
    assert "series" not in rows[0]
    response = client.post(path + "/history", headers=auth_headers, json=payload)
    assert response.is_success, response.text
    assert response.json()["funds"][0]["invested"] == 60000
    assert client.get("/investment-plan", headers=auth_headers).json()["plan"] is None

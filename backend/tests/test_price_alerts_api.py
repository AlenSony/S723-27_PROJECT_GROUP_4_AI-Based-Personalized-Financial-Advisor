import asyncio
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.services import investment_analysis_service as market
from app.services import stock_price_alert_service as alerts


WATCHLIST = "/market-analysis/watchlist"
ALERTS = f"{WATCHLIST}/alerts"
ABOVE = {"direction": "above", "target_price": 100, "currency": "INR"}
BELOW = {**ABOVE, "direction": "below"}


def test_manage_price_alert_on_saved_stock(client, auth_headers, monkeypatch):
    monkeypatch.setenv("MARKET_UNIVERSE_SYMBOLS", "INFY.NS")
    path = f"{ALERTS}/INFY.NS"
    assert client.get(ALERTS).status_code == 401
    assert client.post(path, json=ABOVE).status_code == 401
    assert client.post(path, json=ABOVE, headers=auth_headers).status_code == 404
    assert client.post(f"{WATCHLIST}/INFY.NS", headers=auth_headers).status_code == 204

    for patch in (
        {"target_price": -1}, {"target_price": float(0)}, {"target_price": 0.001},
        {"target_price": "NaN"}, {"direction": "equal"}, {"currency": "invalid"},
    ):
        assert client.post(path, json={**ABOVE, **patch}, headers=auth_headers).status_code == 422

    saved = client.post(path, json=ABOVE, headers=auth_headers).json()
    assert saved["direction"] == "above"
    assert saved["triggered_at"] is None
    replacement = client.post(path, json=BELOW, headers=auth_headers).json()
    assert replacement["id"] != saved["id"]
    assert client.get(ALERTS, headers=auth_headers).json()["alerts"] == [replacement]
    assert client.delete(path, headers=auth_headers).status_code == 204
    assert client.get(ALERTS, headers=auth_headers).json()["alerts"] == []
    assert client.post(path, json=ABOVE, headers=auth_headers).status_code == 200
    assert client.delete(f"{WATCHLIST}/INFY.NS", headers=auth_headers).status_code == 204
    assert client.get(ALERTS, headers=auth_headers).json()["alerts"] == []


def test_market_scan_triggers_only_new_matching_quotes_once(
    client, auth_headers, registered_user, mongo_db, monkeypatch
):
    monkeypatch.setenv("MARKET_UNIVERSE_SYMBOLS", "INFY.NS,TCS.NS")
    monkeypatch.setattr(market, "_scan_cache", market._ScanCache())
    monkeypatch.setattr(market, "_scan_lock", None)
    now = datetime.now(timezone.utc)
    created = now - timedelta(minutes=10)
    quote_time = now - timedelta(minutes=5)
    monkeypatch.setattr(alerts, "is_data_stale", lambda observed, **_: observed < created - timedelta(minutes=5))
    # Place alerts before the test quotes without sleeping for a real scan.
    user_id = ObjectId(registered_user[0]["id"])
    for symbol, target in (("INFY.NS", ABOVE), ("TCS.NS", BELOW)):
        assert client.post(f"{WATCHLIST}/{symbol}", headers=auth_headers).status_code == 204
        assert client.post(f"{ALERTS}/{symbol}", json=target, headers=auth_headers).status_code == 200
        asyncio.run(mongo_db.users.update_one(
            {"_id": user_id}, {"$set": {f"{alerts.alert_path(symbol)}.created_at": created}}
        ))

    def market_snapshot(**overrides):
        return {
            "candidates_succeeded": 2,
            "candidates": [
                {"symbol": symbol, "currency": "INR", "data_quality": "good",
                 "data_timestamp": quote_time, "latest_price": price, **overrides}
                for symbol, price in (("INFY.NS", 101), ("TCS.NS", 99))
            ],
        }

    def scan(snapshot):
        monkeypatch.setattr(market, "run_market_scan", lambda **_: snapshot)
        asyncio.run(market.trigger_scan_async(force=True))

    def get_alerts(headers=auth_headers):
        response = client.get(ALERTS, headers=headers)
        assert response.status_code == 200
        return {alert["symbol"]: alert for alert in response.json()["alerts"]}

    for invalid in (
        market_snapshot(latest_price=100),
        market_snapshot(data_timestamp=created - timedelta(minutes=1)),
        market_snapshot(data_timestamp=None), market_snapshot(currency="USD"),
        market_snapshot(is_stale=True), {**market_snapshot(), "is_demo_mode": True},
        {**market_snapshot(), "is_stale": True},
    ):
        scan(invalid)
        assert all(alert["triggered_at"] is None for alert in get_alerts().values())

    scan(market_snapshot())
    triggered = get_alerts()
    infy, tcs = triggered["INFY.NS"], triggered["TCS.NS"]
    assert infy["triggered_price"] == 101 and tcs["triggered_price"] == 99
    assert infy["triggered_at"] and tcs["triggered_at"]
    assert all(not alert["seen"] for alert in triggered.values())
    scan(market_snapshot(latest_price=102))
    assert get_alerts() == triggered

    other = {"email": "other-alerts@example.com", "password": "securepassword123", "name": "Other"}
    assert client.post("/auth/register", json=other).status_code == 201
    token = client.post("/auth/login", json=other).json()["access_token"]
    other_headers = {"Authorization": f"Bearer {token}"}
    seen_path = f"{ALERTS}/INFY.NS/seen/{infy['id']}"
    assert get_alerts(other_headers) == {}
    assert client.post(seen_path, headers=other_headers).status_code == 204
    assert not get_alerts()["INFY.NS"]["seen"]
    assert client.post(seen_path, headers=auth_headers).status_code == 204
    assert get_alerts()["INFY.NS"]["seen"]
    assert not get_alerts()["TCS.NS"]["seen"]

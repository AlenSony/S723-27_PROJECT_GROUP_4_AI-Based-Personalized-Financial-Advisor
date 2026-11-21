import asyncio
from unittest.mock import AsyncMock

from app.api.routes import market_analysis
from app.db.market_scan_repository import save_scan_snapshot
from app.services import investment_analysis_service


WATCHLIST = "/market-analysis/watchlist"


def test_watchlist_is_private_and_updates_are_idempotent(
    client, auth_headers, monkeypatch
):
    monkeypatch.setenv("MARKET_UNIVERSE_SYMBOLS", "INFY.NS,TCS.NS")
    snapshot = AsyncMock(return_value={})
    monkeypatch.setattr(market_analysis, "get_cached_scan_snapshot", snapshot)

    assert client.get(WATCHLIST).status_code == 401
    assert client.post(f"{WATCHLIST}/INFY.NS").status_code == 401
    assert client.delete(f"{WATCHLIST}/INFY.NS").status_code == 401
    assert client.get(WATCHLIST, headers=auth_headers).json()["stocks"] == []
    snapshot.assert_not_awaited()

    assert client.post(f"{WATCHLIST}/UNKNOWN.NS", headers=auth_headers).status_code == 404
    for symbol in ("infy.ns", "INFY.NS", "TCS.NS"):
        assert client.post(f"{WATCHLIST}/{symbol}", headers=auth_headers).status_code == 204

    stocks = client.get(WATCHLIST, headers=auth_headers).json()["stocks"]
    assert [stock["symbol"] for stock in stocks] == ["INFY.NS", "TCS.NS"]
    assert all(stock["latest_price"] is None and stock["price_change_pct"] is None for stock in stocks)

    other = {"email": "other-watchlist@example.com", "password": "securepassword123", "name": "Other"}
    assert client.post("/auth/register", json=other).status_code == 201
    token = client.post("/auth/login", json=other).json()["access_token"]
    other_headers = {"Authorization": f"Bearer {token}"}
    assert client.get(WATCHLIST, headers=other_headers).json()["stocks"] == []
    assert client.delete(f"{WATCHLIST}/INFY.NS", headers=other_headers).status_code == 204
    assert len(client.get(WATCHLIST, headers=auth_headers).json()["stocks"]) == 2

    monkeypatch.setenv("MARKET_UNIVERSE_SYMBOLS", "TCS.NS")
    for _ in range(2):
        assert client.delete(f"{WATCHLIST}/INFY.NS", headers=auth_headers).status_code == 204
    stocks = client.get(WATCHLIST, headers=auth_headers).json()["stocks"]
    assert [stock["symbol"] for stock in stocks] == ["TCS.NS"]


def test_watchlist_loads_current_snapshot_and_keeps_missing_symbols(
    client, auth_headers, monkeypatch
):
    monkeypatch.setenv("MARKET_UNIVERSE_SYMBOLS", "INFY.NS,TCS.NS")
    monkeypatch.setenv("MARKET_DATA_DEMO_MODE", "true")
    monkeypatch.setattr(
        investment_analysis_service, "_scan_cache", investment_analysis_service._ScanCache()
    )
    quote = {
        "symbol": "INFY.NS", "name": "Infosys", "exchange": "NSE", "currency": "INR",
        "latest_price": 1842.50, "price_change_pct": 1.24, "price_change_period": "1D",
        "data_timestamp": "2026-11-20T10:00:00Z", "data_quality": "good",
    }
    snapshot = {"candidates": [quote], "candidates_succeeded": 1, "is_demo_mode": True}
    assert asyncio.run(save_scan_snapshot(snapshot))
    for symbol in ("INFY.NS", "TCS.NS"):
        assert client.post(f"{WATCHLIST}/{symbol}", headers=auth_headers).status_code == 204
    data = client.get(WATCHLIST, headers=auth_headers).json()
    first, missing = data["stocks"]
    assert data["is_demo_mode"]
    assert first["latest_price"] == 1842.50
    assert first["price_change_pct"] == 1.24
    assert first["price_change_period"] == "1D"
    assert first["data_timestamp"] == quote["data_timestamp"]
    assert missing["symbol"] == "TCS.NS" and missing["latest_price"] is None

    monkeypatch.setenv("MARKET_DATA_DEMO_MODE", "false")
    monkeypatch.setenv("INVESTMENT_ANALYSIS_DEMO_MODE", "false")
    snapshot.update(is_demo_mode=False, is_stale=True)
    quote.update(latest_price=1720.00, price_change_pct=-2.5)
    assert asyncio.run(save_scan_snapshot(snapshot))
    data = client.get(WATCHLIST, headers=auth_headers).json()
    first = data["stocks"][0]
    assert not data["is_demo_mode"]
    assert first["latest_price"] == 1720.00
    assert first["price_change_pct"] == -2.5
    assert first["is_stale"] and first["data_quality"] == "stale"

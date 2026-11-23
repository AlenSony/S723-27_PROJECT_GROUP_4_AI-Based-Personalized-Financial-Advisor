"""Store one alert per saved stock and evaluate it against market snapshots."""
from datetime import datetime, timezone
import math
from uuid import uuid4

from bson import ObjectId
from pydantic import TypeAdapter, ValidationError

from app.db.mongo import get_database
from app.models.market_analysis import DataQuality
from app.models.price_alerts import PriceAlertTarget, StockPriceAlert
from app.services.market_data_service import is_data_stale


ALERTS_FIELD = "stock_price_alerts"
_quote_timestamp = TypeAdapter(datetime)


def alert_path(symbol: str) -> str:
    # Exchange-qualified symbols contain periods, which Mongo uses in field paths.
    return f"{ALERTS_FIELD}.{symbol.encode('utf-8').hex()}"


async def list_alerts(user_id: str) -> list[StockPriceAlert]:
    user = await get_database().users.find_one(
        {"_id": ObjectId(user_id)}, {ALERTS_FIELD: 1}
    )
    alerts = (user or {}).get(ALERTS_FIELD, {}).values()
    return [StockPriceAlert.model_validate(alert) for alert in alerts]


async def set_alert(
    user_id: str, symbol: str, target: PriceAlertTarget
) -> StockPriceAlert | None:
    now = datetime.now(timezone.utc)
    alert = StockPriceAlert(
        **target.model_dump(), id=uuid4().hex, symbol=symbol,
        created_at=now.replace(microsecond=now.microsecond // 1000 * 1000),
    )
    result = await get_database().users.update_one(
        {"_id": ObjectId(user_id), "stock_watchlist": symbol},
        {"$set": {alert_path(symbol): alert.model_dump()}},
    )
    return alert if result.matched_count else None


async def remove_alert(user_id: str, symbol: str) -> None:
    await get_database().users.update_one(
        {"_id": ObjectId(user_id)}, {"$unset": {alert_path(symbol): ""}}
    )


async def mark_alert_seen(user_id: str, symbol: str, alert_id: str) -> None:
    path = alert_path(symbol)
    await get_database().users.update_one(
        {"_id": ObjectId(user_id), f"{path}.id": alert_id,
         f"{path}.triggered_at": {"$type": "date"}},
        {"$set": {f"{path}.seen": True}},
    )


async def evaluate_price_alerts(snapshot: dict) -> None:
    if snapshot.get("is_stale") or snapshot.get("is_demo_mode"):
        return

    quotes = {}
    now = datetime.now(timezone.utc)
    for quote in snapshot.get("candidates", []):
        symbol = quote.get("symbol")
        price = quote.get("latest_price")
        if (
            not isinstance(symbol, str)
            or not isinstance(price, (int, float)) or isinstance(price, bool)
            or not math.isfinite(price) or price <= 0
            or quote.get("is_stale")
            or quote.get("data_quality") in {DataQuality.STALE, DataQuality.UNAVAILABLE}
        ):
            continue
        try:
            observed_at = _quote_timestamp.validate_python(quote.get("data_timestamp"))
        except ValidationError:
            continue
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=timezone.utc)
        if observed_at > now or is_data_stale(observed_at, now=now):
            continue
        quotes[symbol] = (price, observed_at, quote.get("currency"))

    if not quotes:
        return

    users = get_database().users
    async for user in users.find(
        {ALERTS_FIELD: {"$exists": True, "$ne": {}}}, {ALERTS_FIELD: 1}
    ):
        for raw_alert in user[ALERTS_FIELD].values():
            symbol = raw_alert["symbol"]
            if symbol not in quotes or raw_alert.get("triggered_at") is not None:
                continue
            alert = StockPriceAlert.model_validate(raw_alert)
            price, observed_at, currency = quotes[symbol]
            if observed_at <= alert.created_at or currency != alert.currency:
                continue
            crossed = (
                price > alert.target_price if alert.direction == "above"
                else price < alert.target_price
            )
            if not crossed:
                continue

            # An edit, removal, or concurrent scan must not trigger the old alert.
            path = alert_path(symbol)
            await users.update_one(
                {"_id": user["_id"], "stock_watchlist": symbol,
                 f"{path}.id": alert.id, f"{path}.triggered_at": None},
                {"$set": {f"{path}.triggered_price": price,
                          f"{path}.triggered_at": observed_at}},
            )

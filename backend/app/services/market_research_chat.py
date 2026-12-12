"""Public market research from the same snapshot used by stock discovery."""

import logging
import math
import re
from datetime import datetime, timedelta, timezone

from app.ml.chat_response_schema import StockComparisonAttachment, get_minimal_safe_structure
from app.ml.intent_router import MARKET_COMPARISON_LANGUAGE
from app.services.investment_analysis_service import (
    get_cached_scan_snapshot,
    get_latest_scan_snapshot,
    get_universe_metadata,
)
from app.utils.currency import format_inr

logger = logging.getLogger(__name__)
_IST = timezone(timedelta(hours=5, minutes=30))
_DAILY = {"1d", "1 day", "daily"}


def _number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def _quote_time(value):
    if not isinstance(value, datetime):
        try:
            value = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    return value.replace(tzinfo=value.tzinfo or timezone.utc).astimezone(_IST)


def _named_candidate(text, row):
    symbol = row["symbol"].casefold()
    ticker = re.escape(symbol.split(".")[0])
    if re.search(rf"(?<![\w&.-]){ticker}(?:\.(?:ns|bo))?(?![\w&-]|\.\w)", text):
        # Fully qualified tickers must match the requested exchange.
        return not re.search(rf"\b{ticker}\.(?:ns|bo)\b", text) or symbol in text
    name = re.sub(r"\s+(?:ltd\.?|limited)$", "", row["name"].casefold()).strip()
    return bool(name and re.search(rf"\b{re.escape(name)}\b", text))


def _market_summary(question, snapshot):
    text = question.casefold()
    candidates = [
        row for row in snapshot.get("candidates", [])
        if row.get("symbol") and row.get("name")
    ]
    named = [row for row in candidates if _named_candidate(text, row)]
    requested_tickers = set(re.findall(r"(?<![\w.-])[\w&-]+\.(?:ns|bo)\b", text))
    if requested_tickers - {row["symbol"].casefold() for row in named}:
        return "I couldn’t find a requested ticker in the app’s market scan. Check its ticker and exchange.", []
    if re.search(r"\b(?:u\.?s\.?|nasdaq|nyse|s&p\s*500|global)\s+(?:stock|share|market)", text):
        return "This app’s market scan covers selected Indian-listed instruments. I don’t have a ranking for that market.", []
    funds = re.search(r"\b(?:mutual funds?|etfs?)\b", text)
    if funds and "mutual" in funds.group():
        return "The stock discovery scan covers listed stocks and ETFs. I don’t have a mutual fund ranking from that scan.", []
    if named:
        candidates = named
    else:
        candidates = [
            row for row in candidates
            if bool(re.search(r"\betf\b", f"{row.get('sector')} {row['name']}", re.I)) == bool(funds)
        ]
        sectors = {
            str(row["sector"]).casefold()
            for row in candidates
            if row.get("sector")
        }
        requested_sectors = {
            sector for sector in sectors if re.search(rf"\b{re.escape(sector)}\b", text)
        }
        if re.search(r"\b(?:tech stocks?|technology|it stocks?)\b", text):
            requested_sectors.update({"technology", "information technology"})
        if re.search(r"\b(?:banking|bank stocks?)\b", text):
            requested_sectors.update({"financial services", "banking"})
        if requested_sectors:
            candidates = [
                row for row in candidates if str(row.get("sector")).casefold() in requested_sectors
            ]

    if re.search(r"\b(?:net profit|profits|profit margins?|profitability|earnings|revenue)\b", text):
        return (
            "The market scan doesn’t contain reported net profit, earnings or profit margins for a company ranking. "
            "I can show latest-session price moves from the scan.",
            [],
        )
    if re.search(r"\b(?:last|past|this|over the)\s+(?:(?:\d+|one|two|three|six|twelve)\s+)?"
                 r"(?:weeks?|months?|years?)\b|\b(?:historical|ytd|intraday)\b", text):
        return "The current scan supports one-session price changes. I don’t have a ranking for that requested period.", []

    limit_match = re.search(r"\b(?:top|first)\s+(\d{1,3})\b", text)
    limit = max(1, min(10, int(limit_match[1]))) if limit_match else 5
    for phrase, field, label, format_value in (
        ("opportunity score", "opportunity_score", "Opportunity score", lambda x: f"{x:.1f}/100"),
        ("dividend yield", "dividend_yield", "Dividend yield", lambda x: f"{x:.2%}"),
        ("market cap", "market_cap", "Market capitalization", lambda x: f"₹{format_inr(x)}"),
    ):
        if phrase in text:
            scored = [row for row in candidates if _number(row.get(field))]
            scored.sort(key=lambda row: row[field], reverse="lowest" not in text)
            return f"{label} from the app’s market scan.", [
                (row, format_value(row[field])) for row in scored[:limit]
            ]
    if re.search(r"\b(?:gainers?|losers?|gains?|profitable|returns?|perform(?:ance|ers?|ing|ed))\b", text) or (
        re.search(r"\btop\b", text) and re.search(r"\b(?:today|right now)\b", text)
    ):
        losers = bool(re.search(r"\b(?:losers?|worst|declin(?:e|ed|ing))\b", text))
        daily = [
            row for row in candidates
            if str(row.get("price_change_period", "")).lower() in _DAILY
            and _number(row.get("price_change_pct"))
        ]
        # Compare prices from a common session when quote timestamps are present.
        dated = [(row, stamp) for row in daily if (stamp := _quote_time(row.get("data_timestamp")))]
        session = max((stamp.date() for _, stamp in dated), default=None)
        if session:
            daily = [row for row, stamp in dated if stamp.date() == session]
        if not named:
            direction = -1 if losers else 1
            daily = [row for row in daily if row["price_change_pct"] * direction > 0]
        daily.sort(key=lambda row: row["price_change_pct"], reverse=not losers)
        title = "Latest-session price moves in the app’s market scan"
        if session:
            title += f" ({session:%d %b %Y} IST)"
        if "profitable" in text:
            title = "I’ve interpreted “profitable right now” as the latest-session share-price gains.\n\n" + title
        return title + ".", [
            (row, f"{row['price_change_pct']:+.2f}% price change") for row in daily[:limit]
        ]

    if named:
        return "Latest available quotes from the app’s market scan.", [
            (row, f"₹{format_inr(row['latest_price'])}") for row in named[:10]
            if _number(row.get("latest_price")) and row.get("currency", "INR") == "INR"
        ]
    return (
        "Which tickers or metric would you like to look up? I can show the latest available share prices, "
        "one-session gainers or losers, and opportunity scores for the instruments in the app’s market scan.",
        [],
    )


async def build_market_research_response(question: str) -> dict:
    text = question.casefold()
    if MARKET_COMPARISON_LANGUAGE.search(text):
        return await _stock_comparison_response(text)

    try:
        snapshot = await get_latest_scan_snapshot(force=False)
    except Exception:
        logger.exception("Could not load the market snapshot for chat.")
        return get_minimal_safe_structure("The market scan is unavailable right now. Please try again shortly.")

    summary, rows = _market_summary(question, snapshot)
    parts = [summary]
    if rows:
        parts.append("\n".join(
            f"{index}. {row['name']} ({row['symbol']}) · {value}"
            for index, (row, value) in enumerate(rows, 1)
        ))
    elif summary.startswith(("Latest", "I’ve interpreted", "Opportunity score", "Dividend yield", "Market capitalization")):
        parts.append("The scan has no matching observations for that metric.")
    if snapshot.get("is_demo_mode"):
        parts.append("Demo data. Prices and market figures are illustrative.")
    if snapshot.get("is_stale") or any(row.get("is_stale") for row, _ in rows):
        parts.append("This result uses cached market data.")
    if timestamp := _quote_time(snapshot.get("completed_at")):
        parts.append(f"Market scan completed {timestamp:%d %b %Y at %H:%M} IST.")
    return get_minimal_safe_structure("\n\n".join(parts))


async def _stock_comparison_response(text: str) -> dict:
    instruments = get_universe_metadata()
    try:
        snapshot = await get_cached_scan_snapshot()
        snapshot_matches = [
            row["symbol"] for row in snapshot.get("candidates", [])
            if row.get("symbol") and row.get("name") and _named_candidate(text, row)
        ]
    except Exception:
        logger.warning("Market snapshot unavailable when resolving comparison tickers.")
        snapshot_matches = []

    catalog_matches = [symbol for symbol, row in instruments.items() if _named_candidate(text, row)]
    symbols = list(dict.fromkeys([*catalog_matches, *snapshot_matches]))
    requested_tickers = set(re.findall(r"(?<![\w.-])[\w&-]+\.(?:ns|bo)\b", text))
    if requested_tickers.difference(symbol.casefold() for symbol in symbols):
        return get_minimal_safe_structure(
            "I couldn’t find one of those tickers in the app’s stock catalog. Check the symbol and exchange."
        )
    if not 2 <= len(symbols) <= 3:
        return get_minimal_safe_structure(
            "Name two or three stocks to compare, such as TCS and Infosys."
        )

    period = "3mo"
    for key, pattern in (
        ("1mo", r"\b(?:1\s*mo(?:nth)?|(?:last|past|one) month)\b"),
        ("3mo", r"\b(?:3\s*mo(?:nths?)?|three months)\b"),
        ("6mo", r"\b(?:6\s*mo(?:nths?)?|six months)\b"),
        ("1y", r"\b(?:1\s*y(?:ear)?|(?:last|past|one) year)\b"),
        ("5y", r"\b(?:5\s*y(?:ears?)?|five years)\b"),
    ):
        if re.search(pattern, text):
            period = key
            break

    attachment = StockComparisonAttachment(symbols=symbols, period=period)
    return {
        **get_minimal_safe_structure(f"Here’s the comparison for {', '.join(symbols)}."),
        "stock_comparison": attachment.model_dump(),
    }

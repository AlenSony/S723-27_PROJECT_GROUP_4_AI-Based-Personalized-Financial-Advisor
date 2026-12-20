"""Daily public scheme snapshot. No investor data is sent to the feed."""
import asyncio
import logging
import math
import os
import re
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone

import httpx

from app.db.mongo import get_database

log = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
SOURCE = "https://api.tigzig.com/mf/v1"
SNAPSHOT = "direct-growth-v2"
RISK_LEVELS = ("Low", "Low to Moderate", "Moderate", "Moderately High", "High", "Very High")

# Exact Direct Growth plan identities, grouped by comparable mandate.
# Only include plans whose monthly terms can be read from the scheme filing.
SCHEMES = {
    119110: ("INF179KB1HT1", "Overnight"),
    145536: ("INF109KC11G1", "Overnight"),
    119091: ("INF179KB1HP9", "Liquid"),
    120197: ("INF109K01Q49", "Liquid"),
    120389: ("INF846K01CX4", "Liquid"),
    119092: ("INF179KB1HU9", "Money market"),
    120211: ("INF109K01R14", "Money market"),
    147567: ("INF846K01Q62", "Money market"),
    129052: ("INF179KA1KT6", "Arbitrage"),
    130773: ("INF846K01PZ1", "Arbitrage"),
    120364: ("INF109K016O4", "Arbitrage"),
    119118: ("INF179K01XE6", "Conservative hybrid"),
    120480: ("INF846K01EA8", "Conservative hybrid"),
    120779: ("INF789F01UJ7", "Conservative hybrid"),
    119063: ("INF179K01WM1", "Nifty 50 index"),
    120716: ("INF789F01XA0", "Nifty 50 index"),
    149373: ("INF846K013D2", "Nifty 50 index"),
    118955: ("INF179K01UT0", "Flexi cap"),
    141925: ("INF846K01B28", "Flexi cap"),
    148990: ("INF109KC1R14", "Flexi cap"),
}


def today_ist():
    return datetime.now(IST).date()


def recent(value: str, today: date, days: int = 7) -> bool:
    return 0 <= (today - date.fromisoformat(value)).days <= days


def monthly_terms(terms: str) -> list[tuple[int, int]]:
    """Return (rupee floor, minimum months) for each supported monthly SIP tier."""
    def field(label):
        _, marker, tail = terms.partition(label)
        if not marker:
            raise ValueError(f"Missing {label}")
        return tail.partition("|")[0]

    amount = field("Minimum amount:")
    amount = re.split(r"\b(?:SWAP|SWP|STP)\b", amount, flags=re.I)[0]
    match = re.search(r"\b(?:MSIP|Monthly|M)\s*[-=]?\s*(?:Rs\.?\s*)?(\d+(?:,\d{3})*(?:\.\d+)?)",
                      amount, re.I)
    multiples = field("In multiples of:")
    if not match or not re.match(r"\s*(?:(?:For )?SIP(?: and SWAP|, STP(?:, SWP)?)?\s*[-:]?\s*)?(?:Re\.?\s*)?1\b(?!\.)",
                                 multiples, re.I):
        raise ValueError("Unrecognized monthly SIP terms")
    minimum = float(match[1].replace(",", ""))
    if not minimum.is_integer() or minimum <= 0:
        raise ValueError("Invalid minimum")
    instalments = field("Minimum instalments:")
    if "MSIP" in instalments:
        # The standard monthly filing can impose a larger floor for shorter SIPs.
        monthly = instalments.split("MSIP", 1)[1].split("QSIP", 1)[0].replace(",", "")
        bands = re.findall(r"between Rs\.(\d+) to Rs\.(\d+) in value - (\d+)", monthly)
        last = re.search(r"greater than Rs (\d+) in value - (\d+)", monthly)
        if (not bands or not last or
                [int(end) + 1 for _, end, _ in bands] !=
                [int(start) for start, _, _ in bands[1:]] + [int(last[1])]):
            raise ValueError("Incomplete monthly SIP schedule")
        tiers = [(int(start), int(count)) for start, _, count in bands] + [(int(last[1]), int(last[2]))]
        if (tiers[0][0] < minimum or tiers[-1][1] < 1 or
                any(a >= b or n <= m for (a, n), (b, m) in zip(tiers, tiers[1:]))):
            raise ValueError("Invalid monthly SIP tiers")
        return tiers
    count = re.search(r"\bMonthly\s*[-=]\s*(\d+)", instalments.split("SWP")[0], re.I)
    if not count or int(count[1]) < 1:
        raise ValueError("Missing monthly instalment count")
    return [(int(minimum), int(count[1]))]


def _anniversary(day, years):
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # leap day
        return day.replace(year=day.year - years, day=28)


def nav_metrics(rows, today):
    points = sorted((date.fromisoformat(r["date"]), float(r["nav"])) for r in rows)
    days, navs = zip(*points)
    last = days[-1]
    if not recent(last.isoformat(), today) or any(not math.isfinite(n) or n <= 0 for n in navs):
        raise ValueError("Invalid or stale NAV")
    if any(not 0 < (b - a).days <= 12 for a, b in zip(days, days[1:])):
        raise ValueError("Incomplete or duplicate NAV history")

    def previous(target):
        i = bisect_right(days, target) - 1
        if i < 0 or (target - days[i]).days > 10:
            raise ValueError("Insufficient NAV history")
        return i

    def cagr(years):
        target = _anniversary(last, years)
        if target < days[0] and years == 5:
            return None
        start = previous(target)
        return round(100 * ((navs[-1] / navs[start]) ** (1 / years) - 1), 3)

    start = previous(_anniversary(last, 3))
    peak, drawdown = navs[start], 0.0
    for value in navs[start:]:
        peak = max(peak, value)
        drawdown = max(drawdown, 1 - value / peak)

    # Compare peers over the same 36 completed calendar months.
    boundary = today.replace(day=1)
    prices = []
    for _ in range(37):
        end = boundary - timedelta(days=1)
        prices.append(navs[previous(end)])
        boundary = end.replace(day=1)
    prices.reverse()
    return dict(nav=navs[-1], nav_date=last.isoformat(), return_1y=cagr(1),
                cagr_3y=cagr(3), cagr_5y=cagr(5), drawdown_pct=round(100 * drawdown, 4),
                monthly=[b / a - 1 for a, b in zip(prices, prices[1:])])


def read_fund(detail, history, today):
    code = detail["scheme_code"]
    isin, category = SCHEMES[code]
    daily, ter, doc = detail["amfi_daily"], detail["ter"], detail["ssd"]
    name = detail["scheme_name"]
    if (detail["isin"] != isin or history["isin"] != isin or history["scheme_code"] != code
            or detail["scheme_plan"] != "Direct" or detail["is_active"] is not True
            or "idcw" in name.lower() or category.lower() not in name.lower()
            or doc["status"] != "filed" or daily["riskometer"] not in RISK_LEVELS
            or not recent(daily["aum_date"], today) or not recent(ter["date"], today, 14)
            or not 0 <= ter["direct"] <= 10):
        raise ValueError("Missing, stale or mismatched scheme data")
    inception = date.fromisoformat(history["first_available_date"])
    return dict(code=code, name=name, isin=isin, category=category, amc=detail["amc"],
                history_days=(today - inception).days,
                risk=daily["riskometer"], disclosure_date=daily["aum_date"],
                expense_pct=ter["direct"], expense_date=ter["date"],
                sip_terms=monthly_terms(doc["terms_sip"]), benchmark=daily["benchmark"],
                **nav_metrics(history["data"], today))


async def download_snapshot(client, today):
    codes = ",".join(map(str, SCHEMES))
    details, nav = await asyncio.gather(
        client.get(f"{SOURCE}/details", params={"schemes": codes}),
        client.get(f"{SOURCE}/nav", params={"schemes": codes,
                   "since": (_anniversary(today, 5) - timedelta(days=45)).isoformat()}))
    details.raise_for_status()
    nav.raise_for_status()
    histories = {item["scheme_code"]: item for item in nav.json()["schemes"]}
    funds, series = [], {}
    for row in details.json()["data"]:
        code = row.get("scheme_code")
        if code not in SCHEMES or str(code) in series:
            continue
        try:
            history = histories[code]
            funds.append(read_fund(row, history, today))
            series[str(code)] = history["data"]
        except (KeyError, TypeError, ValueError, IndexError, OverflowError, AttributeError) as exc:
            log.warning("Skipping fund %s: %s", code, exc)
    if not funds:
        raise ValueError("No verified fund data")
    return {"_id": SNAPSHOT, "updated": today.isoformat(), "funds": funds, "series": series}


async def refresh_once(collection, today):
    current = await collection.find_one({"_id": SNAPSHOT}, {"updated": 1})
    if current and current["updated"] == today.isoformat():
        return
    async with httpx.AsyncClient(timeout=45) as client:
        snapshot = await download_snapshot(client, today)
    # Readers see one consistent set of disclosures, metrics and histories.
    await collection.replace_one({"_id": SNAPSHOT}, snapshot, upsert=True)


async def refresh_loop():
    if os.getenv("MUTUAL_FUND_REFRESH", "1") == "0":
        return
    while True:
        try:
            await refresh_once(get_database().fund_snapshots, today_ist())
        except Exception:
            log.exception("Mutual fund refresh failed. Retaining previous snapshot.")
        await asyncio.sleep(3600)

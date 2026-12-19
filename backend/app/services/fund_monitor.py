"""Read-only fund valuations and suggestions based on the signed-in user's plan."""
import asyncio
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.api.routes.investment_plan import PlanPreferences
from app.db.mongo import get_database
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import get_current_risk_profile
from app.services.fund_data import RISK_LEVELS, SCHEMES, SNAPSHOT, today_ist
from app.services.fund_history import catalogue
from app.services.fund_recommendations import recommend_funds

DRIFT_THRESHOLD = 5.0  # percentage points, an app review threshold


class Holding(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    code: StrictInt
    units: float = Field(ge=0.000001, le=100_000_000)
    cost: float | None = Field(None, ge=0.01, le=1_000_000_000_000)

    @field_validator("code")
    @classmethod
    def supported(cls, code):
        if code not in SCHEMES:
            raise ValueError("Unknown fund code")
        return code


async def save_holding(user_id, holding):
    db = get_database()
    data = {**holding.model_dump(), "edited": datetime.now(timezone.utc).isoformat()}
    await db.fund_holdings.update_one({"_id": str(user_id)},
                                     {"$set": {f"positions.{holding.code}": data}}, upsert=True)


async def remove_holding(user_id, code):
    await get_database().fund_holdings.update_one(
        {"_id": str(user_id)}, {"$unset": {f"positions.{code}": ""}})


async def saved_plan(user_id):
    raw = await get_database().investment_plans.find_one({"_id": str(user_id)})
    if raw:
        return PlanPreferences.model_validate({k: raw[k] for k in PlanPreferences.model_fields if k in raw})
    return None


async def latest_snapshot():
    return await get_database().fund_snapshots.find_one({"_id": SNAPSHOT}, {"series": 0})


@dataclass(frozen=True)
class AccountMix:
    mix: dict
    plan: PlanPreferences | None
    snapshot: dict | None
    today: date


async def account_mix(user_id, *, requested_sip=None, months=None):
    profile, summaries, plan, snapshot = await asyncio.gather(
        get_current_risk_profile(user_id), get_monthly_summaries(user_id),
        saved_plan(user_id), latest_snapshot())
    if plan is not None and requested_sip is not None:
        # A chat scenario can lower the amount, but cannot expand the saved commitment.
        plan = plan.model_copy(update={"monthly_sip": min(plan.monthly_sip, requested_sip)})
    if plan is not None and months is not None:
        plan = plan.model_copy(update={"months": min(plan.months, months)})
    today = today_ist()
    mix = recommend_funds(profile, summaries, plan, snapshot, today)
    return AccountMix(mix, plan, snapshot, today)


def _rebalance(targets, market, total, budget):
    # Aim for the post-contribution target values. Excess exposure stays invested.
    deficits = {t["category"]: max(0, (total + budget) * t["weight_pct"] / 100 - market[t["category"]])
                for t in targets}
    gap = sum(deficits.values())
    proposed = {k: budget * value / gap for k, value in deficits.items()}
    amounts = {k: math.floor(v) for k, v in proposed.items()}
    ordered = sorted(amounts, key=lambda k: proposed[k] - amounts[k], reverse=True)
    for k in ordered[:budget - sum(amounts.values())]:
        amounts[k] += 1
    # Never increase a below-minimum portion at the expense of another target.
    return {t["category"]: amounts[t["category"]] if amounts[t["category"]] >= t["min_sip"] else 0
            for t in targets}


def monitor(positions, mix, snapshot, today):
    holdings, notes = [], []
    market = defaultdict(float)
    out = dict(holdings=holdings, notes=notes, categories=[], total=None, cost=None, gain=None,
               threshold=DRIFT_THRESHOLD, status="empty", budget=None, unallocated=None,
               updated=(snapshot or {}).get("updated"), profile=mix.get("profile"))
    if not positions:
        return out
    prices = {row["code"]: row for row in catalogue(snapshot, today)}
    for holding in sorted(positions, key=lambda p: p["code"]):
        code = holding["code"]
        price = prices.get(code)
        row = {**holding, "name": f"AMFI {code}", "value": None, "gain": None, "risk_flag": False}
        if price:
            value = float((Decimal(str(holding["units"])) * Decimal(str(price["nav"])))
                          .quantize(Decimal("0.01"), ROUND_HALF_UP))
            row.update(price, value=value)
            market[price["category"]] += value
            if holding["cost"] is not None:
                row["gain"] = round(value - holding["cost"], 2)
            limit = mix.get("risk_limit")
            if limit in RISK_LEVELS and RISK_LEVELS.index(price["risk"]) > RISK_LEVELS.index(limit):
                row["risk_flag"] = True
                notes.append(f"{price['name']} exceeds the {limit} risk limit for this goal.")
        holdings.append(row)

    if any(h["value"] is None for h in holdings):
        notes.append("Some NAVs are unavailable or stale. Totals and rebalancing are paused.")
        return {**out, "status": "unpriced"}
    total = out["total"] = round(sum(market.values()), 2)
    if all(h["cost"] is not None for h in holdings):
        out["cost"] = round(sum(h["cost"] for h in holdings), 2)
        out["gain"] = round(total - out["cost"], 2)
    if not total:
        notes.append("A positive portfolio value is needed to compare weights.")
        return {**out, "status": "paused"}
    if mix["status"] != "ready" or mix["remaining"]:
        notes.extend(mix["warnings"])
        notes.append("A complete, current SIP mix is required for rebalancing.")
        return {**out, "status": "paused"}

    targets = {f["category"]: f for f in mix["funds"]}
    notes.extend(mix["warnings"])
    budget = out["budget"] = mix["allocated"]
    weights = {k: 100 * market[k] / total for k in dict.fromkeys([*targets, *market])}
    drifts = {k: v - targets.get(k, {}).get("weight_pct", 0) for k, v in weights.items()}
    drifted = any(abs(v) >= DRIFT_THRESHOLD for v in drifts.values())
    review = drifted or any(h["risk_flag"] for h in holdings)
    amounts = (_rebalance(mix["funds"], market, total, budget) if review else
               {k: f["monthly_amount"] for k, f in targets.items()})
    for category, actual in weights.items():
        fund = targets.get(category, {})
        out["categories"].append(dict(category=category, actual_pct=round(actual, 2),
                                      target_pct=fund.get("weight_pct", 0),
                                      drift=round(drifts[category], 2), name=fund.get("name"),
                                      amount=amounts.get(category, 0)))
    out["status"] = "review" if review else "balanced"
    out["unallocated"] = budget - sum(amounts.values())
    if out["unallocated"]:
        notes.append("Some suggested contributions are below the scheme minimum and remain unallocated.")
    if drifted:
        notes.append("At least one category is 5 percentage points or more from target.")
    return out


async def _positions(user_id):
    data = await get_database().fund_holdings.find_one({"_id": str(user_id)})
    return list((data or {}).get("positions", {}).values())


async def recommendations_with_status(user_id):
    account, positions = await asyncio.gather(account_mix(user_id), _positions(user_id))
    report = monitor(positions, account.mix, account.snapshot, account.today)
    return {**account.mix, "holdings_status": report["status"]}


async def account_monitor(user_id):
    positions = await _positions(user_id)
    if not positions:
        return monitor([], {}, None, today_ist())
    account = await account_mix(user_id)
    return monitor(positions, account.mix, account.snapshot, account.today)

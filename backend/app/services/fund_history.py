"""Read-only comparisons of completed calendar months using the cached NAVs."""
import math
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from app.services.fund_data import SCHEMES, recent


class HistoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    codes: list[StrictInt] = Field(min_length=1, max_length=4)
    months: Literal[12, 36, 60] = 36
    monthly_sip: int = Field(ge=1, le=100_000_000, strict=True)
    day: int = Field(default=1, ge=1, le=25, strict=True)
    annual_step_pct: float = Field(default=0, ge=0, le=30)
    # Omit for independent, equal-budget comparisons. Otherwise one amount per code.
    split: list[StrictInt] | None = Field(default=None, min_length=1, max_length=4)

    @model_validator(mode="after")
    def check_selection(self):
        if len(set(self.codes)) != len(self.codes) or not set(self.codes) <= SCHEMES.keys():
            raise ValueError("Choose distinct catalogue funds.")
        if self.split is not None and (len(self.split) != len(self.codes)
                                      or min(self.split) <= 0 or sum(self.split) != self.monthly_sip):
            raise ValueError("The split must match the selected funds and total monthly SIP.")
        return self


def catalogue(snapshot, today):
    if not snapshot or not recent(snapshot["updated"], today, 2):
        return []
    fields = ("code", "name", "category", "risk", "expense_pct", "nav_date", "nav")
    return [{k: f[k] for k in fields} for f in snapshot["funds"]
            if f["code"] in SCHEMES and recent(f["nav_date"], today)
            and recent(f["expense_date"], today, 14) and recent(f["disclosure_date"], today)]


def _month(day, offset):
    year, index = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return date(year, index + 1, 1)


def _xirr(payments, end, value):
    """Solve the terminal-value equation for positive SIPs and one final redemption."""
    flows = [(cash, (end - day).days / 365) for day, cash in payments]

    def balance(rate):
        return sum(cash * (1 + rate) ** years for cash, years in flows) - value

    lo, hi = -1.0, 1.0
    if balance(lo) >= 0:
        return None
    while balance(hi) < 0 and hi < 1e6:
        hi *= 2
    if balance(hi) < 0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if balance(mid) < 0:
            lo = mid
        else:
            hi = mid
    return round(100 * (lo + hi) / 2, 2)


def _prices(rows, today):
    prices = {}
    for row in rows:
        day, nav = date.fromisoformat(row["date"]), float(row["nav"])
        if day in prices or day > today or not math.isfinite(nav) or nav <= 0:
            raise ValueError("Invalid NAV series.")
        prices[day] = nav
    return prices


def _calendar(prices, today, request):
    # Use the same published dates for every line. Never forward-fill missing months.
    common = sorted(set.intersection(*(set(p) for p in prices)))
    by_month = {}
    for day in common:
        by_month.setdefault(day.replace(day=1), []).append(day)
    closes, buys = [], []
    for i in range(-request.months - 1, 0):
        first = _month(today, i)
        days = by_month.get(first, [])
        if not days or (_month(first, 1) - days[-1]).days > 10:
            raise ValueError("No common closing NAV. Try a shorter period or different funds.")
        closes.append(days[-1])
        if i > -request.months - 1:
            target = first.replace(day=request.day)
            buy = next((d for d in days if d >= target), None)
            if buy is None or (buy - target).days > 10:
                raise ValueError("No common purchase NAV. Try an earlier SIP day or a shorter period.")
            buys.append(buy)
    return closes, buys


def _summary(values, payments, end):
    invested = round(sum(amount for _, amount in payments), 2)
    final = round(values[-1], 2)
    return dict(invested=invested, value=final, gain=round(final - invested, 2),
                xirr=_xirr(payments, end, values[-1]),
                values=[round(v, 2) for v in values])


def backtest(snapshot, today, request: HistoryRequest):
    available = {f["code"]: f for f in catalogue(snapshot, today)}
    if not set(request.codes) <= available.keys():
        raise ValueError("A selected scheme is unavailable. Refresh the catalogue.")
    series = snapshot.get("series", {})
    prices = [_prices(series.get(str(code), []), today) for code in request.codes]
    closes, buys = _calendar(prices, today, request)
    step = 1 + Decimal(str(request.annual_step_pct)) / 100
    totals = [0.0] * len(closes)
    contributions = [0.0] * len(closes)
    funds = []
    for i, code in enumerate(request.codes):
        nav = prices[i]
        amount = request.split[i] if request.split else request.monthly_sip
        units, values, payments, purchases = 0.0, [0.0], [], []
        for j, (buy, close) in enumerate(zip(buys, closes[1:])):
            cash = float((amount * step ** (j // 12)).quantize(Decimal("0.01"), ROUND_HALF_UP))
            payments.append((buy, cash))
            units += cash / nav[buy]
            values.append(units * nav[close])
            purchases.append(dict(amount=cash, nav=nav[buy], units=round(units, 6)))
            totals[j + 1] += values[-1]
            if request.split or i == 0:
                contributions[j + 1] += cash
        funds.append(dict(code=code, navs=[nav[d] for d in closes], purchases=purchases,
                          returns=[round(100 * (nav[d] / nav[closes[0]] - 1), 4) for d in closes],
                          **_summary(values, payments, closes[-1])))
    invested = [0.0]
    for cash in contributions[1:]:
        invested.append(round(invested[-1] + cash, 2))
    portfolio = (_summary(totals, list(zip(buys, contributions[1:])), closes[-1])
                 if request.split else None)
    return dict(updated=snapshot["updated"], dates=closes, buy_dates=buys, invested=invested,
                funds=funds, portfolio=portfolio)

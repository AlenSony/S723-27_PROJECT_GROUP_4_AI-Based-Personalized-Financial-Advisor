"""Deterministic fund research and account-specific answers for advisor chat."""
import logging
import math
import re

from app.ml.chat_response_schema import FundAction, get_minimal_safe_structure
from app.ml.intent_router import Intent, MARKET_COMPARISON_LANGUAGE, is_sip_scenario
from app.services.fund_data import SCHEMES, SNAPSHOT, today_ist
from app.services.fund_history import HistoryRequest, backtest, catalogue
from app.services.fund_monitor import account_mix, account_monitor, latest_snapshot
from app.services.sip_scenario_chat import SCENARIOS, scenario_reply
from app.db.mongo import get_database

log = logging.getLogger(__name__)
FEES = "Which mutual funds have the lowest expense ratios?"
PLAN = "Which mutual funds suit my risk profile?"
TRACK = "Review my mutual fund holdings"
COMPARE = "Compare these mutual funds"
BACKTEST = "Backtest my SIP mix"
_FUND_HOUSES = ("hdfc", "axis", "icici", "uti")
_RUPEES = r"(\d[\d,]*(?:\.\d+)?)(?:\s*(k|lakh|lac))?\b"
_EXPLICIT_AMOUNT = re.compile(r"(?:₹|\brs\.?|\binr)\s*" + _RUPEES)
_MONTHLY_AMOUNT = re.compile(r"\b" + _RUPEES + r"\s*(?:per month|monthly|/month|rupees|sip)\b")
_BARE_AMOUNT = re.compile(r"\b(?:invest|distribute|split|allocate|sip of|sip for)\s+"
                          + _RUPEES + r"(?!\s*(?:%|-?\s*(?:years?|yrs?|y|months?|funds?)\b))")


class FundQuestionError(ValueError):
    """Only messages explicitly written for the chat user may be returned."""


def _reply(text, action, chips):
    result = get_minimal_safe_structure(text)
    result.update(disclaimer_required=True, fund_action=action.model_dump(),
                  follow_up_questions=chips)
    return result


def _cash(value):
    return f"₹{value:,.2f}".removesuffix(".00")


def _amount(text):
    match = _MONTHLY_AMOUNT.search(text) or _EXPLICIT_AMOUNT.search(text) or _BARE_AMOUNT.search(text)
    if not match:
        return None
    number, suffix = match.groups()
    multiplier = {None: 1, "k": 1000, "lakh": 100000, "lac": 100000}[suffix]
    value = float(number.replace(",", "")) * multiplier
    if not math.isfinite(value) or not value.is_integer() or not 1 <= value <= 100_000_000:
        raise FundQuestionError("Please use a whole monthly SIP from ₹1 to ₹10 crore.")
    return int(value)


def _years(text):
    match = re.search(r"\b(\d{1,2})\s*[- ]?(?:years?|yrs?|y)\b", text)
    return int(match[1]) if match else None


def _matches(text, funds):
    """Match each side separately, so an unknown name cannot become another fund."""
    text = re.sub(r"flexi[ -]?cap", "flexi cap", text)
    codes = [int(v) for v in re.findall(r"\bamfi\s*(\d{6})\b", text)]
    if codes:
        return [f for f in funds if f["code"] in codes], len(set(codes))
    houses = [h for h in _FUND_HOUSES if re.search(rf"\b{h}\b", text)]
    categories = {c for _, c in SCHEMES.values()
                  if re.search(rf"\b{c.lower().removesuffix(' index')}\b", text)}
    if not houses and not categories:
        return [], 0

    def house(f):
        return f["name"].casefold().split()[0]

    candidates = [f for f in funds if (not houses or house(f) in houses)
                  and (not categories or f["category"] in categories)]
    sides = re.split(r"\b(?:and|vs|versus|with)\b|,(?!\d)", text)
    if MARKET_COMPARISON_LANGUAGE.search(text) and len(sides) > 1:
        selected = []
        for side in sides:
            issuers = [h for h in houses if re.search(rf"\b{h}\b", side)]
            kinds = [c for c in categories if c.lower().removesuffix(" index") in side]
            if not kinds and issuers and len(categories) == 1 and re.fullmatch(
                    r"(?:compare\s+)?(?:axis|uti|hdfc|icici(?: prudential)?)", side.strip()):
                kinds = list(categories)
            matches = [f for f in candidates if house(f) in issuers and f["category"] in kinds]
            if len(matches) != 1 or matches[0] in selected:
                return [], len(sides)
            selected.extend(matches)
        return selected, len(sides)
    return candidates, max(len(houses), len(categories))


async def _monitor_reply(user_id):
    result = await account_monitor(user_id)
    lines = []
    if result["status"] == "empty":
        lines.append("Add the units you own in My holdings. Your saved SIP is a plan, so it does not count as a purchase.")
    if result["total"] is not None:
        lines.append(f"Tracked value {_cash(result['total'])} • data checked {result['updated']}.")
        if result["gain"] is not None:
            lines.append(f"Gain / loss against entered cost: {_cash(result['gain'])}.")
    lines.extend(result["notes"])
    if result["categories"]:
        lines.append("Review the balance." if result["status"] == "review" else "Your mix is within the review threshold.")
        lines.append("Current → target and proposed next monthly contributions")
        for row in result["categories"]:
            lines.append(f"{row['category']} · {row['actual_pct']}% → {row['target_pct']}% · {_cash(row['amount'])}")
        if result["unallocated"]:
            lines.append(f"{_cash(result['unallocated'])} remains unallocated.")
        lines.append("No trades or SIP changes were made.")
    return _reply("\n".join(lines), FundAction(kind="monitor"), [PLAN, FEES])


async def _personal(text, user_id, amount, years):
    account = await account_mix(user_id, requested_sip=amount, months=years * 12 if years else None)
    mix = account.mix
    if mix["status"] != "ready":
        return _reply(" ".join(mix["warnings"]), FundAction(kind="plan"), [FEES, TRACK])
    if re.search(r"\b(?:reach|achieve|meet|enough|on track|retire|afford my goal)\b", text):
        plan = account.plan
        if not plan or not plan.target_amount:
            return _reply("Save a target amount and duration in My plan to check this goal.",
                          FundAction(kind="plan"), [PLAN, FEES])
        value = plan.initial_amount
        factor = (1 + plan.annual_return_pct / 100) ** (1 / 12)
        for i in range(mix["months"]):
            value = value * factor + mix["allocated"] * (1 + plan.annual_income_growth_pct / 100) ** (i // 12)
        gap = plan.target_amount - value
        message = (f"Your saved goal ({plan.goal_name}, {_cash(plan.target_amount)}) would have "
                   f"{'a gap of' if gap > 0 else 'a surplus of'} {_cash(abs(gap))}. "
                   f"The illustration reaches {_cash(value)} over {mix['months']} months, starting with "
                   f"{_cash(plan.initial_amount)} plus {_cash(mix['allocated'])} monthly, assuming "
                   f"{plan.annual_return_pct:g}% annual growth and a {plan.annual_income_growth_pct:g}% yearly SIP increase. "
                   "These are scenario assumptions. Future increases require an affordability check.")
        if "retire" in text and "retire" not in plan.goal_name.casefold():
            message = "There is no saved retirement goal. This estimate uses your current plan. " + message
        return _reply(message, FundAction(kind="plan"), [SCENARIOS, PLAN, BACKTEST])
    lines = [f"{mix['profile']} mix · {_cash(mix['allocated'])} per month · {mix['months']} months"]
    if amount and amount > mix["budget"]:
        lines.append(f"The requested {_cash(amount)} exceeds your saved SIP or available budget. This preview uses the lower limit.")
    lines.extend(mix["warnings"])
    for fund in mix["funds"]:
        lines.append(f"• {fund['name']} — {_cash(fund['monthly_amount'])} · {fund['risk']} risk")
        if "why" in text:
            lines.append(fund["reason"])
    if mix["remaining"]:
        lines.append(f"{_cash(mix['remaining'])} stays unallocated.")
    lines.append(f"Snapshot {mix['updated']}. Your saved plan is unchanged.")
    return _reply("\n".join(lines), FundAction(kind="sip", codes=[f["code"] for f in mix["funds"]],
                  monthly_sip=mix["allocated"], split=[f["monthly_amount"] for f in mix["funds"]]),
                  [COMPARE, SCENARIOS, TRACK] if len(mix["funds"]) > 1 else [SCENARIOS, TRACK, FEES])


async def _research(text, previous, amount, years):
    today = today_ist()
    snapshot = await latest_snapshot()
    funds = catalogue(snapshot, today)
    picker = FundAction(kind="compare")
    if not funds:
        return _reply("Current mutual fund data is unavailable. Try again after the next refresh.", picker, [])
    chosen, expected = _matches(text, funds)
    comparison = bool(MARKET_COMPARISON_LANGUAGE.search(text))
    replay = bool(re.search(r"\b(?:backtest|historical sip|replay)\b", text))
    if not expected and previous and re.search(r"\b(?:these|those|them|it)\b", text):
        expected = len(previous.get("codes", []))
        chosen = [f for f in funds if f["code"] in previous.get("codes", [])]
    if (expected and len(chosen) < expected) or (comparison and (len(chosen) < 2 or len(chosen) > 4)):
        return _reply("Choose two to four schemes in Compare funds or give their full names or AMFI codes.",
                      picker, [FEES, PLAN])
    if years is not None and years not in (1, 3, 5):
        return _reply("Available fund periods are one, three and five years.", picker, [FEES, PLAN])
    period = years or 3
    if replay:
        if not chosen or len(chosen) > 4:
            return _reply("Choose a fund by name or AMFI code, then open SIP backtest.", picker, [BACKTEST, FEES])
        return await _backtest([f["code"] for f in chosen], amount or 5000, period)
    data = {f["code"]: f for f in snapshot["funds"]}
    metric = {1: "return_1y", 3: "cagr_3y", 5: "cagr_5y"}[period]
    fees = bool(re.search(r"\b(?:fees?|expense|ters?|cheap\w*|costs?)\b", text))
    candidates = chosen or funds
    if fees:
        candidates = sorted(candidates, key=lambda f: f["expense_pct"], reverse="highest" in text)
        title = "Expense ratios in the tracked catalogue"
    elif comparison:
        title = "Selected direct growth plans"
    elif re.search(r"\b(?:best|top|returns?|highest|lowest|performance|performing|worst)\b", text):
        candidates = sorted((f for f in candidates if data[f["code"]].get(metric) is not None),
                            key=lambda f: data[f["code"]][metric], reverse=not ("lowest" in text or "worst" in text))
        title = f"Historical {period}-year ranking in the tracked catalogue"
    elif chosen:
        title = "Selected direct growth plans"
    else:
        return _reply("I can compare funds by name or AMFI code, show fees and historical returns, or check your saved SIP mix.",
                      picker, [FEES, PLAN, TRACK])
    count = re.search(r"\btop\s+([1-4])\b", text)
    shown = candidates[:int(count[1]) if count else 4]
    if not shown:
        return _reply("No verified returns are available for that period.", picker, [FEES, PLAN])
    lines = [f"{title} · snapshot {snapshot['updated']}"]
    for f in shown:
        value = data[f["code"]].get(metric)
        performance = f"{value:.2f}%" if value is not None else "unavailable"
        lines.append(f"• {f['name']} (AMFI {f['code']}) · {f['risk']} risk · expense {f['expense_pct']}% · "
                     f"NAV ₹{f['nav']} on {f['nav_date']} · {period}Y {'return' if period == 1 else 'CAGR'} {performance}")
    lines.append("Historical figures only. The chart uses completed months.")
    return _reply("\n".join(lines), FundAction(kind="compare", codes=[f["code"] for f in shown],
                  months=period * 12), [PLAN, TRACK])


async def _backtest(codes, sip, years, split=None):
    if years not in (1, 3, 5):
        raise FundQuestionError("Choose a one-, three- or five-year backtest.")
    request = HistoryRequest(codes=codes, months=years * 12, monthly_sip=sip, split=split)
    projection = {"funds": 1, "updated": 1, **{f"series.{code}": 1 for code in codes}}
    data = await get_database().fund_snapshots.find_one({"_id": SNAPSHOT}, projection)
    try:
        result = backtest(data, today_ist(), request)
    except ValueError as exc:
        raise FundQuestionError("I couldn't verify a complete NAV history for this selection. "
                                "Try another period or scheme.") from exc
    lines = [f"Historical SIP · {_cash(sip)} monthly · {years} year(s) ending {result['dates'][-1]}"]
    for row in [result["portfolio"]] if split else result["funds"]:
        label = "Your mix" if split else f"AMFI {row['code']}"
        rate = f"{row['xirr']}%" if row["xirr"] is not None else "unavailable"
        lines.append(f"{label} · invested {_cash(row['invested'])} · final value {_cash(row['value'])} · XIRR {rate}")
    lines.append("Simulated with published NAVs. Taxes, loads and order timing are excluded.")
    return _reply("\n".join(lines), FundAction(kind="sip", codes=codes, months=request.months,
                  monthly_sip=sip, split=split), [COMPARE, TRACK] if len(codes) > 1 else [FEES, TRACK])


async def fund_reply(message, user_id, intent, previous=None):
    text = message.casefold().strip()
    try:
        scenario_context = previous and (previous.get("kind") == "scenario" or previous.get("split"))
        if is_sip_scenario(text, followup=bool(scenario_context)):
            return _reply(*await scenario_reply(text, user_id, previous))
        if re.search(r"\b(?:rebalance|rebalancing|holdings?|drift|(?<!for )my (?:mutual fund |fund )?portfolio|"
                     r"my mutual funds? performing|value of my mutual funds?)\b", text):
            return await _monitor_reply(user_id)
        if re.fullmatch(r"(?:what is|what's|explain|define) (?:a |an |the )?(?:mutual fund )?"
                        r"(?:expense ratio|ter|nav|net asset value)\??", text):
            definition = ("The expense ratio is the annual cost of running a fund as a percentage of its "
                          "assets. The published NAV already reflects these costs."
                          if "expense" in text or "ter" in text else
                          "Net asset value (NAV) is the value of a fund's assets minus its liabilities, "
                          "divided by the number of units outstanding. Multiply NAV by units to value a holding.")
            return _reply(definition, FundAction(kind="compare"), [FEES, PLAN])
        years, amount = _years(text), _amount(text)
        if "backtest" in text and re.search(r"\bmy (?:saved )?(?:sip|mix|plan)\b", text):
            mix = (await account_mix(user_id, requested_sip=amount)).mix
            if mix["status"] != "ready":
                return _reply(" ".join(mix["warnings"]), FundAction(kind="plan"), [FEES, TRACK])
            return await _backtest([f["code"] for f in mix["funds"]], mix["allocated"], years or 3,
                                   [f["monthly_amount"] for f in mix["funds"]])
        if previous and previous.get("split") and re.search(r"\bwhy (?:these|those|them)\b", text):
            return await _personal(text, user_id, previous.get("monthly_sip"), years)
        if intent == Intent.INVESTMENT_RECOMMENDATIONS or re.search(
                r"\b(?:my (?:saved )?sip|my (?:retirement )?goal|suit(?:s)? me|suit my|split|distribute|"
                r"recommend|suggest|personalized|my mutual funds?|my fund mix|for me|should i|"
                r"i (?:want|would like|plan) to invest)\b", text):
            return await _personal(text, user_id, amount, years)
        if intent == Intent.INVESTMENT_EDUCATION and not re.search(r"expense ratios?|nav of|compare|backtest", text):
            return _reply("A mutual fund pools investments into a portfolio. A SIP makes recurring contributions. "
                          "Each contribution buys units at the applicable NAV. Check the scheme's risk, fees and horizon. "
                          "Use My plan to simulate a monthly amount or Compare funds to explore historical prices.",
                          FundAction(kind="compare"), [FEES, PLAN])
        return await _research(text, previous, amount, years)
    except FundQuestionError as exc:
        return _reply(str(exc), FundAction(kind="compare"), [FEES])
    except Exception:
        log.exception("Unable to load mutual fund chat data")
        return get_minimal_safe_structure("I couldn't verify mutual fund data. Please try again shortly.")

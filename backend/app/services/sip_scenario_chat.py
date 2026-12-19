"""Read-only SIP illustrations for chat, matching Flutter's month-end simulator."""
import math
import re

from pydantic import ValidationError

from app.ml.chat_response_schema import FundAction, SipScenarioAction
from app.services.fund_monitor import account_mix

SCENARIOS = "Show return scenarios for my SIP"
EXAMPLE = "Project a ₹5,000 monthly SIP for 10 years"
INFLATION = "What if inflation is 6%?"
STEP = "What if I step up the SIP by 5% annually?"
_TARGET = "Set a goal of ₹10 lakh in today's rupees"
_MONEY = re.compile(
    r"(?<![\w.])(?P<currency>₹|rs\.?|inr)?\s*(?P<value>-?\d+(?:,\d{2,3})*(?:\.\d+)?)"
    r"\s*(?P<unit>crores?|cr|lakhs?|lacs?|k)?\b(?!\s*(?:%|years?|yrs?|months?|percent)\b|%)")
_TERM = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*[- ]?(years?|yrs?|months?)\b")
_PERCENT = r"(-?\d+(?:\.\d+)?)\s*%"
_INFLATION = r"(?:annual\s+|yearly\s+)?inflation(?: rate)?"
_STEP = (r"(?:(?:annual |yearly )?(?:sip )?step[ -]?up(?: (?:my |the )?sip)?|"
         r"(?:annual|yearly|sip|income) (?:increase|growth)|(?:increase|increasing|raise) (?:my |the )?sip|"
         r"sip (?:grows|increases)|increase (?:each|every) year)")
_LINK = (r"\s*(?:(?:at|to|is|of|by|=|:|were|was|"
         r"(?:rises|goes|increases|drops|falls|changes|decreases) to)\s*)?")


class ScenarioError(ValueError):
    """Safe input guidance for a chat reply."""


def _cash(value):
    return f"₹{value:,.2f}".removesuffix(".00")


def _money(text):
    amounts = {}
    for match in _MONEY.finditer(text):
        left, right = text[:match.start()].strip(), text[match.end():].strip()
        if re.match(r"(?:%|[- ]?(?:years?|yrs?|months?|percent)\b)", right):
            continue
        unit = match["unit"] or ""
        factor = (1e7 if unit.startswith("cr") else 1e5 if unit.startswith("la")
                  else 1000 if unit == "k" else 1)
        value = float(match["value"].replace(",", "")) * factor
        if re.search(r"\b(?:initial(?: amount| balance)?|starting (?:amount|balance)|lump ?sum|start with|already have)"
                     r"(?: of| is| to)?$", left) or re.match(r"(?:initial|starting balance|lump ?sum|already saved)\b", right):
            name = "initial_amount"
        elif re.match(r"(?:per month|a month|every month|monthly|/month|sip)\b", right):
            name = "monthly_sip"
        elif (re.search(r"\b(?:goal|target|corpus|reach|save|need|want|accumulate|worth|costs?)"
                        r"(?: amount)?(?: of| is| to|:)?$", left)
              or re.match(r"(?:(?:retirement|education) )?(?:goal|target|corpus|in today|today)\b", right)):
            name = "target_amount"
        elif (match["currency"] or unit or re.search(r"\b(?:invest|sip|sip of|sip to|monthly|contribute)$", left)):
            name = "monthly_sip"
        else:
            continue
        if name in amounts:
            raise ScenarioError("Please label the monthly SIP, starting balance and goal amount separately.")
        if name == "monthly_sip":
            if not value.is_integer() or not 1 <= value <= 100_000_000:
                raise ScenarioError("Enter a whole monthly SIP between ₹1 and ₹10 crore.")
            value = int(value)
        amounts[name] = value
    return amounts


def _percentages(text):
    text = re.sub(r"\s*percent\b", "%", text)
    options = {}
    # Consume labelled percentages before interpreting the remaining return rates.
    for key, label in (("inflation_pct", _INFLATION), ("annual_income_growth_pct", _STEP)):
        for pattern in (rf"\b{label}{_LINK}{_PERCENT}", rf"{_PERCENT}\s*{label}\b"):
            match = re.search(pattern, text)
            if match:
                options[key] = float(match[1])
                text = text[:match.start()] + " " + text[match.end():]
                break
        if key in options and not 0 <= options[key] <= 30:
            raise ScenarioError("Inflation and yearly SIP increases must each be between 0% and 30%.")
    if re.search(r"\b(?:no|zero|without) inflation\b", text):
        options["inflation_pct"] = 0
    if re.search(r"\b(?:no step[ -]?up|flat sip|no yearly increase)\b", text):
        options["annual_income_growth_pct"] = 0
    if re.search(r"\binflation\b[^%.,]{0,32}\d+(?:\.\d+)?\s*%", text) and not re.search(
            r"\b(?:returns?|baseline|optimistic|pessimistic)\b", text):
        raise ScenarioError("Please label inflation clearly, for example ‘6% inflation’.")
    # Support both '8%, 10%, 12%' and '8, 10 and 12%'.
    triple = re.search(r"(?<![\d.,])(-?\d+(?:\.\d+)?)%?\s*,\s*(-?\d+(?:\.\d+)?)%?"
                       r"\s*(?:,\s*(?:and\s+)?|and\s+)(-?\d+(?:\.\d+)?)\s*%", text)
    if triple:
        rates = [float(v) for v in triple.groups()]
        text = text[:triple.start()] + text[triple.end():]
    else:
        rates = []
    rates.extend(float(v) for v in re.findall(_PERCENT, text))
    if rates:
        if len(rates) == 1:
            base = rates[0]
            rates = [max(-20, base - 3), base, min(30, base + 3)]
        if len(rates) != 3 or not -20 <= rates[0] <= rates[1] <= rates[2] <= 30:
            raise ScenarioError("Give one baseline or three increasing annual returns from −20% to 30%. "
                                "Label inflation and yearly SIP increases separately.")
        options["rates"] = rates
    return options


def _parse(text):
    fields = {**_money(text), **_percentages(text)}
    terms = _TERM.findall(text)
    if terms:
        months = sum(float(n) * (1 if u.startswith("month") else 12) for n, u in terms)
        if (len(terms) > 2 or (len(terms) == 2 and not (terms[0][1].startswith("y")
                and terms[1][1].startswith("month"))) or not months.is_integer() or not 1 <= months <= 600):
            raise ScenarioError("Use one duration between 1 and 600 whole months.")
        fields["months"] = int(months)
    # A display request ("show purchasing power today") must never rebase the goal.
    mentions_goal = "target_amount" in fields or re.search(r"\b(?:goal|target|corpus)\b", text)
    if mentions_goal and re.search(r"\b(?:future (?:rupees|money|amount|target)|already adjusted)\b", text):
        fields["target_is_today"] = False
    elif mentions_goal and re.search(r"\b(?:today|current (?:prices?|cost)|present[- ]day|"
                                     r"inflate (?:my |the )?goal)\b", text):
        fields["target_is_today"] = True
    return fields


def _factors(action, rate):
    factor = (1 + rate / 100) ** (1 / 12)
    initial, annuity, step = action.initial_amount, 0.0, 1.0
    for month in range(action.months):
        if month and month % 12 == 0:
            step *= 1 + action.annual_income_growth_pct / 100
        initial *= factor
        annuity = annuity * factor + step
    return initial, annuity


def _future_target(action):
    if action.target_amount is None or not action.target_is_today:
        return action.target_amount
    return action.target_amount * (1 + action.inflation_pct / 100) ** (action.months / 12)


def _summary(action):
    a = action
    basis = "Allocated SIP" if a.from_funds else "Hypothetical SIP"
    lines = [f"{basis} · {_cash(a.monthly_sip)} monthly for {a.months} months · "
             f"{_cash(a.initial_amount)} starting balance · {a.annual_income_growth_pct:g}% yearly SIP increase."]
    discount = (1 + a.inflation_pct / 100) ** (a.months / 12)
    target = _future_target(a)
    if target is not None:
        if a.target_is_today:
            lines.append(f"{a.goal_name} · {_cash(a.target_amount)} today becomes {_cash(target)} at the goal date.")
        else:
            lines.append(f"{a.goal_name} · {_cash(target)} in future rupees.")
    lines.append(f"Annual return scenarios at {a.inflation_pct:g}% inflation")
    for label, rate in zip(("Lower", "Baseline", "Higher"), a.rates):
        initial, annuity = _factors(a, rate)
        value = initial + a.monthly_sip * annuity
        line = f"• {label} {rate:g}% · {_cash(value)} future value · {_cash(value / discount)} in today’s rupees"
        if target is not None:
            gap = target - value
            needed = max(0, math.ceil((target - initial) / annuity - 1e-8))
            difference = "on target" if abs(gap) < .005 else f"{'shortfall' if gap > 0 else 'surplus'} {_cash(abs(gap))}"
            line += f" · {difference} · starting SIP needed {_cash(needed)}/month"
        lines.append(line)
    lines.append("Illustrative month-end payments, excluding taxes and fees. Check affordability before increasing "
                 "contributions. Your plan is unchanged.")
    return "\n".join(lines)


async def scenario_reply(text, user_id, previous):
    previous = previous or {}
    try:
        fields = _parse(text)
        saved = bool(re.search(r"\b(?:my (?:current |saved |recommended )?(?:plan|sip mix|fund mix|allocation)|"
                               r"my (?:current|saved|recommended) sip|based on my|my risk profile)\b", text))
        full_example = "monthly_sip" in fields and "months" in fields
        prior = None
        if (previous.get("kind") == "scenario" and not full_example
                and not saved and text != SCENARIOS.casefold()):
            prior = SipScenarioAction.model_validate(previous)
        solve = not prior and not saved and "target_amount" in fields and "months" in fields and not full_example
        personal = prior.from_funds if prior else saved or not (full_example or solve)
        notes = []
        if personal:
            requested = fields.get("monthly_sip", prior.monthly_sip if prior else None)
            if requested is None and previous.get("split") and not saved:
                requested = previous["monthly_sip"]
            horizon = fields.get("months", prior.months if prior else None)
            account = await account_mix(user_id, requested_sip=requested, months=horizon)
            mix = account.mix
            if mix["status"] != "ready":
                return (" ".join(mix["warnings"]) + " For a standalone example give a monthly SIP and duration.",
                        FundAction(kind="plan"), [EXAMPLE])
            defaults = dict(mix["scenario"])
            if requested and requested > defaults["monthly_sip"]:
                notes.append("The illustration uses only the currently allocated SIP within your budget.")
            if horizon and horizon > defaults["months"]:
                notes.append("The duration is capped at your saved goal horizon.")
            if mix["remaining"]:
                notes.append(f"{_cash(mix['remaining'])} remains unallocated.")
            if "retire" in text and "retire" not in defaults["goal_name"].casefold():
                notes.append(f"The saved goal is {defaults['goal_name']}.")
            fields.pop("monthly_sip", None)
            fields.pop("months", None)
        else:
            defaults = dict(goal_name="Goal", initial_amount=0, annual_income_growth_pct=0,
                            annual_return_pct=8)
            if solve:
                defaults["monthly_sip"] = 1  # Validate the horizon and target before solving.
        base = defaults.pop("annual_return_pct")
        defaults.update(inflation_pct=5, rates=[max(-20, base - 3), base, min(30, base + 3)])
        if prior:
            defaults.update(prior.model_dump(exclude={"monthly_sip", "months", "goal_name"} if personal else set()))
        if not prior and not personal and "rates" not in fields:
            notes.append("The example assumes an 8% annual baseline return.")
        defaults.update(fields)
        defaults["from_funds"] = personal
        action = SipScenarioAction.model_validate(defaults)
        if solve:
            initial, annuity = _factors(action, action.rates[1])
            monthly = max(0, math.ceil((_future_target(action) - initial) / annuity - 1e-8))
            if monthly > 100_000_000:
                raise ScenarioError("The estimated SIP exceeds ₹10 crore per month. Try a longer horizon.")
            if monthly == 0:
                raise ScenarioError("The starting balance already covers the baseline target. "
                                    "Give a monthly SIP to compare further contributions.")
            action = action.model_copy(update={"monthly_sip": monthly})
            notes.append("The comparison uses the starting SIP needed at the baseline return.")
        chips = [INFLATION if action.inflation_pct != 6 else "What if inflation is 4%?",
                 STEP if action.annual_income_growth_pct != 5 else "Use a flat SIP"]
        if action.target_amount is None:
            chips.append(_TARGET)
        else:
            chips.append("Use future rupees for the goal" if action.target_is_today
                         else "Treat the goal as today’s cost")
        return "\n".join([*notes, _summary(action)]), action, chips
    except ScenarioError as exc:
        return str(exc), FundAction(kind="plan"), [EXAMPLE, SCENARIOS]
    except ValidationError:
        return ("Please check the goal and starting balance. Use a positive goal up to ₹1,000 crore "
                "and a starting balance between ₹0 and ₹100 crore.", FundAction(kind="plan"), [EXAMPLE])

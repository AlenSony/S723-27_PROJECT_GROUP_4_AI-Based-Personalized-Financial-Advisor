"""Goal-constrained monthly SIP proposals. No trades or changes to the saved plan."""
import math
from statistics import mean, median, pstdev

from app.ml.risk_profiler import compute_goal_effective_category
from app.services.fund_data import RISK_LEVELS, SCHEMES, recent
from app.services.recommendation_engine import _profile_constraints
from app.services.surplus_calculator import compute_investable_surplus

# Application policy, not a SEBI mapping. We never raise the user's risk limit.
RISK_CAP = {"Conservative": "Low to Moderate", "Moderate": "Moderate", "Aggressive": "Very High"}
MIX = {
    "Conservative": {"Overnight": 60, "Liquid": 40},
    "Moderate": {"Money market": 50, "Arbitrage": 30, "Liquid": 20},
    "Aggressive": {"Nifty 50 index": 50, "Flexi cap": 25, "Conservative hybrid": 15, "Money market": 10},
}
ROLES = {
    "Overnight": "Limits exposure to interest rate changes through very short maturities.",
    "Liquid": "Provides short-term liquidity with some credit and interest rate risk.",
    "Money market": "Adds short-term debt exposure. Rates and issuer credit can affect returns.",
    "Arbitrage": "Diversifies across price spreads. Spreads can narrow or turn negative.",
    "Conservative hybrid": "Combines debt with some equity exposure. Both can lose value.",
    "Nifty 50 index": "Tracks large Indian companies. Equity prices can fall sharply.",
    "Flexi cap": "Adds actively managed equity across company sizes with market and manager risk.",
}


def _metrics(fund, reference, used):
    returns = fund["monthly"]
    volatility = pstdev(returns)
    # Rolling annual returns across 25 windows, compared with a category median.
    rolling = [math.prod(1 + x for x in returns[i:i+12]) - 1 for i in range(25)]
    peer = [math.prod(1 + x for x in reference[i:i+12]) - 1 for i in range(25)]
    return {
        "Risk-adjusted return": mean(returns) / max(volatility, 0.0001),
        "Consistency": sum(a >= b for a, b in zip(rolling, peer)),
        "Downside protection": -fund["drawdown_pct"],
        "Cost": -fund["expense_pct"],
        "Peer performance": mean(rolling) - mean(peer),
        "History": fund["history_days"],
        "Fund house diversity": int(fund["amc"] not in used),
        "Peer tracking": -pstdev(a - b for a, b in zip(returns, reference)),
    }


def rank_category(peers, used):
    """A score is comparable only inside the same category and snapshot."""
    category = peers[0]["category"]
    if category == "Nifty 50 index":
        weights = (10, 10, 10, 25, 5, 5, 10, 25)
    elif category in ("Overnight", "Liquid", "Money market"):
        weights = (15, 20, 25, 20, 5, 5, 10, 0)
    else:
        weights = (25, 20, 15, 15, 10, 5, 10, 0)
    reference = [median(month) for month in zip(*(p["monthly"] for p in peers))]
    stats = [_metrics(f, reference, used) for f in peers]
    ranked = []
    for fund, metrics in zip(peers, stats):
        points = {}
        for (key, value), weight in zip(metrics.items(), weights):
            if not weight:
                continue
            # Midrank handles ties without rewarding arbitrary data ordering.
            percentile = sum((s[key] < value) + 0.5 * (s[key] == value) for s in stats) / len(stats)
            points[key] = round(weight * percentile, 2)
        ranked.append((round(sum(points.values()), 1), fund, points))
    return sorted(ranked, key=lambda r: (-r[0], r[1]["expense_pct"], r[1]["code"]))


def _allocate(funds, category, months, budget):
    mix = MIX[category] if months >= 12 else {"Overnight": 100}
    result, used, skipped = [], set(), []
    cap = RISK_LEVELS.index(RISK_CAP[category])
    # Whole rupees, using largest remainders. An unavailable portion stays in cash.
    amounts = {k: budget * v // 100 for k, v in mix.items()}
    order = sorted(mix, key=lambda k: budget * mix[k] % 100, reverse=True)
    for key in order[:budget - sum(amounts.values())]:
        amounts[key] += 1
    for bucket, amount in amounts.items():
        peers = [f for f in funds if f["category"] == bucket]
        eligible = {}
        for fund in peers:
            minimums = [value for value, count in fund["sip_terms"] if count <= months]
            if (minimums and amount >= min(minimums)
                    and RISK_LEVELS.index(fund["risk"]) <= cap):
                eligible[fund["code"]] = min(minimums)
        if not eligible or len(peers) < 2:
            skipped.append(bucket)
            continue
        ranked = [pick for pick in rank_category(peers, used) if pick[1]["code"] in eligible]
        # Break close calls in favour of a new fund house without displacing
        # a substantially higher-scoring eligible fund.
        score, fund, points = next((pick for pick in ranked
                                    if pick[0] >= ranked[0][0] - 5 and pick[1]["amc"] not in used),
                                   ranked[0])
        reason = ROLES[bucket]
        if fund["code"] != ranked[0][1]["code"]:
            reason += " A similarly scored option uses a fund house already in your mix. This choice adds a different fund house."
        elif len(ranked) == 1:
            reason += " Only this scheme in the group passed your SIP and risk checks."
        else:
            reason += " This scheme ranked first among the eligible options in its category."
        used.add(fund["amc"])
        public = {k: v for k, v in fund.items() if k not in ("monthly", "history_days", "sip_terms")}
        result.append(dict(**public, monthly_amount=amount, weight_pct=mix[bucket],
                           min_sip=eligible[fund["code"]], score=score, points=points,
                           peer_count=len(peers), reason=reason))
    return result, skipped


def recommend_funds(profile, summaries, plan, snapshot, today):
    notes = []
    response = dict(status="ready", warnings=notes, funds=[], updated=None,
                    budget=0, allocated=0, remaining=0, coverage=0, catalogue=len(SCHEMES))

    def pause(status, message):
        notes.append(message)
        return {**response, "status": status}

    category, constraints, reason = _profile_constraints(profile)
    if reason or not category:
        return pause("profile", reason or "Complete your risk profile to see a personalized SIP mix.")
    notes.extend(constraints)
    surplus = compute_investable_surplus(summaries)
    if not surplus["sufficient_data"]:
        return pause("statements", "Upload at least three complete statement months to check affordability.")
    if surplus["emergency_fund_status"] != "adequate":
        return pause("reserves", "Check your emergency reserves before committing to a monthly SIP.")
    limit = surplus["monthly_surplus"]
    recent_cash = (profile.get("guidance") or {}).get("monthly_cash_surplus")
    if recent_cash is not None:
        if not isinstance(recent_cash, (int, float)) or not math.isfinite(recent_cash):
            return pause("profile", "Recheck your cash flow in your risk profile.")
        limit = min(limit, recent_cash)
    if not math.isfinite(limit) or limit < 1:
        return pause("cash_flow", "Your statements leave no additional monthly budget for a new SIP.")
    if not plan or plan.monthly_sip < 1 or (plan.monthly_budget is not None and plan.monthly_budget < 1):
        return pause("plan", "Save a positive SIP and a goal duration in My plan to see your fund mix.")
    budget = math.floor(min(plan.monthly_sip, plan.monthly_budget or limit, limit))
    if budget < plan.monthly_sip:
        notes.append("This proposed SIP is capped at your budget and available surplus, in whole rupees. Your saved plan is unchanged.")
    months = plan.months
    if months < 6:
        return pause("plan", "This shortlist requires at least six monthly instalments.")
    effective = compute_goal_effective_category(category, months / 12)
    if effective != category:
        notes.append(f"Your {months}-month goal limits this mix to {effective} risk.")
    response.update(profile=effective, risk_limit=RISK_CAP[effective], goal=plan.goal_name,
                    months=months, budget=budget, remaining=budget)
    if not snapshot or not recent(snapshot["updated"], today, 2):
        return pause("data", "Waiting for a current fund snapshot. Check again after the next refresh.")
    funds = [f for f in snapshot["funds"] if f["code"] in SCHEMES and f["risk"] in RISK_LEVELS
             and recent(f["nav_date"], today) and recent(f["disclosure_date"], today)
             and recent(f["expense_date"], today, 14)]
    response.update(updated=snapshot["updated"], coverage=len(funds))
    picks, skipped = _allocate(funds, effective, months, budget)
    if skipped:
        notes.append("No qualifying SIP or insufficient peer data for " + ", ".join(skipped)
                     + ". That amount stays unallocated.")
    if not picks:
        return pause("unmatched", "No funds meet all the current checks for this budget and goal.")
    allocated = sum(f["monthly_amount"] for f in picks)
    response.update(funds=picks, allocated=allocated, remaining=budget - allocated)
    # Keep the planner on the same goal and budget as this particular shortlist.
    # Neither unallocated cash nor manually tracked units are new contributions.
    response["scenario"] = {
        "goal_name": plan.goal_name, "months": months, "monthly_sip": allocated,
        "initial_amount": plan.initial_amount, "target_amount": plan.target_amount,
        "annual_return_pct": plan.annual_return_pct,
        "annual_income_growth_pct": plan.annual_income_growth_pct,
    }
    return response

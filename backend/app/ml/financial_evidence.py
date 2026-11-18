"""Select current statement evidence and produce deterministic goal guidance."""

from datetime import date
from math import isfinite


EVIDENCE_WINDOW_MONTHS = 6
REQUIRED_MONTHS = 3


def month_index(month):
    try:
        day = date.fromisoformat(month + "-01")
    except (TypeError, ValueError):
        return None
    return day.year * 12 + day.month


def recent_statement_months(summaries, *, today=None):
    """Use the latest usable complete months from a bounded calendar window."""
    today = today or date.today()
    current = today.year * 12 + today.month
    valid = {}
    observed = []
    for row in summaries:
        month = row.get("month")
        index = month_index(month)
        if index is None or index >= current or row.get("is_partial_month", False):
            continue
        observed.append(month)
        try:
            metrics = [float(row[key]) for key in ("total_income", "total_essential", "total_recurring_obligation")]
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if all(isfinite(value) and value >= 0 for value in metrics) and current - index <= EVIDENCE_WINDOW_MONTHS:
            valid[month] = row
    months = sorted(valid)[-REQUIRED_MONTHS:]
    latest = max(observed, default=None)
    return [valid[month] for month in months], {
        "months": months,
        "latest_complete_month": latest,
        "status": "current" if len(months) == REQUIRED_MONTHS else
                  "stale" if latest and current - month_index(latest) > EVIDENCE_WINDOW_MONTHS else "insufficient",
    }


def planning_guidance(evidence, confidence, goals, *, expired=False):
    """Give the user a next action and compare combined goal needs with cash flow."""
    coverage = evidence.get("statement_coverage", {})
    surplus = evidence.get("monthly_cash_surplus")
    reserves = evidence.get("emergency_fund_months")
    required = []
    for goal in goals:
        target, years = goal.get("target_amount"), goal.get("horizon_years")
        if isinstance(target, (int, float)) and isfinite(target) and target > 0 and isinstance(years, (int, float)) and isfinite(years) and years > 0:
            required.append(target / max(1, years * 12))
    total = sum(required)
    monthly_need = round(total, 2) if required and isfinite(total) else None

    if expired or coverage.get("status") == "stale":
        status, message = "verify_finances", "Update your assessment and upload recent statements before planning monthly contributions."
    elif evidence.get("confidence_reason") == "income_disagreement":
        status, message = "verify_finances", "Check the difference between your declared income and recent statement income before planning monthly contributions."
    elif evidence.get("confidence_reason") == "unclassified_spending":
        status, message = "verify_finances", "Review unclear transactions before planning monthly contributions."
    elif confidence == "low" or surplus is None:
        status, message = "verify_finances", "Add recent statements with complete income and expense records before planning monthly contributions."
    elif surplus <= 0:
        status, message = "cash_flow_first", "Review expenses and obligations before committing money to new goals."
    elif reserves is None:
        status, message = "verify_reserves", "Confirm how much cash you can access before committing money to goals."
    elif reserves < 3:
        status, message = "build_reserves", "Prioritize building accessible reserves before committing the monthly surplus to longer-term goals."
    elif (evidence.get("debt_to_income_ratio") or 0) >= 0.40:
        status, message = "review_debt", "Review your existing debt payments before taking on additional monthly commitments."
    elif monthly_need is not None and monthly_need > surplus:
        status, message = "adjust_goals", "The combined monthly amount for your priced goals exceeds recent cash surplus. Consider adjusting targets or timelines."
    else:
        status, message = "plan_goals", "Compare your goal timelines and withdrawal needs before allocating your recent cash surplus."
    return {
        "status": status,
        "message": message,
        "statement_coverage": coverage,
        "monthly_cash_surplus": surplus if not expired and confidence != "low" else None,
        "combined_monthly_goal_need": monthly_need,
    }

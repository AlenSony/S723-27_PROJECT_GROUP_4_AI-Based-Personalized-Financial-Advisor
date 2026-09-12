"""
Deterministic Risk Profiler Module.

Computes two separate, independently-derived scores:
  1. Risk TOLERANCE: Stated preference questionnaire, scored deterministically.
  2. Risk CAPACITY: Objective function of the user's actual financial data
     (income stability, debt burden, emergency fund coverage, disposable income ratio).

Reconciles them by taking the more conservative of the two. The LLM may only
narrate an already-computed risk profile, never compute or override one itself.
"""

from typing import Any, Dict, List, Optional


# ── Part 1: Risk Tolerance Questionnaire & Scoring ───────────────────────────

RISK_TOLERANCE_QUESTIONNAIRE_VERSION = "v1"
"""Version identifier for the risk tolerance questionnaire structure and scoring."""

TOLERANCE_QUESTIONS: List[Dict[str, Any]] = [
    {
        "id": "age_bracket",
        "options": [
            ("under_30", 4),
            ("30_45", 3),
            ("46_60", 2),
            ("over_60", 1),
        ],
    },
    {
        "id": "time_horizon",
        "options": [
            ("under_2_years", 1),
            ("2_to_5_years", 2),
            ("5_to_10_years", 3),
            ("over_10_years", 4),
        ],
    },
    {
        "id": "dependents",
        "options": [
            ("none", 4),
            ("one_or_two", 3),
            ("three_or_more", 2),
        ],
    },
    {
        "id": "market_drop_reaction",
        "options": [
            ("sell_everything", 1),
            ("sell_some", 2),
            ("hold", 3),
            ("buy_more", 4),
        ],
    },
    {
        "id": "primary_goal",
        "options": [
            ("preserve_capital", 1),
            ("steady_growth", 3),
            ("maximize_growth", 4),
        ],
    },
    {
        "id": "investment_experience",
        "options": [
            ("none", 1),
            ("some", 2),
            ("experienced", 4),
        ],
    },
]

QUESTION_DISPLAY_TEXT: Dict[str, Dict[str, Any]] = {
    "age_bracket": {
        "text": "What is your current age bracket?",
        "options": {
            "under_30": "Under 30 years old",
            "30_45": "30 to 45 years old",
            "46_60": "46 to 60 years old",
            "over_60": "Over 60 years old",
        },
    },
    "time_horizon": {
        "text": "What is your investment or financial planning time horizon?",
        "options": {
            "under_2_years": "Short term (under 2 years)",
            "2_to_5_years": "Medium term (2 to 5 years)",
            "5_to_10_years": "Long term (5 to 10 years)",
            "over_10_years": "Very long term (over 10 years)",
        },
    },
    "dependents": {
        "text": "How many financial dependents do you support?",
        "options": {
            "none": "No dependents",
            "one_or_two": "1 to 2 dependents",
            "three_or_more": "3 or more dependents",
        },
    },
    "market_drop_reaction": {
        "text": "If your portfolio dropped 20% during a market correction, what would you do?",
        "options": {
            "sell_everything": "Sell everything immediately to prevent further loss",
            "sell_some": "Sell some assets to reduce risk exposure",
            "hold": "Hold steady and wait for the market to recover",
            "buy_more": "Buy more assets at discounted prices",
        },
    },
    "primary_goal": {
        "text": "What is your primary financial goal?",
        "options": {
            "preserve_capital": "Capital preservation (minimize chance of any loss)",
            "steady_growth": "Steady, balanced growth with moderate fluctuations",
            "maximize_growth": "Maximize long-term wealth, accepting higher volatility",
        },
    },
    "investment_experience": {
        "text": "How would you describe your investment experience?",
        "options": {
            "none": "None (first-time investor)",
            "some": "Some (fixed deposits, basic mutual funds)",
            "experienced": "Experienced (equities, index funds, active investing)",
        },
    },
}


class RiskToleranceValidationError(ValueError):
    """Raised when questionnaire responses are missing or invalid."""
    pass


def score_risk_tolerance(responses: Dict[str, str]) -> Dict[str, Any]:
    """
    Score questionnaire responses deterministically.

    responses: {question_id: selected_option_id}.
    Validates that every question in TOLERANCE_QUESTIONS has a valid response.
    Bands the total into:
      - Conservative: lowest third of possible score range
      - Moderate: middle third of possible score range
      - Aggressive: top third of possible score range
    Boundaries are dynamically derived from TOLERANCE_QUESTIONS.

    Returns:
      {
          "tolerance_score": int,
          "tolerance_category": str,
          "questionnaire_version": RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
      }
    """
    if not isinstance(responses, dict):
        raise RiskToleranceValidationError("Responses must be provided as a key-value mapping.")

    # Validate each question
    total_score = 0
    min_possible = 0
    max_possible = 0

    for q in TOLERANCE_QUESTIONS:
        qid = q["id"]
        options_dict = dict(q["options"])
        min_possible += min(options_dict.values())
        max_possible += max(options_dict.values())

        if qid not in responses:
            raise RiskToleranceValidationError(f"Missing response for question '{qid}'.")

        selected_option = responses[qid]
        if selected_option not in options_dict:
            raise RiskToleranceValidationError(
                f"Invalid option '{selected_option}' for question '{qid}'. Valid options: {list(options_dict.keys())}."
            )

        total_score += options_dict[selected_option]

    # Dynamically derive 3 equal-width bands from the theoretical min and max
    # e.g., min=7, max=24 -> span=17 -> band_width = 17/3 ≈ 5.67
    # Conservative <= 7 + 5.67 (12.67 -> <= 12)
    # Moderate <= 7 + 2 * 5.67 (18.33 -> <= 18)
    # Aggressive > 18.33 (19..24)
    band_width = (max_possible - min_possible) / 3.0
    conservative_ceiling = min_possible + band_width
    moderate_ceiling = min_possible + (2.0 * band_width)

    if total_score <= conservative_ceiling:
        tolerance_category = "Conservative"
    elif total_score <= moderate_ceiling:
        tolerance_category = "Moderate"
    else:
        tolerance_category = "Aggressive"

    return {
        "tolerance_score": total_score,
        "tolerance_category": tolerance_category,
        "questionnaire_version": RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    }


# ── Part 2: Risk Capacity Thresholds & Computation ───────────────────────────

# Named capacity thresholds (policy decisions, subject to empirical calibration)
INCOME_STABILITY_CV_LOW = 0.15     # coefficient of variation below this = stable income
INCOME_STABILITY_CV_HIGH = 0.35    # above this = unstable
DEBT_BURDEN_LOW = 0.20             # recurring obligation / income
DEBT_BURDEN_HIGH = 0.40
EMERGENCY_FUND_MONTHS_LOW = 3.0    # months of essential expense covered by buffer
EMERGENCY_FUND_MONTHS_HIGH = 6.0
DISPOSABLE_INCOME_RATIO_LOW = 0.10 # disposable / income
DISPOSABLE_INCOME_RATIO_HIGH = 0.20

CATEGORY_RANKS = {
    "Conservative": 1,
    "Moderate": 2,
    "Aggressive": 3,
}
RANK_TO_CATEGORY = {
    1: "Conservative",
    2: "Moderate",
    3: "Aggressive",
}


def compute_risk_capacity(
    monthly_reliable_income: float,
    income_stability_cv: float,
    recurring_obligation: float,
    essential_expense: float,
    disposable_income: float,
    emergency_fund_months: Optional[float],
) -> Dict[str, Any]:
    """
    Compute objective financial risk capacity across four factors:
      - Income stability (CV)
      - Debt burden (recurring_obligation / monthly_reliable_income)
      - Emergency fund coverage (months of essential expenses)
      - Disposable income ratio (disposable_income / monthly_reliable_income)

    The overall capacity_category is the MOST CONSERVATIVE of the four factors
    (capacity is only as high as its weakest supporting factor).
    An emergency fund below LOW (or absent) acts as a hard override forcing
    Conservative regardless of other factors.

    If monthly_reliable_income <= 0 or emergency_fund_months is None, returns
    capacity_category="insufficient_data" with an explanatory reason in evidence.
    """
    evidence: Dict[str, Any] = {
        "monthly_reliable_income": round(float(monthly_reliable_income), 2),
        "income_stability_cv": round(float(income_stability_cv), 4),
        "recurring_obligation": round(float(recurring_obligation), 2),
        "essential_expense": round(float(essential_expense), 2),
        "disposable_income": round(float(disposable_income), 2),
        "emergency_fund_months": round(float(emergency_fund_months), 2) if emergency_fund_months is not None else None,
    }

    # Insufficient data checks
    if monthly_reliable_income <= 0:
        evidence["reason"] = "Monthly reliable income is zero or negative."
        return {
            "capacity_category": "insufficient_data",
            "factor_breakdown": {
                "income_stability": "insufficient_data",
                "debt_burden": "insufficient_data",
                "emergency_fund": "insufficient_data",
                "disposable_income": "insufficient_data",
            },
            "evidence": evidence,
        }

    if emergency_fund_months is None:
        evidence["reason"] = "Emergency fund coverage cannot be estimated (no balance or savings data available)."
        return {
            "capacity_category": "insufficient_data",
            "factor_breakdown": {
                "income_stability": "insufficient_data",
                "debt_burden": "insufficient_data",
                "emergency_fund": "insufficient_data",
                "disposable_income": "insufficient_data",
            },
            "evidence": evidence,
        }

    # 1. Income stability factor (lower CV = more stable = higher capacity)
    if income_stability_cv <= INCOME_STABILITY_CV_LOW:
        stability_band = "Aggressive"
    elif income_stability_cv > INCOME_STABILITY_CV_HIGH:
        stability_band = "Conservative"
    else:
        stability_band = "Moderate"

    # 2. Debt burden factor (lower obligation ratio = higher capacity)
    debt_burden_ratio = recurring_obligation / monthly_reliable_income
    evidence["debt_burden_ratio"] = round(debt_burden_ratio, 4)
    if debt_burden_ratio <= DEBT_BURDEN_LOW:
        debt_burden_band = "Aggressive"
    elif debt_burden_ratio > DEBT_BURDEN_HIGH:
        debt_burden_band = "Conservative"
    else:
        debt_burden_band = "Moderate"

    # 3. Emergency fund coverage (months)
    # Hard override: below LOW forces Conservative regardless of other factors
    if emergency_fund_months < EMERGENCY_FUND_MONTHS_LOW:
        emergency_fund_band = "Conservative"
    elif emergency_fund_months >= EMERGENCY_FUND_MONTHS_HIGH:
        emergency_fund_band = "Aggressive"
    else:
        emergency_fund_band = "Moderate"

    # 4. Disposable income ratio (higher ratio = higher capacity)
    disposable_ratio = disposable_income / monthly_reliable_income
    evidence["disposable_income_ratio"] = round(disposable_ratio, 4)
    if disposable_ratio < DISPOSABLE_INCOME_RATIO_LOW:
        disposable_band = "Conservative"
    elif disposable_ratio >= DISPOSABLE_INCOME_RATIO_HIGH:
        disposable_band = "Aggressive"
    else:
        disposable_band = "Moderate"

    factor_breakdown = {
        "income_stability": stability_band,
        "debt_burden": debt_burden_band,
        "emergency_fund": emergency_fund_band,
        "disposable_income": disposable_band,
    }

    # Minimum of the four factors: weakest factor dictates capacity
    min_rank = min(CATEGORY_RANKS[b] for b in factor_breakdown.values())
    capacity_category = RANK_TO_CATEGORY[min_rank]

    # Explicit hard override verification: if emergency fund is Conservative,
    # capacity is unconditionally Conservative
    if emergency_fund_band == "Conservative":
        capacity_category = "Conservative"

    return {
        "capacity_category": capacity_category,
        "factor_breakdown": factor_breakdown,
        "evidence": evidence,
    }


# ── Part 3: Reconciliation & Orchestration ───────────────────────────────────

def reconcile_risk_profile(
    tolerance_category: str,
    capacity_category: str,
) -> Dict[str, Any]:
    """
    Ordinal ranking: Conservative < Moderate < Aggressive.
    final_category is the MORE CONSERVATIVE (lower-ranked) of the two.

    If capacity_category is "insufficient_data", falls back to tolerance_category
    alone as final_category, setting used_tolerance_only=True and mismatch=False.
    """
    if capacity_category == "insufficient_data":
        return {
            "final_category": tolerance_category,
            "tolerance_category": tolerance_category,
            "capacity_category": "insufficient_data",
            "mismatch": False,
            "used_tolerance_only": True,
        }

    tol_rank = CATEGORY_RANKS.get(tolerance_category, 1)
    cap_rank = CATEGORY_RANKS.get(capacity_category, 1)

    final_rank = min(tol_rank, cap_rank)
    final_category = RANK_TO_CATEGORY[final_rank]
    mismatch = (tolerance_category != capacity_category)

    return {
        "final_category": final_category,
        "tolerance_category": tolerance_category,
        "capacity_category": capacity_category,
        "mismatch": mismatch,
        "used_tolerance_only": False,
    }


def build_risk_profile(
    user_id: str,
    tolerance_responses: Dict[str, str],
    financial_inputs: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Pure orchestrator function.
    Scores tolerance, computes capacity from pre-extracted financial inputs,
    and reconciles the two.
    """
    tolerance_result = score_risk_tolerance(tolerance_responses)
    capacity_result = compute_risk_capacity(**financial_inputs)

    reconciliation = reconcile_risk_profile(
        tolerance_category=tolerance_result["tolerance_category"],
        capacity_category=capacity_result["capacity_category"],
    )

    return {
        "user_id": user_id,
        "tolerance_responses": tolerance_responses,
        "questionnaire_version": tolerance_result["questionnaire_version"],
        "tolerance_score": tolerance_result["tolerance_score"],
        "tolerance_category": tolerance_result["tolerance_category"],
        "capacity_category": capacity_result["capacity_category"],
        "factor_breakdown": capacity_result["factor_breakdown"],
        "evidence": capacity_result["evidence"],
        "final_category": reconciliation["final_category"],
        "mismatch": reconciliation["mismatch"],
        "used_tolerance_only": reconciliation["used_tolerance_only"],
    }

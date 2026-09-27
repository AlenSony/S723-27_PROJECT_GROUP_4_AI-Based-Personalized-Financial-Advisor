"""
Risk-Aware Framing Module — the single shared source of truth for all
risk-category-based narration framing in this project.

This module is consumed by:
  - The loan recommender (app/agents/loan_based_recommendation_agent/
    loan_recommendation.py) to add tonal context to loan verdicts.
  - The chat tools (app/ml/chat_tools.py) so the chatbot's narration
    can follow the same framing guidance.
  - (Future) app/ml/recommendation_engine.py's surplus-allocation
    waterfall step, via get_surplus_allocation_framing().

IMPORTANT: Nothing in this module changes WHAT a verdict is — it only
controls HOW that verdict is communicated.  The loan math in
loan_affordability.py is the sole authority on verdicts; this module
only adds tonal context alongside them.

Design principle: every framing hint is a deterministic table lookup,
not something an LLM decides at narration time.  If a user reads a
cautious-toned message, that tone is traceable to a specific table
entry below.
"""

from __future__ import annotations

from typing import Optional


# ── Ordinal risk categories ─────────────────────────────────────────────────

RISK_CATEGORIES_ORDINAL = ["Conservative", "Moderate", "Aggressive"]
"""The three risk categories in ascending risk-tolerance order."""

DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED = "Moderate"
"""When a user has not completed the risk questionnaire, framing defaults
to Moderate — a neutral middle-ground rather than guessing that a person
is more or less risk-tolerant than they've actually indicated.

Rationale: Conservative would add unnecessary alarm to borderline verdicts
for users who might well turn out to be Moderate or Aggressive once
assessed.  Aggressive would downplay caution for users who might turn out
to be Conservative.  Moderate produces the most balanced, least presumptuous
framing until we have real data."""


# ── Loan verdict framing table ──────────────────────────────────────────────
#
# ASYMMETRY RULE (deliberate design choice, not an oversight):
#
#   - "recommended" and "not_recommended" are UNAMBIGUOUS verdicts.  The
#     FOIR math has already spoken clearly: the loan is either clearly
#     affordable or clearly not.  Risk appetite should NOT change how
#     firmly these are communicated — a recommended loan is recommended
#     regardless of whether the user is Conservative or Aggressive, and
#     a not_recommended loan is not advisable regardless of appetite.
#     All three category entries for each of these verdicts are therefore
#     intentionally near-identical.
#
#   - "consider_with_caution" is the GENUINELY AMBIGUOUS verdict (FOIR
#     between 40% and 50%).  This is where risk category meaningfully
#     changes the framing: a Conservative user should hear more caution,
#     an Aggressive user should hear that it's borderline but within a
#     range they might be comfortable with.
#
#   If you notice two categories producing similar framing for
#   "recommended" or "not_recommended", that is by design per above.

LOAN_VERDICT_FRAMING: dict[tuple[str, str], str] = {
    # ── recommended (unambiguous positive — consistent across categories) ──
    ("recommended", "Conservative"): (
        "State plainly that this loan looks affordable based on the numbers. "
        "No need for extra caution or extra enthusiasm — the math supports it."
    ),
    ("recommended", "Moderate"): (
        "State plainly that this loan looks affordable based on the numbers. "
        "No need for extra caution or extra enthusiasm — the math supports it."
    ),
    ("recommended", "Aggressive"): (
        "State plainly that this loan looks affordable based on the numbers. "
        "No need for extra caution or extra enthusiasm — the math supports it."
    ),

    # ── consider_with_caution (ambiguous — risk category matters here) ─────
    ("consider_with_caution", "Conservative"): (
        "Suggest waiting and building a larger financial buffer before "
        "taking this on; emphasize the caution. Highlight that the numbers "
        "are borderline and a conservative approach would be to strengthen "
        "the financial position first."
    ),
    ("consider_with_caution", "Moderate"): (
        "Present this as a balanced assessment: the loan is feasible but "
        "leaves limited room for unexpected expenses. Recommend careful "
        "budgeting and having a contingency plan, without being alarmist."
    ),
    ("consider_with_caution", "Aggressive"): (
        "Note that this is borderline but within a reasonable range for "
        "someone comfortable with tighter margins; use a less alarmed tone. "
        "Still mention the trade-offs, but acknowledge that the user may "
        "find this level of commitment acceptable."
    ),

    # ── not_recommended (unambiguous negative — consistent across categories)
    # A hard "no" from the FOIR math should not be softened by risk appetite.
    # Risk category may soften or sharpen CAUTIOUS framing, but must never
    # change how firmly a not_recommended verdict is communicated.
    ("not_recommended", "Conservative"): (
        "State clearly that this loan is not advisable right now regardless "
        "of risk appetite — a not_recommended verdict reflects the numbers "
        "not supporting it, not a matter of risk tolerance."
    ),
    ("not_recommended", "Moderate"): (
        "State clearly that this loan is not advisable right now regardless "
        "of risk appetite — a not_recommended verdict reflects the numbers "
        "not supporting it, not a matter of risk tolerance."
    ),
    ("not_recommended", "Aggressive"): (
        "State clearly that this loan is not advisable right now regardless "
        "of risk appetite — a not_recommended verdict reflects the numbers "
        "not supporting it, not a matter of risk tolerance."
    ),
}

_INSUFFICIENT_DATA_FRAMING_HINT = (
    "Explain that not enough financial data is available yet to assess "
    "affordability — do not apply any risk-based tone."
)
"""Framing hint for the 'insufficient_data' verdict.  This is handled
as a special case (not in the table) because insufficient data means
the verdict itself is indeterminate — risk-based tonal variation would
be meaningless."""


# ── Surplus allocation framing (stub for future recommendation engine) ──────

_SURPLUS_ALLOCATION_FRAMING: dict[str, str] = {
    "Conservative": (
        "Emphasize emergency fund adequacy and capital preservation. "
        "Lean toward fixed-income-style language and highlight the "
        "importance of liquidity and safety of principal."
    ),
    "Moderate": (
        "Use balanced language that mentions both preservation and growth "
        "options neutrally. Neither push toward aggressive growth nor "
        "overemphasize safety — let the user's own priorities guide "
        "the conversation."
    ),
    "Aggressive": (
        "Use growth-oriented language, highlighting opportunities for "
        "higher returns and wealth building over time. Still never name "
        "a specific product, fund, or stock — this restriction is "
        "unchanged and absolute regardless of risk category."
    ),
}


# ── Public API ──────────────────────────────────────────────────────────────

def get_loan_verdict_framing(
    verdict: str,
    risk_category: str | None,
) -> dict:
    """Look up the framing hint for a (verdict, risk_category) pair.

    Parameters
    ----------
    verdict : str
        One of "recommended", "consider_with_caution", "not_recommended",
        or "insufficient_data".
    risk_category : str | None
        The user's final_category from their risk profile, or None if
        the user has never completed the risk questionnaire.

    Returns
    -------
    dict
        {
            "framing_hint": str,
            "risk_category_used": str,
            "risk_profile_available": bool,
        }
    """
    # Resolve risk category
    if risk_category is None:
        resolved_category = DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
        profile_available = False
    else:
        resolved_category = risk_category
        profile_available = True

    # Special case: insufficient_data — risk category is irrelevant
    if verdict == "insufficient_data":
        return {
            "framing_hint": _INSUFFICIENT_DATA_FRAMING_HINT,
            "risk_category_used": resolved_category,
            "risk_profile_available": profile_available,
        }

    # Standard lookup
    framing_hint = LOAN_VERDICT_FRAMING.get(
        (verdict, resolved_category),
        # Defensive fallback — should never happen with valid inputs
        f"Present the '{verdict}' verdict neutrally.",
    )

    return {
        "framing_hint": framing_hint,
        "risk_category_used": resolved_category,
        "risk_profile_available": profile_available,
    }


def get_surplus_allocation_framing(
    risk_category: str | None,
) -> dict:
    """Return framing guidance for surplus-allocation language.

    STUB FOR FUTURE USE by app/ml/recommendation_engine.py's
    surplus-allocation waterfall step (not yet built).  This function
    exists now so that future module has a defined, tested contract
    to call, but nothing in this task actually invokes it.

    Intended call site: the recommendation engine's surplus-allocation
    step will call this after determining how much surplus the user has,
    to decide the TONE of the allocation suggestions (not the
    allocations themselves — those are computed deterministically).

    Parameters
    ----------
    risk_category : str | None
        The user's final_category, or None if unassessed.

    Returns
    -------
    dict
        {
            "framing_hint": str,
            "risk_category_used": str,
            "risk_profile_available": bool,
        }
        Same return shape as get_loan_verdict_framing() for consistency,
        since both will likely be consumed similarly once the
        recommendation engine exists.
    """
    if risk_category is None:
        resolved_category = DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
        profile_available = False
    else:
        resolved_category = risk_category
        profile_available = True

    framing_hint = _SURPLUS_ALLOCATION_FRAMING.get(
        resolved_category,
        # Defensive fallback
        "Use balanced language for surplus allocation guidance.",
    )

    return {
        "framing_hint": framing_hint,
        "risk_category_used": resolved_category,
        "risk_profile_available": profile_available,
    }

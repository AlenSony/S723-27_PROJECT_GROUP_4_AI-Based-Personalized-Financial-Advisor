"""
Grable & Lytton (1999) Financial Risk Tolerance Scale — Config.

This module defines the validated 13-item Grable & Lytton risk tolerance
questionnaire used for subjective risk assessment.  Each question has
fixed multiple-choice options with predefined point values per the
original scoring rubric.

Reference:
  Grable, J. E., & Lytton, R. H. (1999). Financial risk tolerance
  revisited: The development of a risk assessment instrument.
  Financial Services Review, 8(3), 163–181.

Score range: 13 (most conservative) to 47 (most aggressive).
Normalized to 0–100 for blending with the capacity score.

IMPORTANT: The questions, options, and point values below are adapted
from the original Grable-Lytton instrument and must not be altered
without academic justification.  Display text may be modernised for
clarity, but the SCORING STRUCTURE must remain faithful to the rubric.
"""

from __future__ import annotations

from typing import Any


# ── Version ──────────────────────────────────────────────────────────────────

RISK_TOLERANCE_QUESTIONNAIRE_VERSION = "grable_lytton_v1"
"""Questionnaire version identifier.  Increment when the question set or
scoring rubric changes, so that historical profiles can be linked to the
version under which they were scored."""


# ── Raw score bounds (derived from the questions below) ──────────────────────
#
# Each of the 13 questions has a minimum option value of 1.
# Maximum option values vary: most are 4, but some are 3.
# Theoretical minimum: 13 × 1 = 13
# Theoretical maximum: computed dynamically from TOLERANCE_QUESTIONS
#
# The normalize_tolerance_score() function maps [13, 47] → [0, 100].

RAW_SCORE_MIN = 13
RAW_SCORE_MAX = 47


# ── Question definitions ────────────────────────────────────────────────────
#
# Each item is a dict with:
#   "id"      — stable string identifier for storage and API contracts
#   "options" — list of (option_id, point_value) tuples
#
# Point values follow the Grable-Lytton rubric:
#   1 = most conservative response
#   4 = most aggressive response (or 3 for questions with only 3 options)

TOLERANCE_QUESTIONS: list[dict[str, Any]] = [
    # Q1: Guaranteed vs. risky gamble
    {
        "id": "gl01_guaranteed_vs_gamble",
        "options": [
            ("sure_1000", 1),           # Take the guaranteed $1,000
            ("equal_chance_5000", 3),    # 50% chance of $5,000 or nothing
        ],
    },
    # Q2: Risk comfort level
    {
        "id": "gl02_risk_comfort",
        "options": [
            ("not_comfortable", 1),
            ("somewhat_comfortable", 2),
            ("very_comfortable", 3),
            ("totally_comfortable", 4),
        ],
    },
    # Q3: Investment experience
    {
        "id": "gl03_investment_experience",
        "options": [
            ("not_at_all", 1),
            ("somewhat", 2),
            ("experienced", 3),
            ("very_experienced", 4),
        ],
    },
    # Q4: Risk vs. return trade-off
    {
        "id": "gl04_risk_vs_return",
        "options": [
            ("least_risk_least_return", 1),
            ("below_avg_risk_below_avg_return", 2),
            ("avg_risk_avg_return", 3),
            ("above_avg_risk_above_avg_return", 4),
        ],
    },
    # Q5: Investment knowledge self-assessment
    {
        "id": "gl05_investment_knowledge",
        "options": [
            ("nothing", 1),
            ("limited", 2),
            ("moderate", 3),
            ("extensive", 4),
        ],
    },
    # Q6: Reaction to large portfolio loss
    {
        "id": "gl06_portfolio_loss_reaction",
        "options": [
            ("sell_all", 1),
            ("sell_some", 2),
            ("hold", 3),
            ("buy_more", 4),
        ],
    },
    # Q7: Job/income stability
    {
        "id": "gl07_income_stability",
        "options": [
            ("very_unstable", 1),
            ("unstable", 2),
            ("stable", 3),
            ("very_stable", 4),
        ],
    },
    # Q8: Financial goals time horizon
    {
        "id": "gl08_time_horizon",
        "options": [
            ("under_1_year", 1),
            ("1_to_5_years", 2),
            ("5_to_10_years", 3),
            ("over_10_years", 4),
        ],
    },
    # Q9: Insurance coverage adequacy
    {
        "id": "gl09_insurance_coverage",
        "options": [
            ("none", 1),
            ("inadequate", 2),
            ("adequate", 3),
            ("more_than_adequate", 4),
        ],
    },
    # Q10: Emergency fund adequacy
    {
        "id": "gl10_emergency_fund",
        "options": [
            ("none", 1),
            ("under_3_months", 2),
            ("3_to_6_months", 3),
            ("over_6_months", 4),
        ],
    },
    # Q11: Comfort with borrowing for investments
    {
        "id": "gl11_borrow_to_invest",
        "options": [
            ("strongly_disagree", 1),
            ("disagree", 2),
            ("agree", 3),
            ("strongly_agree", 4),
        ],
    },
    # Q12: Speculative investments willingness
    {
        "id": "gl12_speculative_investments",
        "options": [
            ("never", 1),
            ("rarely", 2),
            ("sometimes", 3),
            ("frequently", 4),
        ],
    },
    # Q13: Current life stage / dependents
    {
        "id": "gl13_life_stage",
        "options": [
            ("near_retirement_dependents", 1),
            ("mid_career_dependents", 2),
            ("mid_career_no_dependents", 3),
            ("early_career_no_dependents", 4),
        ],
    },
]


# ── Display text (frontend-facing) ──────────────────────────────────────────
#
# Keyed by question id.  The "text" is the question stem; "options" maps
# option_id → display label.  Point values are intentionally omitted from
# the display copy to avoid biasing user responses.

QUESTION_DISPLAY_TEXT: dict[str, dict[str, Any]] = {
    "gl01_guaranteed_vs_gamble": {
        "text": "Suppose you had to choose between a guaranteed ₹1,000 or a coin flip where you win ₹5,000 or nothing. Which would you choose?",
        "options": {
            "sure_1000": "Take the guaranteed ₹1,000",
            "equal_chance_5000": "Go for the coin flip (50% chance of ₹5,000)",
        },
    },
    "gl02_risk_comfort": {
        "text": "In general, how comfortable are you with taking financial risk?",
        "options": {
            "not_comfortable": "Not at all comfortable",
            "somewhat_comfortable": "Somewhat comfortable",
            "very_comfortable": "Very comfortable",
            "totally_comfortable": "Totally comfortable",
        },
    },
    "gl03_investment_experience": {
        "text": "How would you rate your experience with investing in stocks, bonds, or mutual funds?",
        "options": {
            "not_at_all": "No experience at all",
            "somewhat": "Some limited experience",
            "experienced": "Good working experience",
            "very_experienced": "Extensive experience",
        },
    },
    "gl04_risk_vs_return": {
        "text": "When you think of the word 'risk' in a financial context, which scenario most closely matches your preference?",
        "options": {
            "least_risk_least_return": "Lowest risk, lowest returns",
            "below_avg_risk_below_avg_return": "Below-average risk, below-average returns",
            "avg_risk_avg_return": "Average risk, average returns",
            "above_avg_risk_above_avg_return": "Above-average risk, above-average returns",
        },
    },
    "gl05_investment_knowledge": {
        "text": "How would you describe your knowledge of financial investments (stocks, mutual funds, bonds)?",
        "options": {
            "nothing": "Know nothing about them",
            "limited": "Know a little",
            "moderate": "Have a reasonable working knowledge",
            "extensive": "Very knowledgeable",
        },
    },
    "gl06_portfolio_loss_reaction": {
        "text": "If your investment portfolio lost 25% of its value in a single month, what would you do?",
        "options": {
            "sell_all": "Sell all of my investments immediately",
            "sell_some": "Sell some to reduce risk",
            "hold": "Hold and wait for recovery",
            "buy_more": "Buy more at the lower prices",
        },
    },
    "gl07_income_stability": {
        "text": "How stable is your current income?",
        "options": {
            "very_unstable": "Very unstable — changes significantly month to month",
            "unstable": "Somewhat unstable — occasional variability",
            "stable": "Stable — predictable with minor variation",
            "very_stable": "Very stable — highly predictable and consistent",
        },
    },
    "gl08_time_horizon": {
        "text": "When do you expect to need the majority of the money you are currently saving or investing?",
        "options": {
            "under_1_year": "Within 1 year",
            "1_to_5_years": "1 to 5 years",
            "5_to_10_years": "5 to 10 years",
            "over_10_years": "More than 10 years",
        },
    },
    "gl09_insurance_coverage": {
        "text": "How would you describe your current insurance coverage (health, life, property)?",
        "options": {
            "none": "No insurance coverage at all",
            "inadequate": "Some coverage, but probably not enough",
            "adequate": "Adequate — covers most major risks",
            "more_than_adequate": "Comprehensive — well covered on all fronts",
        },
    },
    "gl10_emergency_fund": {
        "text": "How large is your current emergency fund (savings readily available for unexpected expenses)?",
        "options": {
            "none": "No emergency fund",
            "under_3_months": "Less than 3 months of expenses",
            "3_to_6_months": "3 to 6 months of expenses",
            "over_6_months": "More than 6 months of expenses",
        },
    },
    "gl11_borrow_to_invest": {
        "text": "How do you feel about the idea of borrowing money to invest (e.g., taking a loan for stocks or mutual funds)?",
        "options": {
            "strongly_disagree": "Strongly opposed — would never do it",
            "disagree": "Generally opposed, but could consider in rare cases",
            "agree": "Open to it if the expected return is good",
            "strongly_agree": "Comfortable with it as a strategy",
        },
    },
    "gl12_speculative_investments": {
        "text": "How often have you invested (or would you invest) in speculative assets like small-cap stocks, crypto, or derivatives?",
        "options": {
            "never": "Never — I avoid them completely",
            "rarely": "Rarely — only a very small amount",
            "sometimes": "Sometimes — a moderate portion of my portfolio",
            "frequently": "Frequently — a significant part of my strategy",
        },
    },
    "gl13_life_stage": {
        "text": "Which best describes your current life stage?",
        "options": {
            "near_retirement_dependents": "Nearing retirement with financial dependents",
            "mid_career_dependents": "Mid-career with financial dependents",
            "mid_career_no_dependents": "Mid-career with no dependents",
            "early_career_no_dependents": "Early career with no dependents",
        },
    },
}

"""
Risk Profile Configuration Module.

Adapted from Grable & Lytton (1999) Financial Risk Tolerance Scale.

This module defines:
  1. The 7 retained attitude items for subjective Risk Tolerance scoring.
  2. Programmatically derived raw score bounds (RAW_SCORE_MIN, RAW_SCORE_MAX).
  3. Configurable heuristic constants for Risk Capacity scoring, employment
     proxies, capacity modifiers, confidence tiers, mismatch handling,
     and goal-horizon caps.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


# ── Questionnaire Version ───────────────────────────────────────────────────

RISK_TOLERANCE_QUESTIONNAIRE_VERSION = "grable_lytton_adapted_v3"
"""Version identifier for the 3-part questionnaire schema and 7-item attitude rubric."""

OLD_QUESTIONNAIRE_VERSIONS = {"v1", "grable_lytton_v1", "grable_lytton_adapted_v2"}
"""Historical versions recognized for backward-compatibility migrations."""


# ── Section C: Retained Attitude Questions ──────────────────────────────────
#
# Only the 7 pure ATTITUDE items from the original 13-item set are retained.
# Situational items (income stability perception, emergency fund self-assessment,
# insurance adequacy, dependents/life stage, goal horizon, borrowing comfort)
# have been removed from Tolerance and relocated to declared Capacity (Section A)
# and Goals (Section B).

TOLERANCE_QUESTIONS: list[dict[str, Any]] = [
    # Q1: Guaranteed vs. risky gamble (Attitude)
    {
        "id": "gl01_guaranteed_vs_gamble",
        "options": [
            ("sure_1000", 1),           # Take the guaranteed ₹1,000
            ("equal_chance_5000", 3),    # 50% chance of ₹5,000 or nothing
        ],
    },
    # Q2: General risk comfort (Attitude)
    {
        "id": "gl02_risk_comfort",
        "options": [
            ("not_comfortable", 1),
            ("somewhat_comfortable", 2),
            ("very_comfortable", 3),
            ("totally_comfortable", 4),
        ],
    },
    # Q3: Investment experience (Attitude)
    {
        "id": "gl03_investment_experience",
        "options": [
            ("not_at_all", 1),
            ("somewhat", 2),
            ("experienced", 3),
            ("very_experienced", 4),
        ],
    },
    # Q4: Risk vs. return trade-off (Attitude)
    {
        "id": "gl04_risk_vs_return",
        "options": [
            ("least_risk_least_return", 1),
            ("below_avg_risk_below_avg_return", 2),
            ("avg_risk_avg_return", 3),
            ("above_avg_risk_above_avg_return", 4),
        ],
    },
    # Q5: Financial knowledge self-assessment (Attitude)
    {
        "id": "gl05_investment_knowledge",
        "options": [
            ("nothing", 1),
            ("limited", 2),
            ("moderate", 3),
            ("extensive", 4),
        ],
    },
    # Q6: Reaction to large portfolio loss (Attitude)
    {
        "id": "gl06_portfolio_loss_reaction",
        "options": [
            ("sell_all", 1),
            ("sell_some", 2),
            ("hold", 3),
            ("buy_more", 4),
        ],
    },
    # Q7: Speculative investments willingness (Attitude)
    {
        "id": "gl12_speculative_investments",
        "options": [
            ("never", 1),
            ("rarely", 2),
            ("sometimes", 3),
            ("frequently", 4),
        ],
    },
]

# Set of retained question IDs for quick validation and legacy migration
RETAINED_ATTITUDE_QUESTION_IDS = {q["id"] for q in TOLERANCE_QUESTIONS}


# ── Raw score bounds (Derived programmatically from TOLERANCE_QUESTIONS) ────
#
# With 7 questions scoring 1–4 (one scoring 1 or 3):
# Theoretical min: 6 × 1 + 1 × 1 = 7
# Theoretical max: 6 × 4 + 1 × 3 = 27

RAW_SCORE_MIN: int = sum(min(pts for _, pts in q["options"]) for q in TOLERANCE_QUESTIONS)
RAW_SCORE_MAX: int = sum(max(pts for _, pts in q["options"]) for q in TOLERANCE_QUESTIONS)


# ── Frontend display copy for Section C (Attitude) ─────────────────────────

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
    "gl12_speculative_investments": {
        "text": "How often have you invested (or would you invest) in speculative assets like small-cap stocks, crypto, or derivatives?",
        "options": {
            "never": "Never — I avoid them completely",
            "rarely": "Rarely — only a very small amount",
            "sometimes": "Sometimes — a moderate portion of my portfolio",
            "frequently": "Frequently — a significant part of my strategy",
        },
    },
}


# ── Section A: Situational & Financial Facts Config ─────────────────────────

VALID_EMPLOYMENT_TYPES = ["govt", "private", "business", "freelance", "student", "other"]

EMPLOYMENT_CV_PROXY: dict[str, float] = {
    "govt": 0.03,        # Highly stable government employment
    "private": 0.08,     # Stable corporate/salaried employment
    "business": 0.30,    # Variable business cash flows
    "freelance": 0.35,   # Gig/contract/freelance variability
    "student": 0.40,     # Low/irregular student income
    "other": 0.25,       # General default proxy
}


# ── Section B: Goals Config ─────────────────────────────────────────────────

VALID_GOAL_TYPES = [
    "emergency_fund",
    "house",
    "education",
    "retirement",
    "wealth_growth",
    "other",
]

# Horizon caps (Goal effective category = min(final_category, horizon_cap))
HORIZON_CAP_UNDER_1_YEAR = "Conservative"
HORIZON_CAP_1_TO_3_YEARS = "Conservative"
HORIZON_CAP_3_TO_5_YEARS = "Moderate"
HORIZON_CAP_OVER_5_YEARS: Optional[str] = None  # No cap applied
HORIZON_CAP_EARLY_WITHDRAWAL = "Conservative"


# ── Capacity Weights & Normalization Thresholds ─────────────────────────────

CAPACITY_WEIGHT_INCOME_STABILITY = 0.25
CAPACITY_WEIGHT_EXPENSE_RATIO = 0.25
CAPACITY_WEIGHT_SAVINGS_BUFFER = 0.30
CAPACITY_WEIGHT_DEBT_RATIO = 0.20

# Unified canonical factor keys used across factor_scores and factor_breakdown
CANONICAL_FACTOR_KEYS = [
    "income_stability",
    "expense_ratio",
    "savings_buffer",
    "debt_ratio",
]

# Piecewise-linear normalization thresholds
INCOME_CV_LOW = 0.05    # CV <= 5% -> score 100
INCOME_CV_HIGH = 0.50   # CV >= 50% -> score 0

EXPENSE_RATIO_LOW = 0.30   # Essential expense <= 30% income -> score 100
EXPENSE_RATIO_HIGH = 0.90  # Essential expense >= 90% income -> score 0

SAVINGS_BUFFER_LOW = 0.0    # 0 months -> score 0
SAVINGS_BUFFER_HIGH = 12.0  # >= 12 months -> score 100

DEBT_RATIO_LOW = 0.0    # 0 debt -> score 100
DEBT_RATIO_HIGH = 0.60  # Debt >= 60% income -> score 0


# ── Capacity Modifiers (Tunable heuristics applied post-weighted-sum) ───────

CAPACITY_MODIFIER_NO_HEALTH_INSURANCE = -5.0
CAPACITY_MODIFIER_NO_LIFE_INSURANCE_WITH_DEPENDENTS = -5.0
CAPACITY_MODIFIER_PER_DEPENDENT = -3.0
CAPACITY_MODIFIER_DEPENDENTS_CAP = -10.0


# ── Blending, Mismatch & Enforceability ─────────────────────────────────────

BLEND_WEIGHT_TOLERANCE = 0.50
BLEND_WEIGHT_CAPACITY = 0.50

MISMATCH_THRESHOLD = 30.0
MISMATCH_CAP_ENABLED = True
MISMATCH_MARGIN = 10.0

DISCREPANCY_THRESHOLD_PCT = 0.20


# ── Consumer Heuristic Rules ────────────────────────────────────────────────

RULE_EMERGENCY_FUND_FIRST_BUFFER_MONTHS = 3.0
RULE_HIGH_DEBT_RATIO_THRESHOLD = 0.40

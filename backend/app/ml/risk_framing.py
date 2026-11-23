"""
Risk-Aware Framing Module — the single shared source of truth for all
risk-category-based narration framing in this project.

This module is consumed by:
  - The loan recommender (app/agents/loan_based_recommendation_agent/
    loan_recommendation.py) to add tonal context to loan verdicts.
  - The chat tools (app/ml/chat_tools.py) so the chatbot's narration
    can follow the same framing guidance.
  - The surplus allocation and financial planning modules.

Defines the shared RiskContext structure passed to every consumer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union

from .risk_tolerance_config import (
    RULE_EMERGENCY_FUND_FIRST_BUFFER_MONTHS,
    RULE_HIGH_DEBT_RATIO_THRESHOLD,
)


# ── Ordinal risk categories ─────────────────────────────────────────────────

RISK_CATEGORIES_ORDINAL = ["Conservative", "Moderate", "Aggressive"]
"""The three risk categories in ascending risk-tolerance order."""

DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED = "Moderate"
"""When a user has not completed the risk questionnaire, framing defaults
to Moderate — a neutral middle-ground."""


# ── RiskContext Data Structure ──────────────────────────────────────────────

@dataclass
class RiskContext:
    """Shared immutable risk context passed to all recommendation consumers."""

    final_category: str = DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
    final_score: float = 50.0
    tolerance_score: float = 50.0
    capacity_score: Optional[float] = None
    confidence: str = "medium"  # "high" | "medium" | "low"
    data_source: Dict[str, str] = field(default_factory=dict)
    mismatch: bool = False
    binding_constraint: str = "none"  # "tolerance" | "capacity" | "none"
    buffer_months: Optional[float] = None
    debt_ratio: Optional[float] = None
    dependents: int = 0
    has_health_insurance: bool = True
    has_life_insurance: bool = True
    goals: List[Dict[str, Any]] = field(default_factory=list)
    profile_available: bool = True

    @classmethod
    def from_profile_doc(cls, doc: Optional[Dict[str, Any]]) -> "RiskContext":
        """Build RiskContext from a MongoDB risk profile document."""
        if not doc:
            return cls(
                final_category=DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED,
                profile_available=False,
                confidence="low",
            )

        decl = doc.get("financial_declaration") or {}
        evidence = doc.get("evidence") or {}
        goals = doc.get("goals") or []

        # Resolve buffer_months
        buffer_months = evidence.get("emergency_fund_months")
        if buffer_months is None and "liquid_savings" in decl and "essential_expenses" in decl:
            ess = float(decl.get("essential_expenses", 0.0) or 0.0)
            if ess > 0:
                buffer_months = float(decl.get("liquid_savings", 0.0) or 0.0) / ess

        # Resolve debt_ratio
        debt_ratio = evidence.get("debt_to_income_ratio")
        if debt_ratio is None and "monthly_emi" in decl and "monthly_income" in decl:
            inc = float(decl.get("monthly_income", 0.0) or 0.0)
            if inc > 0:
                debt_ratio = float(decl.get("monthly_emi", 0.0) or 0.0) / inc

        return cls(
            final_category=doc.get("final_category", DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED),
            final_score=float(doc.get("final_risk_score", 50.0) or 50.0),
            tolerance_score=float(doc.get("tolerance_score", 50.0) or 50.0),
            capacity_score=doc.get("capacity_score"),
            confidence=doc.get("confidence", "medium"),
            data_source=doc.get("data_source", {}),
            mismatch=bool(doc.get("mismatch", False)),
            binding_constraint=doc.get("binding_constraint", "none"),
            buffer_months=buffer_months,
            debt_ratio=debt_ratio,
            dependents=int(decl.get("dependents", 0) or 0),
            has_health_insurance=bool(decl.get("has_health_insurance", True)),
            has_life_insurance=bool(decl.get("has_life_insurance", True)),
            goals=goals,
            profile_available=True,
        )

    def to_sanitized_prompt_dict(self) -> Dict[str, Any]:
        """Convert to a non-sensitive dictionary safe for LLM prompt injection."""
        return {
            "risk_category": self.final_category,
            "confidence": self.confidence,
            "emergency_fund_priority": bool(
                self.buffer_months is not None
                and self.buffer_months < RULE_EMERGENCY_FUND_FIRST_BUFFER_MONTHS
            ),
            "high_debt_burden": bool(
                self.debt_ratio is not None
                and self.debt_ratio >= RULE_HIGH_DEBT_RATIO_THRESHOLD
            ),
            "mismatch": self.mismatch,
            "binding_constraint": self.binding_constraint,
            "goals_summary": [
                {
                    "goal_type": g.get("goal_type"),
                    "horizon_years": g.get("horizon_years"),
                    "effective_category": g.get("effective_category", self.final_category),
                }
                for g in self.goals
            ],
        }


# ── Loan verdict framing table ──────────────────────────────────────────────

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


# ── Surplus allocation framing ──────────────────────────────────────────────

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
    risk_category_or_context: Union[str, RiskContext, None] = None,
) -> dict:
    """Look up the framing hint for a (verdict, risk_category/context) pair.

    Parameters
    ----------
    verdict : str
        One of "recommended", "consider_with_caution", "not_recommended",
        or "insufficient_data".
    risk_category_or_context : str | RiskContext | None
        The user's RiskContext, final_category string, or None if unassessed.
    """
    if isinstance(risk_category_or_context, RiskContext):
        context = risk_category_or_context
        resolved_category = context.final_category
        profile_available = context.profile_available
    elif isinstance(risk_category_or_context, str):
        resolved_category = risk_category_or_context
        profile_available = True
        context = RiskContext(final_category=resolved_category, profile_available=True)
    else:
        resolved_category = DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
        profile_available = False
        context = RiskContext(final_category=resolved_category, profile_available=False)

    # Special case: insufficient_data
    if verdict == "insufficient_data":
        return {
            "framing_hint": _INSUFFICIENT_DATA_FRAMING_HINT,
            "risk_category_used": resolved_category,
            "risk_profile_available": profile_available,
            "emergency_fund_priority": False,
            "high_debt_warning": False,
            "confidence": context.confidence,
            "binding_constraint": context.binding_constraint,
        }

    # Standard lookup
    base_hint = LOAN_VERDICT_FRAMING.get(
        (verdict, resolved_category),
        f"Present the '{verdict}' verdict neutrally.",
    )

    hint_additions: List[str] = []
    emergency_fund_priority = False
    high_debt_warning = False

    if context.buffer_months is not None and context.buffer_months < RULE_EMERGENCY_FUND_FIRST_BUFFER_MONTHS:
        emergency_fund_priority = True
        hint_additions.append(
            "Note: Liquid savings cover less than 3 months of essential expenses; "
            "building an emergency fund must take priority before taking on new financial risks."
        )

    if context.debt_ratio is not None and context.debt_ratio >= RULE_HIGH_DEBT_RATIO_THRESHOLD:
        high_debt_warning = True
        hint_additions.append(
            "Note: Existing debt obligations are high (>=40% of income); "
            "emphasize affordability and debt reduction, and advise against additional leverage."
        )

    if context.confidence == "low" and profile_available:
        hint_additions.append(
            "Note: Based on declared financial facts; statement verification will refine this assessment."
        )

    if context.mismatch and context.binding_constraint != "none":
        hint_additions.append(
            f"Note: Risk {context.binding_constraint} is the binding constraint."
        )

    final_hint = f"{base_hint} {' '.join(hint_additions)}".strip()

    return {
        "framing_hint": final_hint,
        "risk_category_used": resolved_category,
        "risk_profile_available": profile_available,
        "emergency_fund_priority": emergency_fund_priority,
        "high_debt_warning": high_debt_warning,
        "confidence": context.confidence,
        "binding_constraint": context.binding_constraint,
    }


def get_surplus_allocation_framing(
    risk_category_or_context: Union[str, RiskContext, None],
) -> dict:
    """Return framing guidance for surplus-allocation language."""
    if isinstance(risk_category_or_context, RiskContext):
        context = risk_category_or_context
        resolved_category = context.final_category
        profile_available = context.profile_available
    elif isinstance(risk_category_or_context, str):
        resolved_category = risk_category_or_context
        profile_available = True
        context = RiskContext(final_category=resolved_category, profile_available=True)
    else:
        resolved_category = DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED
        profile_available = False
        context = RiskContext(final_category=resolved_category, profile_available=False)

    framing_hint = _SURPLUS_ALLOCATION_FRAMING.get(
        resolved_category,
        "Use balanced language for surplus allocation guidance.",
    )

    emergency_fund_priority = bool(
        context.buffer_months is not None
        and context.buffer_months < RULE_EMERGENCY_FUND_FIRST_BUFFER_MONTHS
    )
    high_debt_warning = bool(
        context.debt_ratio is not None
        and context.debt_ratio >= RULE_HIGH_DEBT_RATIO_THRESHOLD
    )

    return {
        "framing_hint": framing_hint,
        "risk_category_used": resolved_category,
        "risk_profile_available": profile_available,
        "emergency_fund_priority": emergency_fund_priority,
        "high_debt_warning": high_debt_warning,
        "confidence": context.confidence,
        "binding_constraint": context.binding_constraint,
    }

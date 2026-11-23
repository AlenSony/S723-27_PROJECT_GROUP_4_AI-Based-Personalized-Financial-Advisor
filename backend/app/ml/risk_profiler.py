"""
Hybrid Deterministic Risk Profiler Module.

Computes two independently-derived NUMERIC scores (0–100 each):

  1. Risk TOLERANCE  — Subjective questionnaire adapted from the
     Grable & Lytton (1999) 13-item Financial Risk Tolerance Scale.
     Uses 7 retained attitude items. Raw score is linearly normalized to 0–100.

  2. Risk CAPACITY   — Objective function combining declared facts (Section A)
     and bank statement metrics (when >=3 months available).
     Evaluates:
       - income_stability (weight 0.25)
       - expense_ratio    (weight 0.25)
       - savings_buffer   (weight 0.30)
       - debt_ratio       (weight 0.20)
     Applies demographic/insurance heuristic modifiers clamped to 0–100.

Blends them into a single Final Risk Score (0–100) using 50/50 weights,
with enforceable mismatch capping when tolerance and capacity diverge (>30 pts).

The LLM only narrate an already-computed risk profile (see
``generate_risk_explanation``); ``build_risk_profile`` is strictly pure.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from .liquidity import emergency_fund_months as calculate_emergency_fund_months
from .financial_evidence import planning_guidance

from .risk_tolerance_config import (
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
    OLD_QUESTIONNAIRE_VERSIONS,
    TOLERANCE_QUESTIONS,
    RETAINED_ATTITUDE_QUESTION_IDS,
    QUESTION_DISPLAY_TEXT,
    RAW_SCORE_MIN,
    RAW_SCORE_MAX,
    EMPLOYMENT_CV_PROXY,
    CAPACITY_WEIGHT_INCOME_STABILITY,
    CAPACITY_WEIGHT_EXPENSE_RATIO,
    CAPACITY_WEIGHT_SAVINGS_BUFFER,
    CAPACITY_WEIGHT_DEBT_RATIO,
    CANONICAL_FACTOR_KEYS,
    INCOME_CV_LOW,
    INCOME_CV_HIGH,
    EXPENSE_RATIO_LOW,
    EXPENSE_RATIO_HIGH,
    SAVINGS_BUFFER_LOW,
    SAVINGS_BUFFER_HIGH,
    DEBT_RATIO_LOW,
    DEBT_RATIO_HIGH,
    CAPACITY_MODIFIER_NO_HEALTH_INSURANCE,
    CAPACITY_MODIFIER_NO_LIFE_INSURANCE_WITH_DEPENDENTS,
    CAPACITY_MODIFIER_PER_DEPENDENT,
    CAPACITY_MODIFIER_DEPENDENTS_CAP,
    BLEND_WEIGHT_TOLERANCE,
    BLEND_WEIGHT_CAPACITY,
    MISMATCH_THRESHOLD,
    MISMATCH_CAP_ENABLED,
    MISMATCH_MARGIN,
    DISCREPANCY_THRESHOLD_PCT,
    HORIZON_CAP_UNDER_1_YEAR,
    HORIZON_CAP_1_TO_3_YEARS,
    HORIZON_CAP_3_TO_5_YEARS,
    HORIZON_CAP_OVER_5_YEARS,
    HORIZON_CAP_EARLY_WITHDRAWAL,
    RULE_EMERGENCY_FUND_FIRST_BUFFER_MONTHS,
    RULE_HIGH_DEBT_RATIO_THRESHOLD,
)

try:
    from app.services.llm_gateway import call_llm_with_fallback, LLMGatewayError
except ImportError:
    call_llm_with_fallback = None
    LLMGatewayError = Exception

logger = logging.getLogger(__name__)

__all__ = [
    "RISK_TOLERANCE_QUESTIONNAIRE_VERSION",
    "TOLERANCE_QUESTIONS",
    "QUESTION_DISPLAY_TEXT",
    "RAW_SCORE_MIN",
    "RAW_SCORE_MAX",
    "RiskToleranceValidationError",
    "score_risk_tolerance",
    "compute_risk_capacity",
    "blend_risk_scores",
    "build_risk_profile",
    "generate_risk_explanation",
    "score_to_category",
    "compute_goal_effective_category",
    "CAPACITY_WEIGHT_INCOME_STABILITY",
    "CAPACITY_WEIGHT_EXPENSE_RATIO",
    "CAPACITY_WEIGHT_SAVINGS_BUFFER",
    "CAPACITY_WEIGHT_DEBT_RATIO",
    "BLEND_WEIGHT_TOLERANCE",
    "BLEND_WEIGHT_CAPACITY",
    "MISMATCH_THRESHOLD",
    "MISMATCH_CAP_ENABLED",
    "MISMATCH_MARGIN",
]


# ═══════════════════════════════════════════════════════════════════════════════
# Part 1: Risk Tolerance Questionnaire & Scoring (Section C)
# ═══════════════════════════════════════════════════════════════════════════════

class RiskToleranceValidationError(ValueError):
    """Raised when questionnaire responses are missing or invalid."""
    pass


def _normalize_tolerance_score(raw_score: int) -> float:
    """Linearly normalize raw attitude score to 0–100.

    Formula: normalized = (raw - min) / (max - min) * 100
    Derived dynamically from RAW_SCORE_MIN and RAW_SCORE_MAX.
    """
    if RAW_SCORE_MAX == RAW_SCORE_MIN:
        return 50.0
    normalized = (raw_score - RAW_SCORE_MIN) / (RAW_SCORE_MAX - RAW_SCORE_MIN) * 100.0
    return round(max(0.0, min(100.0, normalized)), 2)


def score_risk_tolerance(responses: Dict[str, str]) -> Dict[str, Any]:
    """Score tolerance questionnaire responses deterministically.

    Validates that all retained attitude items are present.
    If an older 13-question response dictionary is passed, filters to the
    retained attitude items.
    """
    if not isinstance(responses, dict):
        raise RiskToleranceValidationError(
            "Responses must be provided as a key-value mapping."
        )

    total_score = 0
    filtered_responses: Dict[str, str] = {}

    for q in TOLERANCE_QUESTIONS:
        qid = q["id"]
        options_dict = dict(q["options"])

        if qid not in responses:
            raise RiskToleranceValidationError(
                f"Missing response for question '{qid}'."
            )

        selected_option = responses[qid]
        if selected_option not in options_dict:
            raise RiskToleranceValidationError(
                f"Invalid option '{selected_option}' for question '{qid}'. "
                f"Valid options: {list(options_dict.keys())}."
            )

        total_score += options_dict[selected_option]
        filtered_responses[qid] = selected_option

    normalized = _normalize_tolerance_score(total_score)
    category = score_to_category(normalized)

    return {
        "raw_score": total_score,
        "tolerance_score": normalized,
        "tolerance_category": category,
        "questionnaire_version": RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
        "filtered_responses": filtered_responses,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 2: Normalization Helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _normalize_factor_inverse(value: float, low: float, high: float) -> float:
    """Normalize a factor where LOWER values are BETTER (e.g. CV, expense/debt ratios)."""
    if high <= low:
        return 50.0
    if value <= low:
        return 100.0
    if value >= high:
        return 0.0
    return round((1.0 - (value - low) / (high - low)) * 100.0, 2)


def _normalize_factor_direct(value: float, low: float, high: float) -> float:
    """Normalize a factor where HIGHER values are BETTER (e.g. savings buffer months)."""
    if high <= low:
        return 50.0
    if value <= low:
        return 0.0
    if value >= high:
        return 100.0
    return round((value - low) / (high - low) * 100.0, 2)


def score_to_category(score: float) -> str:
    """Map a 0–100 score to a categorical label.

    0–33:   Conservative
    34–66:  Moderate
    67–100: Aggressive
    """
    if score <= 33:
        return "Conservative"
    elif score < 67:
        return "Moderate"
    else:
        return "Aggressive"


def compute_goal_effective_category(
    final_category: str,
    horizon_years: float,
    may_need_early_withdrawal: bool = False,
) -> str:
    """Compute effective risk category for a goal based on horizon and liquidity needs.

    Order: Conservative < Moderate < Aggressive.
    If may_need_early_withdrawal is True -> capped at Conservative.
    Horizon caps:
      < 1 year: Conservative
      1–3 years: Conservative
      3–5 years: Moderate
      > 5 years: no cap
    """
    category_rank = {"Conservative": 1, "Moderate": 2, "Aggressive": 3}
    user_rank = category_rank.get(final_category, 2)

    cap = None
    if may_need_early_withdrawal:
        cap = HORIZON_CAP_EARLY_WITHDRAWAL
    elif horizon_years <= 3.0:
        cap = HORIZON_CAP_1_TO_3_YEARS
    elif horizon_years <= 5.0:
        cap = HORIZON_CAP_3_TO_5_YEARS
    else:
        cap = HORIZON_CAP_OVER_5_YEARS

    if cap:
        cap_rank = category_rank.get(cap, 3)
        effective_rank = min(user_rank, cap_rank)
        for name, rank in category_rank.items():
            if rank == effective_rank:
                return name

    return final_category


# ═══════════════════════════════════════════════════════════════════════════════
# Part 3: Risk Capacity — Dual-Source Scoring & Renormalization
# ═══════════════════════════════════════════════════════════════════════════════

def compute_risk_capacity(
    monthly_reliable_income: Optional[float] = None,
    income_stability_cv: Optional[float] = None,
    recurring_obligation: Optional[float] = None,
    essential_expense: Optional[float] = None,
    disposable_income: Optional[float] = None,
    emergency_fund_months: Optional[float] = None,
    *,
    financial_declaration: Optional[Dict[str, Any]] = None,
    statement_inputs: Optional[Dict[str, Any]] = None,
    has_sufficient_statements: Optional[bool] = None,
) -> Dict[str, Any]:
    """Compute objective financial risk capacity as a numeric score (0–100).

    Supports:
      1. Dual sources: Declared (Section A) and Statements (>=3 months).
      2. Statements take precedence for financial metrics when available.
      3. Renormalization if any factor is genuinely unavailable (None).
      4. Discrepancy detection between declared and statement income (>20%).
      5. Demographic/insurance capacity modifiers clamped to 0–100.
      6. Backward compatibility with legacy keyword arguments.
    """
    # ── 1. Unpack statement inputs vs keyword arguments ───────────────────
    stmt = dict(statement_inputs or {})
    if monthly_reliable_income is not None and "monthly_reliable_income" not in stmt:
        stmt["monthly_reliable_income"] = monthly_reliable_income
    if income_stability_cv is not None and "income_stability_cv" not in stmt:
        stmt["income_stability_cv"] = income_stability_cv
    if recurring_obligation is not None and "recurring_obligation" not in stmt:
        stmt["recurring_obligation"] = recurring_obligation
    if essential_expense is not None and "essential_expense" not in stmt:
        stmt["essential_expense"] = essential_expense
    if disposable_income is not None and "disposable_income" not in stmt:
        stmt["disposable_income"] = disposable_income
    if emergency_fund_months is not None and "emergency_fund_months" not in stmt:
        stmt["emergency_fund_months"] = emergency_fund_months

    # Determine whether statements are considered sufficient
    if has_sufficient_statements is None:
        has_sufficient_statements = bool(stmt.get("monthly_reliable_income", 0.0) > 0)

    decl = dict(financial_declaration or {})
    has_declaration = bool(decl and decl.get("monthly_income", 0.0) > 0)

    # ── 2. Handle cold start with zero data ────────────────────────────────
    if not has_sufficient_statements and not has_declaration:
        return {
            "capacity_score": None,
            "capacity_category": "insufficient_data",
            "factor_scores": {k: None for k in CANONICAL_FACTOR_KEYS},
            "factor_breakdown": {k: "insufficient_data" for k in CANONICAL_FACTOR_KEYS},
            "confidence": "low",
            "data_source": {k: "none" for k in CANONICAL_FACTOR_KEYS},
            "declaration_discrepancy": None,
            "evidence": {
                "reason": "Neither sufficient bank statements nor financial declaration available."
            },
        }

    evidence: Dict[str, Any] = {}
    data_source: Dict[str, str] = {}
    declaration_discrepancy: Optional[Dict[str, Any]] = None

    # ── 3. Resolve Effective Factor Inputs with Precedence ─────────────────
    # Income
    stmt_income = stmt.get("monthly_reliable_income")
    decl_income = decl.get("monthly_income")

    if has_sufficient_statements and stmt_income and stmt_income > 0:
        effective_income = float(stmt_income)
        data_source["income"] = "statements"
        evidence["monthly_reliable_income"] = round(effective_income, 2)
        if decl_income and decl_income > 0:
            diff_pct = abs(decl_income - effective_income) / effective_income
            if diff_pct > DISCREPANCY_THRESHOLD_PCT:
                declaration_discrepancy = {
                    "declared_income": round(float(decl_income), 2),
                    "statement_income": round(effective_income, 2),
                    "discrepancy_pct": round(diff_pct * 100.0, 1),
                }
    elif has_declaration and decl_income and decl_income > 0:
        effective_income = float(decl_income)
        data_source["income"] = "declared"
        evidence["monthly_reliable_income"] = round(effective_income, 2)
    else:
        effective_income = 0.0

    # Factor 1: Income Stability CV
    stmt_cv = stmt.get("income_stability_cv")
    decl_emp = decl.get("employment_type")

    if has_sufficient_statements and stmt_cv is not None:
        effective_cv = float(stmt_cv)
        data_source["income_stability"] = "statements"
    elif has_declaration and decl_emp:
        effective_cv = EMPLOYMENT_CV_PROXY.get(str(decl_emp).lower(), 0.25)
        data_source["income_stability"] = "declared"
    else:
        effective_cv = None
        data_source["income_stability"] = "none"

    if effective_cv is not None:
        evidence["income_stability_cv"] = round(effective_cv, 4)

    # Factor 2: Expense Ratio (Essential expenses / Income) — No double counting!
    stmt_essential = stmt.get("essential_expense")
    decl_essential = decl.get("essential_expenses")

    if has_sufficient_statements and stmt_essential is not None:
        effective_essential = float(stmt_essential)
        data_source["expense_ratio"] = "statements"
    elif has_declaration and decl_essential is not None:
        effective_essential = float(decl_essential)
        data_source["expense_ratio"] = "declared"
    else:
        effective_essential = None
        data_source["expense_ratio"] = "none"

    if effective_essential is not None and effective_income > 0:
        effective_expense_ratio = effective_essential / effective_income
        evidence["essential_expense"] = round(effective_essential, 2)
        evidence["expense_to_income_ratio"] = round(effective_expense_ratio, 4)
    else:
        effective_expense_ratio = None

    # Factor 3: Savings Buffer (Months of essential expenses)
    stmt_buffer = stmt.get("emergency_fund_months")
    decl_liquid = decl.get("liquid_savings")

    if has_sufficient_statements and stmt_buffer is not None:
        effective_buffer = float(stmt_buffer)
        data_source["savings_buffer"] = "statements"
    elif has_declaration and decl_liquid is not None:
        liquid = float(decl_liquid)
        obligations = (stmt.get("recurring_obligation") if has_sufficient_statements else None)
        if obligations is None:
            obligations = decl.get("monthly_emi", 0.0)
        effective_buffer = calculate_emergency_fund_months(liquid, effective_essential, float(obligations))
        data_source["savings_buffer"] = "declared" if effective_buffer is not None else "none"
        evidence["liquid_reserves"] = liquid
        if effective_essential is not None:
            evidence["emergency_monthly_cost"] = round(effective_essential + float(obligations), 2)
    else:
        effective_buffer = None
        data_source["savings_buffer"] = "none"

    if effective_buffer is not None:
        evidence["emergency_fund_months"] = round(effective_buffer, 2)

    # Factor 4: Debt Ratio (Monthly EMI / Income)
    stmt_emi = stmt.get("recurring_obligation")
    decl_emi = decl.get("monthly_emi")

    if has_sufficient_statements and stmt_emi is not None:
        effective_emi = float(stmt_emi)
        data_source["debt_ratio"] = "statements"
    elif has_declaration and decl_emi is not None:
        effective_emi = float(decl_emi)
        data_source["debt_ratio"] = "declared"
    else:
        effective_emi = None
        data_source["debt_ratio"] = "none"

    if effective_emi is not None and effective_income > 0:
        effective_debt_ratio = effective_emi / effective_income
        evidence["recurring_obligation"] = round(effective_emi, 2)
        evidence["debt_to_income_ratio"] = round(effective_debt_ratio, 4)
    else:
        effective_debt_ratio = None

    # ── 4. Individual Factor Scores with Normalization ──────────────────────
    factor_scores: Dict[str, Optional[float]] = {}
    factor_breakdown: Dict[str, str] = {}
    omitted_factors: List[str] = []

    # Income stability score
    if effective_cv is not None:
        s_inc = _normalize_factor_inverse(effective_cv, INCOME_CV_LOW, INCOME_CV_HIGH)
        factor_scores["income_stability"] = s_inc
        factor_breakdown["income_stability"] = score_to_category(s_inc)
    else:
        factor_scores["income_stability"] = None
        factor_breakdown["income_stability"] = "insufficient_data"
        omitted_factors.append("income_stability")

    # Expense ratio score
    if effective_expense_ratio is not None:
        s_exp = _normalize_factor_inverse(effective_expense_ratio, EXPENSE_RATIO_LOW, EXPENSE_RATIO_HIGH)
        factor_scores["expense_ratio"] = s_exp
        factor_breakdown["expense_ratio"] = score_to_category(s_exp)
    else:
        factor_scores["expense_ratio"] = None
        factor_breakdown["expense_ratio"] = "insufficient_data"
        omitted_factors.append("expense_ratio")

    # Savings buffer score
    if effective_buffer is not None:
        s_sav = _normalize_factor_direct(effective_buffer, SAVINGS_BUFFER_LOW, SAVINGS_BUFFER_HIGH)
        factor_scores["savings_buffer"] = s_sav
        factor_breakdown["savings_buffer"] = score_to_category(s_sav)
    else:
        factor_scores["savings_buffer"] = None
        factor_breakdown["savings_buffer"] = "insufficient_data"
        omitted_factors.append("savings_buffer")

    # Debt ratio score
    if effective_debt_ratio is not None:
        s_debt = _normalize_factor_inverse(effective_debt_ratio, DEBT_RATIO_LOW, DEBT_RATIO_HIGH)
        factor_scores["debt_ratio"] = s_debt
        factor_breakdown["debt_ratio"] = score_to_category(s_debt)
    else:
        factor_scores["debt_ratio"] = None
        factor_breakdown["debt_ratio"] = "insufficient_data"
        omitted_factors.append("debt_ratio")

    if omitted_factors:
        evidence["omitted_factors"] = omitted_factors

    # ── 5. Renormalized Weighted Combination ────────────────────────────────
    nominal_weights = {
        "income_stability": CAPACITY_WEIGHT_INCOME_STABILITY,
        "expense_ratio": CAPACITY_WEIGHT_EXPENSE_RATIO,
        "savings_buffer": CAPACITY_WEIGHT_SAVINGS_BUFFER,
        "debt_ratio": CAPACITY_WEIGHT_DEBT_RATIO,
    }

    available_weight_sum = sum(
        nominal_weights[k] for k in CANONICAL_FACTOR_KEYS if factor_scores[k] is not None
    )

    if available_weight_sum <= 0:
        return {
            "capacity_score": None,
            "capacity_category": "insufficient_data",
            "factor_scores": factor_scores,
            "factor_breakdown": factor_breakdown,
            "confidence": "low",
            "data_source": data_source,
            "declaration_discrepancy": declaration_discrepancy,
            "evidence": evidence,
        }

    raw_weighted_sum = sum(
        factor_scores[k] * (nominal_weights[k] / available_weight_sum)
        for k in CANONICAL_FACTOR_KEYS
        if factor_scores[k] is not None
    )

    # ── 6. Capacity Modifiers (Demographic & Insurance Heuristics) ──────────
    modifiers_applied = 0.0
    if has_declaration:
        has_health = decl.get("has_health_insurance", True)
        has_life = decl.get("has_life_insurance", True)
        dependents = int(decl.get("dependents", 0) or 0)

        if not has_health:
            modifiers_applied += CAPACITY_MODIFIER_NO_HEALTH_INSURANCE
        if not has_life and dependents > 0:
            modifiers_applied += CAPACITY_MODIFIER_NO_LIFE_INSURANCE_WITH_DEPENDENTS
        if dependents > 0:
            dep_penalty = max(CAPACITY_MODIFIER_DEPENDENTS_CAP, CAPACITY_MODIFIER_PER_DEPENDENT * dependents)
            modifiers_applied += dep_penalty

    evidence["modifiers_applied"] = round(modifiers_applied, 2)
    capacity_score = round(max(0.0, min(100.0, raw_weighted_sum + modifiers_applied)), 2)

    # ── 7. Confidence Rating ────────────────────────────────────────────────
    # High: All 4 main factors from statements
    # Medium: Mixed statements + declared or omitted factors with statements
    # Low: Purely declared
    statement_count = sum(1 for k in CANONICAL_FACTOR_KEYS if data_source.get(k) == "statements")
    declared_count = sum(1 for k in CANONICAL_FACTOR_KEYS if data_source.get(k) == "declared")

    if statement_count == 4 and not omitted_factors:
        confidence = "high"
    elif statement_count > 0:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "capacity_score": capacity_score,
        "capacity_category": score_to_category(capacity_score),
        "factor_scores": factor_scores,
        "factor_breakdown": factor_breakdown,
        "confidence": confidence,
        "data_source": data_source,
        "declaration_discrepancy": declaration_discrepancy,
        "evidence": evidence,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 4: Blending & Enforceable Mismatch Logic
# ═══════════════════════════════════════════════════════════════════════════════

def blend_risk_scores(
    tolerance_score: Optional[float],
    capacity_score: Optional[float],
) -> Dict[str, Any]:
    """Blend tolerance and capacity into final risk score with enforceable mismatch capping.

    If tolerance_score is None, uses capacity_score alone (capacity-only mode).
    If both are None, defaults to 50.0 (neutral).
    When both are present and mismatch occurs (>30 pts):
      - tolerance > capacity: final_score = min(blended, capacity + 10), binding_constraint = "capacity"
      - capacity > tolerance: final_score = min(blended, tolerance), binding_constraint = "tolerance"
    """
    if tolerance_score is None and capacity_score is not None:
        return {
            "final_risk_score": round(capacity_score, 2),
            "risk_category": score_to_category(capacity_score),
            "tolerance_score": None,
            "capacity_score": capacity_score,
            "mismatch": False,
            "binding_constraint": "none",
            "used_capacity_only": True,
            "used_tolerance_only": False,
        }

    if tolerance_score is None and capacity_score is None:
        return {
            "final_risk_score": 50.0,
            "risk_category": score_to_category(50.0),
            "tolerance_score": None,
            "capacity_score": None,
            "mismatch": False,
            "binding_constraint": "none",
            "used_capacity_only": False,
            "used_tolerance_only": False,
        }

    if capacity_score is None:
        return {
            "final_risk_score": round(tolerance_score, 2),
            "risk_category": score_to_category(tolerance_score),
            "tolerance_score": tolerance_score,
            "capacity_score": None,
            "mismatch": False,
            "binding_constraint": "none",
            "used_capacity_only": False,
            "used_tolerance_only": True,
        }

    blended = round(
        tolerance_score * BLEND_WEIGHT_TOLERANCE + capacity_score * BLEND_WEIGHT_CAPACITY,
        2,
    )
    mismatch = abs(tolerance_score - capacity_score) > MISMATCH_THRESHOLD
    binding_constraint = "none"
    final_score = blended

    if mismatch:
        if tolerance_score > capacity_score:
            binding_constraint = "capacity"
            if MISMATCH_CAP_ENABLED:
                final_score = min(blended, capacity_score + MISMATCH_MARGIN)
        else:
            binding_constraint = "tolerance"
            if MISMATCH_CAP_ENABLED:
                final_score = min(blended, tolerance_score)

    final_score = round(max(0.0, min(100.0, final_score)), 2)

    return {
        "final_risk_score": final_score,
        "risk_category": score_to_category(final_score),
        "tolerance_score": tolerance_score,
        "capacity_score": capacity_score,
        "mismatch": mismatch,
        "binding_constraint": binding_constraint,
        "used_capacity_only": False,
        "used_tolerance_only": False,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 5: Pure Orchestrator (build_risk_profile)
# ═══════════════════════════════════════════════════════════════════════════════

def build_risk_profile(
    user_id: str,
    tolerance_responses: Optional[Dict[str, str]] = None,
    financial_inputs: Optional[Dict[str, Any]] = None,
    financial_declaration: Optional[Dict[str, Any]] = None,
    goals: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Pure orchestrator function.

    Computes tolerance from the supplied attitude answers and capacity from
    declared facts/statements, blends them, and applies goal horizon caps.

    STRICTLY PURE: Does NOT call external services, network, or the LLM.
    """
    tolerance = score_risk_tolerance(tolerance_responses) if tolerance_responses else None
    stmt_inputs = financial_inputs or {}
    capacity_result = compute_risk_capacity(
        financial_declaration=financial_declaration,
        statement_inputs=stmt_inputs,
    )

    blend_result = blend_risk_scores(
        tolerance_score=tolerance["tolerance_score"] if tolerance else None,
        capacity_score=capacity_result["capacity_score"],
    )

    # Process goals with effective category mapping
    processed_goals: List[Dict[str, Any]] = []
    if goals:
        for g in goals:
            g_dict = dict(g)
            eff_cat = compute_goal_effective_category(
                final_category=blend_result["risk_category"],
                horizon_years=float(g_dict.get("horizon_years", 3.0)),
                may_need_early_withdrawal=bool(g_dict.get("may_need_early_withdrawal", False)),
            )
            g_dict["effective_category"] = eff_cat
            processed_goals.append(g_dict)

    evidence = dict(capacity_result.get("evidence", {}))
    confidence = capacity_result.get("confidence", "low")
    if "statement_coverage" in stmt_inputs:
        for key in ("statement_coverage", "monthly_cash_surplus", "unclassified_expense_ratio"):
            evidence[key] = stmt_inputs.get(key)
        if capacity_result.get("declaration_discrepancy"):
            evidence["confidence_reason"] = "income_disagreement"
        elif (evidence["unclassified_expense_ratio"] or 0) >= 0.20:
            evidence["confidence_reason"] = "unclassified_spending"
        if "confidence_reason" in evidence:
            confidence = "low"

    return {
        "user_id": user_id,
        "tolerance_responses": tolerance["filtered_responses"] if tolerance else {},
        "financial_declaration": financial_declaration,
        "goals": processed_goals,
        "questionnaire_version": RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
        # Missing answers are unassessed, never a measured Moderate tolerance.
        "tolerance_raw_score": tolerance["raw_score"] if tolerance else None,
        "tolerance_score": tolerance["tolerance_score"] if tolerance else None,
        "tolerance_category": tolerance["tolerance_category"] if tolerance else None,
        # Capacity scores
        "capacity_score": capacity_result["capacity_score"],
        "capacity_category": capacity_result["capacity_category"],
        "factor_scores": capacity_result.get("factor_scores", {}),
        "factor_breakdown": capacity_result.get("factor_breakdown", {}),
        "confidence": confidence,
        "data_source": capacity_result.get("data_source", {}),
        "declaration_discrepancy": capacity_result.get("declaration_discrepancy"),
        "evidence": evidence,
        "guidance": planning_guidance(evidence, confidence, processed_goals),
        # Blended result
        "final_risk_score": blend_result["final_risk_score"],
        "final_category": blend_result["risk_category"],
        "mismatch": blend_result["mismatch"],
        "binding_constraint": blend_result["binding_constraint"],
        "used_tolerance_only": blend_result.get("used_tolerance_only", False),
        "used_capacity_only": blend_result.get("used_capacity_only", False),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Part 6: LLM Natural Language Explanation
# ═══════════════════════════════════════════════════════════════════════════════

_EXPLANATION_SYSTEM_PROMPT = """\
You are an AI financial planning assistant explaining a user's risk profile \
assessment result. Your job is to produce a clear, empathetic, 2–4 sentence \
natural language explanation of their risk profile.

Rules:
- You MUST NOT alter the numeric score or category — only explain it.
- Mention whether the profile is based on declared facts or verified bank statements.
- Reference the key factors that drove the result (e.g. income stability, \
  savings buffer, debt obligations).
- Use plain language accessible to someone with no financial background.
- If a mismatch between tolerance and capacity is flagged, explicitly explain \
  the divergence and which constraint (tolerance vs. capacity) is binding.
- Keep the explanation concise (max 4 sentences).
- Do NOT give specific investment advice or recommend individual products.
"""


def generate_risk_explanation(
    tolerance_score: Optional[float],
    capacity_score: Optional[float],
    final_risk_score: float,
    risk_category: str,
    mismatch: bool,
    used_tolerance_only: bool,
    confidence: str = "medium",
    binding_constraint: str = "none",
    factor_scores: Optional[Dict[str, Optional[float]]] = None,
) -> str:
    """Generate an empathetic 2–4 sentence natural language explanation.

    Invokes the LLM gateway with multi-model fallback.
    Never passes raw rupee figures to the prompt; only normalized scores,
    category, confidence, and constraint metadata.
    """
    context_parts = [
        f"Overall Risk Profile: {risk_category} (Score: {final_risk_score:.1f}/100)",
        f"Risk Capacity (Financial Ability): {f'{capacity_score:.1f}/100' if capacity_score is not None else 'Not assessed'}",
        f"Assessment Confidence: {confidence}",
        "Assessment Basis: Deterministic tolerance/capacity scoring with goal horizon caps; unavailable components are unassessed.",
    ]

    if tolerance_score is not None:
        context_parts.append(f"Risk Tolerance: {tolerance_score:.1f}/100")
    else:
        context_parts.append("Risk Tolerance: Not assessed; no attitude answers available.")

    if factor_scores:
        for factor_name, score in factor_scores.items():
            if score is not None:
                context_parts.append(
                    f"- {factor_name.replace('_', ' ').title()}: {score_to_category(score)} ({score:.1f}/100)"
                )

    if mismatch:
        context_parts.append(
            f"Note: A significant mismatch exists between stated risk tolerance and financial capacity. "
            f"The {binding_constraint} constraint was applied to protect the user."
        )

    if used_tolerance_only:
        context_parts.append(
            "Note: Capacity score was not available. Profile is based solely on questionnaire responses."
        )

    user_prompt = "\n".join(context_parts)

    if call_llm_with_fallback is not None:
        try:
            response, used_model = call_llm_with_fallback(
                messages=[
                    {"role": "system", "content": _EXPLANATION_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=300,
            )
            explanation = response.choices[0].message.content.strip()
            if explanation:
                logger.info("Risk explanation generated via model '%s'", used_model)
                return explanation
        except Exception as e:
            logger.warning(
                "LLM explanation generation failed, using deterministic fallback: %s", e
            )

    return _build_fallback_explanation(
        tolerance_score=tolerance_score,
        capacity_score=capacity_score,
        final_risk_score=final_risk_score,
        risk_category=risk_category,
        mismatch=mismatch,
        used_tolerance_only=used_tolerance_only,
        confidence=confidence,
        binding_constraint=binding_constraint,
    )


def _build_fallback_explanation(
    tolerance_score: Optional[float],
    capacity_score: Optional[float],
    final_risk_score: float,
    risk_category: str,
    mismatch: bool,
    used_tolerance_only: bool,
    confidence: str = "medium",
    binding_constraint: str = "none",
) -> str:
    """Deterministic fallback explanation when LLM is unavailable."""
    if tolerance_score is None and capacity_score is None:
        return "Insufficient information to assess tolerance or financial capacity. Complete the questionnaire and financial declaration; the neutral placeholder is not an assessed risk score."
    parts = [
        f"Your overall risk profile is {risk_category} (score: {final_risk_score:.0f}/100)."
    ]

    if confidence == "low" and capacity_score is not None:
        parts.append(
            "This assessment is based on your declared financial facts; uploading verified bank statements will refine your profile."
        )
    elif capacity_score is not None:
        parts.append(
            f"Your risk profile is calibrated to your objective financial capacity ({capacity_score:.0f}/100), accounting for income stability, emergency savings, and debt obligations."
        )

    if used_tolerance_only:
        parts.append(
            "This score reflects your stated questionnaire preferences, as objective financial capacity could not be estimated."
        )
    elif tolerance_score is None:
        parts.append("Risk tolerance has not been assessed; complete the attitude questions to include your preferences.")
    elif mismatch and capacity_score is not None and tolerance_score is not None:
        if binding_constraint == "capacity":
            parts.append(
                f"Your stated comfort with risk ({tolerance_score:.0f}/100) is higher than what your current financial capacity supports ({capacity_score:.0f}/100). "
                f"To protect your financial security, your final profile is anchored to your capacity."
            )
        elif binding_constraint == "tolerance":
            parts.append(
                f"Your financial numbers indicate capacity for higher risk ({capacity_score:.0f}/100), but your stated preference is {score_to_category(tolerance_score).lower()} ({tolerance_score:.0f}/100). "
                f"We respect your preference and do not recommend aggressive exposure."
            )

    return " ".join(parts)

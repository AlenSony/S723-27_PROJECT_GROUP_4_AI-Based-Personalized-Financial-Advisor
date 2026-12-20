"""
Deterministic Loan Affordability Assessment Module.

Provides FOIR-based loan affordability calculations using only the user's
own financial data. All numeric loan math is deterministic, callable, and
independently testable — the LLM never computes or estimates these values.

This module does NOT recommend specific lenders, loan products, or interest
rates. It assesses AFFORDABILITY and FEASIBILITY given the user's financial
data, using rates/tenures the USER specifies as hypotheticals.

Key concepts:
  - FOIR (Fixed Obligation to Income Ratio): sum of existing fixed monthly
    obligations plus a hypothetical new EMI, divided by reliable monthly
    income. Indian lending practice commonly treats FOIR above ~50-55%
    as high risk / likely to be declined.
  - EMI: Equated Monthly Instalment, computed via the standard
    reducing-balance formula.

Threshold constants are named and documented, not magic numbers, since
they represent real-world policy values that may need adjustment.

TODO: Once a Risk Profiler agent exists (app/ml/risk_profiler.py), wire
      its output into the framing of verdicts — e.g. a conservative
      profile should produce more cautious framing at the same numeric
      affordability level.
"""

from typing import Optional

# ── Named threshold constants ────────────────────────────────────────────────
# These reflect Indian lending industry norms for FOIR-based assessment.
# They are NOT fixed regulatory limits — adjust as real-world practice evolves.

FOIR_CAUTION_THRESHOLD = 0.40
"""FOIR at or below this level: loan is 'recommended' (comfortable)."""

FOIR_HIGH_RISK_THRESHOLD = 0.50
"""FOIR above CAUTION but at or below this level: 'consider_with_caution'.
FOIR above this level: 'not_recommended'."""

MIN_COMPLETE_MONTHS = 3
"""Minimum number of complete (non-partial) months of financial data
required for reliable income/expense averages. Endpoints return
'insufficient_data' if the user has fewer than this many complete months.

This threshold is defined here as a single source of truth. The project
does not have a pre-existing minimum-data-months constant elsewhere —
existing modules use per-payee occurrence thresholds (min_occurrences = 3
in income_detection.py) rather than month-level minimums."""

ILLUSTRATIVE_ANNUAL_RATE = 10.0
"""An illustrative interest rate (% p.a.) used by the /capacity endpoint
to show general borrowing capacity. Clearly labeled as illustrative, NOT
an offer or prediction of actual rates available to the user."""

ILLUSTRATIVE_TENURES = [12, 24, 36, 60]
"""Tenure scenarios (in months) used by the /capacity endpoint."""


# ── EMI calculation ──────────────────────────────────────────────────────────

def compute_emi(
    principal: float,
    annual_interest_rate: float,
    tenure_months: int,
) -> float:
    """Compute the Equated Monthly Instalment using the standard
    reducing-balance formula.

    EMI = P × r × (1+r)^n / ((1+r)^n − 1)

    where:
      P = principal (loan amount)
      r = monthly interest rate = annual_interest_rate / 12 / 100
      n = tenure_months

    Parameters
    ----------
    principal : float
        Loan amount in currency units.
    annual_interest_rate : float
        Annual interest rate as a percentage (e.g. 10.0 for 10% p.a.).
    tenure_months : int
        Loan tenure in months (must be > 0).

    Returns
    -------
    float
        Monthly EMI rounded to 2 decimal places.

    Edge cases
    ----------
    - If annual_interest_rate == 0 (interest-free loan), returns
      principal / tenure_months rather than dividing by zero.
    - If principal <= 0 or tenure_months <= 0, returns 0.0.
    """
    if principal <= 0 or tenure_months <= 0:
        return 0.0

    return round(unrounded_emi(principal, annual_interest_rate, tenure_months), 2)


def unrounded_emi(principal, annual_interest_rate, tenure_months):
    """Shared formula for float estimates and Decimal repayment schedules."""
    if annual_interest_rate == 0:
        return principal / tenure_months
    r = annual_interest_rate / 12 / 100
    factor = (1 + r) ** tenure_months
    return principal * r * factor / (factor - 1)


def estimate_emis(principal: float, tenure_months: int, annual_rate: float,
                  minimum_rate: float | None = None) -> tuple[float, float | None]:
    """Return the assessment EMI and, for a range, the EMI at its lower end."""
    emi = compute_emi(principal, annual_rate, tenure_months)
    lower = (compute_emi(principal, minimum_rate, tenure_months)
             if minimum_rate is not None and minimum_rate < annual_rate else None)
    return emi, lower


# ── Affordability assessment ─────────────────────────────────────────────────

def assess_loan_affordability(
    monthly_reliable_income: float,
    existing_fixed_obligations: float,
    hypothetical_emi: float,
    essential_expense: float,
) -> dict:
    """Assess whether a hypothetical loan EMI is affordable given the
    user's financial data.

    Parameters
    ----------
    monthly_reliable_income : float
        Reliable recurring monthly income (salary/recurring income only,
        never one-off/irregular credits).
    existing_fixed_obligations : float
        Loan/EMI debits plus net recurring transfer obligations.
    hypothetical_emi : float
        The EMI for the loan being assessed.
    essential_expense : float
        Monthly essential expenses (groceries, utilities, transport,
        education, healthcare — from Essential bucket).

    Returns
    -------
    dict
        {
            "foir": float | None,
            "disposable_income_after_loan": float,
            "verdict": str,
            "evidence": dict
        }

    Verdict logic
    -------------
    - "recommended": foir <= FOIR_CAUTION_THRESHOLD AND
      disposable_income_after_loan >= 0
    - "consider_with_caution": FOIR_CAUTION_THRESHOLD < foir <=
      FOIR_HIGH_RISK_THRESHOLD AND disposable_income_after_loan >= 0
    - "not_recommended": foir > FOIR_HIGH_RISK_THRESHOLD OR
      disposable_income_after_loan < 0 (whichever condition is worse
      takes precedence — a negative disposable income overrides a
      "recommended" or "caution" FOIR verdict)
    - "insufficient_data": monthly_reliable_income <= 0
    """
    # Compute disposable income regardless (can be negative — meaningful signal)
    disposable = (
        monthly_reliable_income
        - existing_fixed_obligations
        - hypothetical_emi
        - essential_expense
    )

    # Evidence dict — every number used, nothing is a black box
    evidence = {
        "monthly_reliable_income": monthly_reliable_income,
        "existing_fixed_obligations": existing_fixed_obligations,
        "hypothetical_emi": hypothetical_emi,
        "essential_expense": essential_expense,
        "foir": None,
        "disposable_income_after_loan": round(disposable, 2),
    }

    # Handle insufficient data
    if monthly_reliable_income <= 0:
        evidence["foir"] = None
        return {
            "foir": None,
            "disposable_income_after_loan": round(disposable, 2),
            "verdict": "insufficient_data",
            "evidence": evidence,
        }

    # Compute FOIR
    foir = (existing_fixed_obligations + hypothetical_emi) / monthly_reliable_income
    foir = round(foir, 4)
    evidence["foir"] = foir

    # Determine verdict — negative disposable income overrides FOIR verdict
    if disposable < 0:
        verdict = "not_recommended"
    elif foir > FOIR_HIGH_RISK_THRESHOLD:
        verdict = "not_recommended"
    elif foir > FOIR_CAUTION_THRESHOLD:
        verdict = "consider_with_caution"
    else:
        verdict = "recommended"

    return {
        "foir": foir,
        "disposable_income_after_loan": round(disposable, 2),
        "verdict": verdict,
        "evidence": evidence,
    }


# ── Maximum safe loan amount ─────────────────────────────────────────────────

def additional_emi_capacity(income: float, obligations: float, limit: float) -> float:
    return round(max(0.0, income * limit - obligations), 2)


def max_safe_loan_amount(
    monthly_reliable_income: float,
    existing_fixed_obligations: float,
    essential_expense: float,
    annual_interest_rate: float,
    tenure_months: int,
    target_foir: Optional[float] = None,
) -> dict:
    """Compute the maximum loan principal that keeps FOIR at or below
    the FOIR_CAUTION_THRESHOLD (the 'recommended' boundary — the safer
    threshold for a 'how much COULD I safely borrow' question).

    Back-solves compute_emi()'s formula for the principal that produces
    the target maximum EMI at the given rate/tenure.

    Parameters
    ----------
    monthly_reliable_income : float
        Reliable recurring monthly income.
    existing_fixed_obligations : float
        Sum of existing fixed monthly obligations.
    essential_expense : float
        Monthly essential expenses.
    annual_interest_rate : float
        Annual interest rate as a percentage.
    tenure_months : int
        Loan tenure in months.

    Returns
    -------
    dict
        {
            "max_safe_emi": float,
            "max_safe_principal": float,
            "foir_at_this_level": float | None
        }

    Edge cases
    ----------
    - If existing obligations alone already exceed FOIR_CAUTION_THRESHOLD
      of income, returns max_safe_emi=0 and max_safe_principal=0.
    - If monthly_reliable_income <= 0, returns all zeros with
      foir_at_this_level=None.
    """
    if monthly_reliable_income <= 0:
        return {
            "max_safe_emi": 0.0,
            "max_safe_principal": 0.0,
            "foir_at_this_level": None,
        }

    # Maximum total obligations (including new EMI) at the safe threshold
    limit = target_foir if target_foir is not None else FOIR_CAUTION_THRESHOLD
    max_new_emi = additional_emi_capacity(monthly_reliable_income, existing_fixed_obligations, limit)

    if max_new_emi <= 0:
        # Existing obligations already exceed the safe threshold
        existing_foir = existing_fixed_obligations / monthly_reliable_income
        return {
            "max_safe_emi": 0.0,
            "max_safe_principal": 0.0,
            "foir_at_this_level": round(existing_foir, 4),
        }

    # Back-solve for principal: P = EMI × ((1+r)^n - 1) / (r × (1+r)^n)
    if annual_interest_rate == 0:
        # Interest-free: EMI = P / n → P = EMI × n
        max_principal = max_new_emi * tenure_months
    else:
        r = annual_interest_rate / 12.0 / 100.0
        n = tenure_months
        factor = ((1 + r) ** n)
        max_principal = max_new_emi * (factor - 1) / (r * factor)

    max_principal = round(max_principal, 2)
    foir_at_level = round(
        (existing_fixed_obligations + max_new_emi) / monthly_reliable_income, 4
    )

    return {
        "max_safe_emi": max_new_emi,
        "max_safe_principal": max_principal,
        "foir_at_this_level": foir_at_level,
    }

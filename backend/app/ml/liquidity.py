"""Pure emergency coverage calculation; contributions are not cash reserves."""

from math import isfinite


def emergency_fund_months(
    liquid_reserves: float | None,
    essential_expenses: float | None,
    monthly_obligations: float = 0.0,
) -> float | None:
    """Cover essential living costs plus contractual monthly obligations.

    Unknown reserves or a missing/nonpositive burn rate cannot establish runway.
    Known zero reserves produce zero coverage when the denominator is known.
    """
    if liquid_reserves is None or essential_expenses is None:
        return None
    values = (liquid_reserves, essential_expenses, monthly_obligations)
    if not all(isfinite(v) and v >= 0 for v in values):
        return None
    burn = essential_expenses + monthly_obligations
    return round(liquid_reserves / burn, 2) if burn > 0 else None

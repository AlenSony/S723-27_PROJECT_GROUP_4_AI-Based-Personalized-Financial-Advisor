"""Indian resident individuals with ordinary slab-rate income. All inputs in INR."""
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(ge=0, le=10**10, decimal_places=2, allow_inf_nan=False)]
Receipt = Literal["Salary", "Bank interest", "Deposit interest", "Business receipts",
                  "Other income", "Own transfer", "Loan principal", "Exempt gift",
                  "Refund", "Review"]

class StatementScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: Literal[2024, 2025, 2026]
    overrides: dict[str, Receipt] = Field(default_factory=dict, max_length=10000)


class TaxRequest(StatementScope):
    occupation: Literal["Salaried", "Business", "Both", "Other"]
    age: Literal["Under 60", "60–79", "80+"] = "Under 60"
    ordinary_resident: bool = False
    salary: Money | None = None
    interest: Money | None = None
    profit: Money | None = None
    other_income: Money | None = None
    old_exemptions: Money = Decimal(0)
    old_deductions: Money = Decimal(0)
    new_deductions: Money = Decimal(0)
    tds: Money = Decimal(0)
    prepaid: Money = Decimal(0)

# Lower bounds, then marginal rates in percent. Year means April start year.
_NEW = {
    2024: [(300000, 5), (700000, 10), (1000000, 15), (1200000, 20), (1500000, 30)],
    2025: [(400000, 5), (800000, 10), (1200000, 15), (1600000, 20), (2000000, 25), (2400000, 30)],
}
_OLD = {"Under 60": [(250000, 5), (500000, 20), (1000000, 30)],
        "60–79": [(300000, 5), (500000, 20), (1000000, 30)],
        "80+": [(500000, 20), (1000000, 30)]}


def _round10(value):
    # Ignore paise before rounding taxable income and the final balance.
    return Decimal(int(value)).quantize(Decimal("1E1"), rounding=ROUND_HALF_UP)


def _regime(p, salary, gross, new):
    bands = _NEW[min(p.year, 2025)] if new else _OLD[p.age]
    exempt = 0 if new else p.old_exemptions
    standard = min(salary - exempt, 75000 if new else 50000)
    eligible = p.new_deductions if new else p.old_deductions
    taxable = _round10(gross - exempt - standard - eligible)
    slab, previous = Decimal(0), 0
    for floor, rate in bands:
        slab += max(0, taxable - floor) * Decimal(rate - previous) / 100
        previous = rate
    limit, maximum = (500000, 12500)
    if new:
        limit, maximum = (700000, 25000) if p.year == 2024 else (1200000, 60000)
    rebate = min(slab, maximum) if taxable <= limit else 0
    relief = max(0, slab - (taxable - limit)) if new and taxable > limit else 0
    after = slab - rebate - relief
    cess = after * Decimal("0.04")
    liability = after + cess
    balance = _round10(liability - p.tds - p.prepaid)
    return dict(gross=gross, exempt=exempt, standard=standard, deductions=eligible,
                taxable=taxable, slab=slab, rebate=rebate, relief=relief, cess=cess,
                liability=liability, tds=p.tds, prepaid=p.prepaid,
                payable=max(0, balance), refund=max(0, -balance))


def income_defaults(receipts: dict):
    return dict(salary=receipts["Salary"],
                interest=receipts["Bank interest"] + receipts["Deposit interest"],
                other_income=receipts["Other income"])


def estimate(p: TaxRequest, receipts: dict):
    amounts = income_defaults(receipts)
    for field in amounts:
        if (entered := getattr(p, field)) is not None:
            amounts[field] = entered
    amounts["profit"] = p.profit
    salary = amounts["salary"]
    errors = []
    if not p.ordinary_resident:
        errors.append("Confirm Indian tax residency and ordinary slab-rate income to compare regimes. "
                      "Special-rate gains, losses and complex returns need individual review.")
    if (p.occupation in {"Business", "Both"} or receipts["Business receipts"]) and p.profit is None:
        errors.append("Enter verified taxable business profit, including zero if applicable. Turnover is excluded.")
    if p.occupation in {"Salaried", "Both"} and not salary and p.salary is None:
        errors.append("No salary was identified. Enter gross salary from your records.")
    gross = salary + amounts["interest"] + amounts["other_income"] + (p.profit or 0)
    if not gross and receipts["Review"]:
        errors.append("No income identified. Review unresolved credits or enter annual income first.")
    if p.old_exemptions > salary:
        errors.append("Old-regime salary exemptions exceed gross salary.")
    if (p.old_deductions > gross - p.old_exemptions - min(salary - p.old_exemptions, 50000)
            or p.new_deductions > gross - min(salary, 75000)):
        errors.append("Eligible deductions must fit the income remaining after salary deductions.")
    if gross > 5000000:
        errors.append("Gross income exceeds this estimator's INR 50 lakh limit. Check surcharge with a CA.")
    sources = {k: "Entered" if getattr(p, k) is not None else
               "Statement" if amount is not None else "Not supplied" for k, amount in amounts.items()}
    result = dict(inputs=amounts, input_sources=sources, blockers=errors, comparison=None)
    if not errors:
        old, new = [_regime(p, salary, gross, flag) for flag in (False, True)]
        gap = old["liability"] - new["liability"]
        result["comparison"] = dict(old=old, new=new, savings=abs(gap),
                                    lower="New" if gap > 0 else "Old" if gap < 0 else "Equal")
    return result


TAX_LINES = {
    "gross": "Gross income", "exempt": "Salary exemptions", "standard": "Standard deduction",
    "deductions": "Other deductions", "taxable": "Taxable income", "slab": "Slab tax",
    "rebate": "Rebate", "relief": "Marginal relief", "cess": "Health and education cess",
    "liability": "Tax including cess", "tds": "TDS", "prepaid": "Other tax paid",
    "payable": "Net payable", "refund": "Potential refund",
}

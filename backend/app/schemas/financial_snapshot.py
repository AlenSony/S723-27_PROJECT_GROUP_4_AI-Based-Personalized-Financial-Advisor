"""INR amounts are serialized as decimal strings, as in the dashboard API."""
from datetime import date as Date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class Figure(BaseModel):
    amount: Decimal | None
    source_ids: list[str] = Field(default_factory=list)


class Source(BaseModel):
    kind: Literal["transaction", "statement", "reserve"]
    account_id: str | None = None
    date: Date | None = None
    transaction_id: str | None = None
    statement_ids: list[str] = Field(default_factory=list)
    category: str | None = None
    original_transaction_id: str | None = None
    matched_transfer_id: str | None = None
    loan_id: str | None = None
    payment_id: str | None = None
    allocation_id: str | None = None
    # Values use each figure's sign convention. A debit can be partly allocated.
    amounts: dict[str, Decimal]


class AccountCoverage(BaseModel):
    account_id: str
    statement_ids: list[str]
    covered_through: Date | None
    complete: bool
    opening_cash: Figure
    closing_cash: Figure


class FinancialSnapshot(BaseModel):
    currency: Literal["INR"] = "INR"
    start_date: Date
    as_of: Date
    accounts: list[AccountCoverage]
    coverage_complete: bool
    is_partial_month: bool
    opening_cash: Figure
    closing_cash: Figure
    take_home_income: Figure
    ordinary_spending: Figure
    spending_by_category: dict[str, Figure]
    emi_payments: Figure
    investment_contributions: Figure
    invested_assets_added: Figure
    additional_tax_payments: Figure
    tax_reserve: Figure
    internal_transfers: Figure
    transfers_in: Figure
    transfers_out: Figure
    other_credits: Figure
    other_debits: Figure
    net_cash_flow: Figure
    period_surplus: Figure
    calculated_closing_cash: Figure
    remaining_cash: Figure
    reconciliation: Literal["balanced", "mismatch", "incomplete", "unknown"]
    reconciliation_difference: Figure
    sources: dict[str, Source]
    warnings: list[str]

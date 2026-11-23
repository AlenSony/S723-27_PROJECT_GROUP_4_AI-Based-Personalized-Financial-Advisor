"""
Pydantic response models for Dashboard v2 endpoints:
  - GET /api/v1/dashboard/summary
  - GET /api/v1/dashboard/cashflow

All monetary amounts are represented as Decimal / exact integer paise to prevent
floating-point errors.
Each widget block includes a standard `status` ("ok" | "insufficient_data" | "error")
and an optional `basis` explanation.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field


WidgetStatus = Literal["ok", "insufficient_data", "error"]


# ── 1. Monthly Snapshot Widget ──────────────────────────────────────────────
class MonthlySnapshotWidget(BaseModel):
    status: WidgetStatus = "ok"
    total_income: Decimal = Field(default=Decimal("0.00"), description="Total monthly income in INR")
    total_expense: Decimal = Field(default=Decimal("0.00"), description="Total monthly expense/spend in INR")
    net_savings: Decimal = Field(default=Decimal("0.00"), description="Income minus total expense in INR")
    savings_rate: float = Field(default=0.0, description="Savings rate as percentage (0 to 100)")
    prev_month_income: Optional[Decimal] = None
    prev_month_expense: Optional[Decimal] = None
    prev_month_savings: Optional[Decimal] = None
    income_delta_pct: Optional[float] = None
    expense_delta_pct: Optional[float] = None
    is_partial_month: bool = False
    basis: Optional[str] = None


# ── 2. Safe-to-Spend Widget ─────────────────────────────────────────────────
class SafeToSpendWidget(BaseModel):
    status: WidgetStatus = "ok"
    safe_to_spend_amount: Decimal = Field(default=Decimal("0.00"), description="Remaining safe-to-spend balance for the month")
    daily_rate: Decimal = Field(default=Decimal("0.00"), description="Recommended max daily spend for remainder of month")
    days_remaining: int = Field(default=0, description="Calendar days remaining in the month")
    total_days_in_month: int = Field(default=30)
    buffer_percentage: float = Field(default=15.0, description="Buffer reserved for unexpected expenses")
    basis: Optional[str] = None


# ── 3. Emergency Fund & Runway Widget ───────────────────────────────────────
class EmergencyFundWidget(BaseModel):
    status: WidgetStatus = "ok"
    runway_months: Optional[float] = Field(default=None, description="Months of expenses covered by liquid reserves; null if zero burn")
    target_runway_months: float = Field(default=6.0, description="Target emergency cushion (typically 3 to 6 months)")
    health_status: Literal["healthy", "building", "critical"] = "building"
    is_burn_rate_highlighted: bool = Field(default=False, description="True only if high income variability warrants burn rate focus")
    monthly_burn_rate: Decimal = Field(default=Decimal("0.00"), description="Average monthly burn rate in INR")
    cash_reserves: Optional[Decimal] = Field(default=None, description="Current liquid bank balance in INR")
    basis: Optional[str] = None


# ── 4. Category vs 3-Month Average Widget ──────────────────────────────────
class CategoryComparison(BaseModel):
    category: str
    amount: Decimal = Field(description="Current month spend in INR")
    avg_amount_3m: Decimal = Field(description="3-month trailing average spend in INR")
    delta_pct: float = Field(description="Percentage change vs 3-month average")
    is_overspent: bool = False


class CategoryVsAverageWidget(BaseModel):
    status: WidgetStatus = "ok"
    categories: List[CategoryComparison] = Field(default_factory=list)
    basis: Optional[str] = None


# ── 5. Alerts Feed (Top 5 Anomalies) Widget ─────────────────────────────────
class AlertItem(BaseModel):
    id: str
    title: str
    description: str
    amount: Decimal
    severity: Literal["low", "medium", "high"] = "medium"
    category: str
    date: Optional[str] = None


class AlertsFeedWidget(BaseModel):
    status: WidgetStatus = "ok"
    alerts: List[AlertItem] = Field(default_factory=list)
    basis: Optional[str] = None


# ── 6. 6-Month Trend Widget ────────────────────────────────────────────────
class TrendPoint(BaseModel):
    month: str # YYYY-MM
    income: Decimal
    expense: Decimal
    net_savings: Decimal
    savings_rate: float


class TrendWidget(BaseModel):
    status: WidgetStatus = "ok"
    history: List[TrendPoint] = Field(default_factory=list)
    basis: Optional[str] = None


# ── 7. Top 3 Savings Opportunities Widget ──────────────────────────────────
class SavingsOpportunityItem(BaseModel):
    id: str
    type: str # subscription, overspend, fee, idle_cash, leakage, repeat_anomaly
    category: str
    title: str
    potential_monthly_savings: Decimal
    potential_annual_savings: Decimal
    confidence: float
    action: str
    rationale: Optional[str] = None


class SavingsOpportunitiesWidget(BaseModel):
    status: WidgetStatus = "ok"
    opportunities: List[SavingsOpportunityItem] = Field(default_factory=list)
    total_potential_monthly_savings: Decimal = Decimal("0.00")
    basis: Optional[str] = None


# ── 8. Debt Load Widget ─────────────────────────────────────────────────────
class DebtLoadWidget(BaseModel):
    status: WidgetStatus = "ok"
    emi_to_income_ratio: float = Field(default=0.0, description="DTI % (Total EMI / Monthly Income * 100)")
    total_monthly_emi: Decimal = Field(default=Decimal("0.00"), description="Total monthly EMI obligations")
    active_debt_count: int = Field(default=0, description="Number of detected active loan/EMI obligations")
    debt_status: Literal["healthy", "moderate", "heavy"] = "healthy"
    basis: Optional[str] = None


# ── 9. Risk Summary Widget (Capacity-Only) ──────────────────────────────────
class RiskSummaryWidget(BaseModel):
    status: WidgetStatus = "ok"
    capacity_score: Optional[float] = None # 0 - 100
    capacity_category: Optional[str] = None # Conservative, Moderate, Aggressive, Very High
    confidence: Optional[str] = None # High, Medium, Low
    basis: Optional[str] = None


# ── 10. Upcoming Recurring Payments (Next 14 Days) Widget ───────────────────
class UpcomingPaymentItem(BaseModel):
    payee: str
    expected_date: str # YYYY-MM-DD
    estimated_amount: Decimal
    category: str
    day_of_month: int


class UpcomingPaymentsWidget(BaseModel):
    status: WidgetStatus = "ok"
    payments: List[UpcomingPaymentItem] = Field(default_factory=list)
    total_upcoming_14d: Decimal = Decimal("0.00")
    basis: Optional[str] = None


# ── Main Dashboard Summary Response ────────────────────────────────────────
class DashboardSummaryResponse(BaseModel):
    user_id: str
    month: str
    generated_at: str
    snapshot: MonthlySnapshotWidget
    safe_to_spend: SafeToSpendWidget
    emergency_fund: EmergencyFundWidget
    category_vs_average: CategoryVsAverageWidget
    alerts: AlertsFeedWidget
    trend: TrendWidget
    savings: SavingsOpportunitiesWidget
    debt_load: DebtLoadWidget
    risk_summary: RiskSummaryWidget
    upcoming_payments: UpcomingPaymentsWidget


# ── Cash Flow Sankey Detail Screen Response ────────────────────────────────
class CashflowNode(BaseModel):
    id: str


class CashflowLink(BaseModel):
    source: str
    target: str
    value: float


class DashboardCashflowResponse(BaseModel):
    user_id: str
    month: str
    status: WidgetStatus = "ok"
    nodes: List[CashflowNode] = Field(default_factory=list)
    links: List[CashflowLink] = Field(default_factory=list)
    total_inflow: Decimal = Decimal("0.00")
    total_outflow: Decimal = Decimal("0.00")
    net_flow: Decimal = Decimal("0.00")
    basis: Optional[str] = None

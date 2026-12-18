"""
Dashboard v2 Service — Pure, deterministic, unit-testable financial calculators.

All currency computations use `Decimal` with 2 decimal places to avoid
floating-point rounding inaccuracies.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Any, Dict, List, Optional, Tuple
from app.ml.liquidity import emergency_fund_months
from app.ml.financial_events import CARD_REPAYMENT

from app.schemas.dashboard import (
    AlertItem,
    AlertsFeedWidget,
    CashflowLink,
    CashflowNode,
    CategoryComparison,
    CategoryVsAverageWidget,
    DashboardCashflowResponse,
    DashboardSummaryResponse,
    DebtLoadWidget,
    EmergencyFundWidget,
    MonthlySnapshotWidget,
    RiskSummaryWidget,
    SafeToSpendWidget,
    SavingsOpportunitiesWidget,
    SavingsOpportunityItem,
    TrendPoint,
    TrendWidget,
    UpcomingPaymentItem,
    UpcomingPaymentsWidget,
)

logger = logging.getLogger(__name__)


def to_decimal(val: Any) -> Decimal:
    """Safely convert numeric or string inputs to Decimal with 2 decimal places."""
    if val is None:
        return Decimal("0.00")
    try:
        d = Decimal(str(val))
        return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")


def transaction_amounts(txn: Dict[str, Any]) -> Tuple[Decimal, Decimal]:
    """Return (debit, credit), preferring the persisted amount/direction pair.

    Split debit/credit fields are supported for legacy callers only. When an
    amount is present, direction is required: categories cannot establish it.
    """
    zero = Decimal("0.00")
    if txn.get('is_internal_transfer') or txn.get('category') == 'Own Account Transfer':
        return zero, zero
    if txn.get('needs_review') and txn.get('is_expense') is False:
        return zero, zero

    def positive(value: Any) -> Decimal:
        amount = to_decimal(value)
        return max(zero, amount) if amount.is_finite() else zero

    if "amount" in txn:
        amount = positive(txn["amount"])
        if txn.get("is_expense") is True:
            return amount, zero
        if txn.get("is_expense") is False:
            return zero, amount
        return zero, zero
    return positive(txn.get("debit_amount")), positive(txn.get("credit_amount"))


def transaction_debit(txn: Dict[str, Any]) -> Decimal:
    if txn.get('category') == CARD_REPAYMENT:
        return Decimal("0.00")
    return transaction_amounts(txn)[0]


# ── 1. Monthly Snapshot Calculator ───────────────────────────────────────────
def calculate_monthly_snapshot(
    current_summary: Optional[Dict[str, Any]],
    prev_summary: Optional[Dict[str, Any]] = None,
) -> MonthlySnapshotWidget:
    """Compute monthly snapshot comparing current month to previous month."""
    if not current_summary:
        return MonthlySnapshotWidget(
            status="insufficient_data",
            basis="No statement summary data available for this month.",
        )

    income = to_decimal(current_summary.get("total_income", 0))
    expense = to_decimal(current_summary.get("net", current_summary.get("net_expense", 0)))
    savings = income - expense
    
    savings_rate_raw = current_summary.get("savings_rate")
    if savings_rate_raw is not None:
        savings_rate = float(savings_rate_raw)
    else:
        savings_rate = float((savings / income) * 100) if income > Decimal("0.00") else 0.0

    prev_income: Optional[Decimal] = None
    prev_expense: Optional[Decimal] = None
    prev_savings: Optional[Decimal] = None
    income_delta_pct: Optional[float] = None
    expense_delta_pct: Optional[float] = None

    if prev_summary:
        prev_income = to_decimal(prev_summary.get("total_income", 0))
        prev_expense = to_decimal(prev_summary.get("net", prev_summary.get("net_expense", 0)))
        prev_savings = prev_income - prev_expense

        if prev_income > Decimal("0.00"):
            income_delta_pct = round(float((income - prev_income) / prev_income * 100), 1)
        if prev_expense > Decimal("0.00"):
            expense_delta_pct = round(float((expense - prev_expense) / prev_expense * 100), 1)

    return MonthlySnapshotWidget(
        status="ok",
        total_income=income,
        total_expense=expense,
        net_savings=savings,
        savings_rate=round(savings_rate, 1),
        prev_month_income=prev_income,
        prev_month_expense=prev_expense,
        prev_month_savings=prev_savings,
        income_delta_pct=income_delta_pct,
        expense_delta_pct=expense_delta_pct,
        is_partial_month=bool(current_summary.get("is_partial_month", False)),
        basis="Computed deterministically from monthly statement aggregates.",
    )


# ── 2. Safe-to-Spend Calculator ──────────────────────────────────────────────
def calculate_safe_to_spend(
    current_summary: Optional[Dict[str, Any]],
    as_of_date: date,
    buffer_percentage: float = 15.0,
) -> SafeToSpendWidget:
    """Compute daily safe-to-spend allowance for the remainder of the calendar month."""
    if not current_summary:
        return SafeToSpendWidget(
            status="insufficient_data",
            basis="No statement summary data available for safe-to-spend calculation.",
        )

    income = to_decimal(current_summary.get("total_income", 0))
    spent_so_far = to_decimal(current_summary.get("net", current_summary.get("net_expense", 0)))
    recurring = to_decimal(current_summary.get("total_recurring_obligation", 0))

    if income <= Decimal("0.00"):
        return SafeToSpendWidget(
            status="insufficient_data",
            basis="No detected income for this period.",
        )

    _, total_days = calendar.monthrange(as_of_date.year, as_of_date.month)
    days_remaining = max(1, total_days - as_of_date.day + 1)

    # Reserve buffer percentage from total income
    buffer_reserve = (income * to_decimal(buffer_percentage / 100.0)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    
    # Safe pool = income - buffer_reserve - spent_so_far
    remaining_pool = income - buffer_reserve - spent_so_far
    safe_to_spend = max(Decimal("0.00"), remaining_pool)
    daily_rate = (safe_to_spend / Decimal(days_remaining)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return SafeToSpendWidget(
        status="ok",
        safe_to_spend_amount=safe_to_spend,
        daily_rate=daily_rate,
        days_remaining=days_remaining,
        total_days_in_month=total_days,
        buffer_percentage=buffer_percentage,
        basis=f"Allocated across {days_remaining} remaining days after {buffer_percentage}% buffer.",
    )


# ── 3. Emergency Fund & Runway Calculator ────────────────────────────────────
def calculate_emergency_fund(
    cash_reserves: Optional[Decimal],
    recent_monthly_summaries: List[Dict[str, Any]],
    income_stability_cv: Optional[float] = None,
    target_months: float = 6.0,
) -> EmergencyFundWidget:
    """Compute emergency cushion and liquid runway."""
    if cash_reserves is None:
        return EmergencyFundWidget(
            status="insufficient_data",
            basis="Liquid reserves are unknown. Declare available liquid savings or provide a statement closing balance.",
        )

    # Average monthly expenses across up to last 3 months
    expenses: List[Decimal] = []
    complete = [s for s in recent_monthly_summaries if not s.get("is_partial_month", False)]
    for s in complete[-3:]:
        if "total_essential" in s:
            exp = to_decimal(s["total_essential"]) + to_decimal(s.get("total_recurring_obligation", 0))
        else:
            # Compatibility with summaries predating the essential bucket.
            exp = to_decimal(s.get("net", s.get("net_expense", 0)))
        if exp.is_finite() and exp >= Decimal("0.00"):
            expenses.append(exp)

    avg_monthly_burn = (
        (sum(expenses) / Decimal(len(expenses))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if expenses
        else Decimal("0.00")
    )

    runway_months: Optional[float] = None
    coverage = emergency_fund_months(float(cash_reserves), float(avg_monthly_burn))
    if coverage is not None:
        runway_months = round(coverage, 1)
    if runway_months is None:
        return EmergencyFundWidget(
            status="insufficient_data", cash_reserves=cash_reserves,
            basis="A positive monthly essential cost from complete months is required to calculate emergency coverage.",
        )

    health_status: str
    if runway_months >= 6.0:
        health_status = "healthy"
    elif runway_months >= 3.0:
        health_status = "building"
    else:
        health_status = "critical"

    # Burn rate is highlighted only if income stability CV is high (> 0.35)
    is_burn_highlighted = bool(income_stability_cv is not None and income_stability_cv > 0.35)

    return EmergencyFundWidget(
        status="ok",
        runway_months=runway_months,
        target_runway_months=target_months,
        health_status=health_status,  # type: ignore[arg-type]
        is_burn_rate_highlighted=is_burn_highlighted,
        monthly_burn_rate=avg_monthly_burn,
        cash_reserves=cash_reserves,
        basis="Liquid reserves divided by essential expenses plus recurring obligations across up to three complete months.",
    )


# ── 4. Category vs 3-Month Average Calculator ────────────────────────────────
def calculate_category_vs_average(
    current_txns: List[Dict[str, Any]],
    historical_txns: List[Dict[str, Any]],
    target_month: str,
) -> CategoryVsAverageWidget:
    """Compare current month category spend against prior 3-month trailing average."""
    # Exclude non-spending categories
    excluded_categories = {"Income", "Transfer", "Investment", "Investments", "Credit Card Payment"}

    # Aggregate current month by category
    current_by_cat: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for t in current_txns:
        cat = str(t.get("category", "") or "Uncategorized").strip()
        if cat in excluded_categories:
            continue
        amt = transaction_debit(t)
        if amt > Decimal("0.00"):
            current_by_cat[cat] += amt

    # Find unique prior months in historical txns
    prior_txns_by_month: Dict[str, Dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: Decimal("0.00")))
    for t in historical_txns:
        d_str = str(t.get("date", t.get("transaction_date", "")))
        if len(d_str) >= 7:
            m = d_str[:7]
            if m < target_month:
                cat = str(t.get("category", "") or "Uncategorized").strip()
                if cat not in excluded_categories:
                    amt = transaction_debit(t)
                    if amt > Decimal("0.00"):
                        prior_txns_by_month[m][cat] += amt

    # Take the 3 most recent prior months
    prior_months = sorted(prior_txns_by_month.keys())[-3:]
    num_prior = len(prior_months)

    comparisons: List[CategoryComparison] = []
    all_categories = set(current_by_cat.keys())

    for cat in all_categories:
        curr_amt = current_by_cat[cat]
        if num_prior > 0:
            sum_prior = sum(prior_txns_by_month[m][cat] for m in prior_months)
            avg_3m = (sum_prior / Decimal(num_prior)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            avg_3m = curr_amt

        if avg_3m > Decimal("0.00"):
            delta_pct = round(float((curr_amt - avg_3m) / avg_3m * 100), 1)
        else:
            delta_pct = 100.0 if curr_amt > Decimal("0.00") else 0.0

        is_overspent = bool(delta_pct > 15.0 and curr_amt > Decimal("500.00"))

        comparisons.append(
            CategoryComparison(
                category=cat,
                amount=curr_amt,
                avg_amount_3m=avg_3m,
                delta_pct=delta_pct,
                is_overspent=is_overspent,
            )
        )

    # Sort by amount descending
    comparisons.sort(key=lambda c: c.amount, reverse=True)

    status = "ok" if comparisons else "insufficient_data"
    return CategoryVsAverageWidget(
        status=status,
        categories=comparisons[:8], # top 8 categories
        basis=f"Compared against {num_prior} prior month(s) baseline." if num_prior else "Baseline established from current month.",
    )


# ── 5. Alerts Feed Calculator (Top 5 Anomalies) ──────────────────────────────
def calculate_alerts(
    current_txns: List[Dict[str, Any]],
    spending_analysis_flags: Optional[List[Dict[str, Any]]] = None,
) -> AlertsFeedWidget:
    """Generate top 5 priority alerts based on spending spikes and anomalous transactions."""
    alerts: List[AlertItem] = []

    # 1. From spending analyzer flagged categories
    if spending_analysis_flags:
        for f in spending_analysis_flags:
            if f.get("flagged"):
                cat = str(f.get("category", "General"))
                spent = to_decimal(f.get("total_spent", 0))
                baseline = to_decimal(f.get("baseline_avg", 0))
                pct = f.get("percent_change", 0)
                severity = str(f.get("severity", "medium")).lower()
                if severity not in {"low", "medium", "high"}:
                    severity = "medium"

                alerts.append(
                    AlertItem(
                        id=f"flag_{cat.lower().replace(' ', '_')}",
                        title=f"Spike in {cat}",
                        description=f"Spent ₹{spent} ({pct:+.0f}% above usual ₹{baseline}). {f.get('reason', '')}".strip(),
                        amount=spent,
                        severity=severity,  # type: ignore[arg-type]
                        category=cat,
                    )
                )

    # 2. From individual large anomalous debits (> ₹5,000 or top outliers)
    debits = [
        t for t in current_txns
        if transaction_debit(t) > Decimal("5000.00")
        and str(t.get("category", "")).lower() not in {"income", "transfer", "investment", "investments"}
    ]
    # Sort largest debits
    debits.sort(key=transaction_debit, reverse=True)

    for i, t in enumerate(debits[:3]):
        amt = transaction_debit(t)
        desc = str(t.get("description", t.get("narration", "Transaction"))).strip()
        cat = str(t.get("category", "Uncategorized")).strip()
        d_str = str(t.get("date", t.get("transaction_date", "")))

        alert_id = f"high_val_{t.get('transaction_id', t.get('_id', i))}"
        if not any(a.id == alert_id for a in alerts):
            alerts.append(
                AlertItem(
                    id=alert_id,
                    title=f"Large Transaction: {desc[:25]}",
                    description=f"High-value debit of ₹{amt} in {cat} on {d_str}.",
                    amount=amt,
                    severity="high" if amt > Decimal("20000.00") else "medium",
                    category=cat,
                    date=d_str,
                )
            )

    return AlertsFeedWidget(
        status="ok",
        alerts=alerts[:5],
        basis="Identified from category baseline deviations and high-value single transactions.",
    )


# ── 6. Trend Calculator (Last 6 Months) ──────────────────────────────────────
def calculate_trend(
    monthly_summaries: List[Dict[str, Any]],
    limit: int = 6,
) -> TrendWidget:
    """Format chronological 6-month financial trajectory."""
    if not monthly_summaries:
        return TrendWidget(
            status="insufficient_data",
            basis="No monthly statement records found.",
        )

    # Sort by month ascending and take last `limit`
    sorted_summaries = sorted(monthly_summaries, key=lambda s: str(s.get("month", "")))[-limit:]
    history: List[TrendPoint] = []

    for s in sorted_summaries:
        m = str(s.get("month", ""))
        inc = to_decimal(s.get("total_income", 0))
        exp = to_decimal(s.get("net", s.get("net_expense", 0)))
        savings = inc - exp
        
        savings_rate_raw = s.get("savings_rate")
        if savings_rate_raw is not None:
            try:
                rate = float(savings_rate_raw)
            except (ValueError, TypeError):
                rate = 0.0
        else:
            rate = float((savings / inc) * 100) if inc > Decimal("0.00") else 0.0

        history.append(
            TrendPoint(
                month=m,
                income=inc,
                expense=exp,
                net_savings=savings,
                savings_rate=round(rate, 1),
            )
        )

    return TrendWidget(
        status="ok",
        history=history,
        basis=f"Trend across {len(history)} calendar months.",
    )


# ── 7. Top 3 Savings Opportunities Calculator ────────────────────────────────
def calculate_savings_opportunities(
    current_txns: List[Dict[str, Any]],
    historical_txns: List[Dict[str, Any]],
    target_month: str,
) -> SavingsOpportunitiesWidget:
    """Run deterministic savings detectors and return the top 3 high-impact opportunities."""
    from app.agents.savings.detectors.subscriptions import detect_subscriptions
    from app.agents.savings.detectors.overspend import detect_overspend
    from app.agents.savings.detectors.fees import detect_fees
    from app.agents.savings.detectors.idle_cash import detect_idle_cash
    from app.agents.savings.detectors.leakage import detect_leakage
    from app.agents.savings.detectors.repeat_anomalies import detect_repeat_anomalies
    from app.agents.savings.models import Opportunity

    all_txns = historical_txns + current_txns
    detected: List[Opportunity] = []

    try:
        detected.extend(detect_subscriptions(all_txns, target_month=target_month))
    except Exception as e:
        logger.debug("detect_subscriptions skipped: %s", e)

    try:
        detected.extend(detect_overspend(all_txns, target_month=target_month))
    except Exception as e:
        logger.debug("detect_overspend skipped: %s", e)

    try:
        detected.extend(detect_fees(current_txns, target_month=target_month))
    except Exception as e:
        logger.debug("detect_fees skipped: %s", e)

    try:
        detected.extend(detect_leakage(current_txns, target_month=target_month))
    except Exception as e:
        logger.debug("detect_leakage skipped: %s", e)

    # Sort opportunities by priority (or monthly_saving)
    detected.sort(key=lambda o: (o.monthly_saving * o.confidence), reverse=True)

    items: List[SavingsOpportunityItem] = []
    total_savings = Decimal("0.00")

    for i, o in enumerate(detected[:3]):
        monthly_amt = to_decimal(o.monthly_saving)
        annual_amt = (monthly_amt * Decimal("12.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_savings += monthly_amt

        items.append(
            SavingsOpportunityItem(
                id=f"savings_{o.type}_{i}",
                type=o.type,
                category=o.category,
                title=o.title,
                potential_monthly_savings=monthly_amt,
                potential_annual_savings=annual_amt,
                confidence=round(float(o.confidence), 2),
                action=o.action,
                rationale=o.action,
            )
        )

    # If no detector triggered, provide a healthy baseline suggestion
    if not items:
        return SavingsOpportunitiesWidget(
            status="ok",
            opportunities=[],
            total_potential_monthly_savings=Decimal("0.00"),
            basis="No unnecessary recurring fees or excessive leakage detected.",
        )

    return SavingsOpportunitiesWidget(
        status="ok",
        opportunities=items,
        total_potential_monthly_savings=total_savings,
        basis="Identified by deterministic subscription, fee, and leakage rules.",
    )


# ── 8. Debt Load Calculator ──────────────────────────────────────────────────
def calculate_debt_load(
    current_txns: List[Dict[str, Any]],
    monthly_income: Decimal,
) -> DebtLoadWidget:
    """Compute EMI burden, DTI percentage, and debt strain category."""
    emi_txns: List[Dict[str, Any]] = []
    emi_keywords = {"loan", "emi", "bajaj", "finance", "home loan", "personal loan", "car loan"}

    for t in current_txns:
        cat = str(t.get("category", "")).lower()
        desc = str(t.get("description", t.get("narration", ""))).lower()
        if "loan" in cat or "emi" in cat or any(k in desc for k in emi_keywords):
            amt = transaction_debit(t)
            if amt > Decimal("0.00"):
                emi_txns.append(t)

    total_emi = sum((transaction_debit(t) for t in emi_txns), Decimal("0.00"))
    dti_ratio = round(float((total_emi / monthly_income) * 100), 1) if monthly_income > Decimal("0.00") else 0.0

    debt_status: str
    if dti_ratio <= 30.0:
        debt_status = "healthy"
    elif dti_ratio <= 50.0:
        debt_status = "moderate"
    else:
        debt_status = "heavy"

    return DebtLoadWidget(
        status="ok",
        emi_to_income_ratio=dti_ratio,
        total_monthly_emi=total_emi,
        active_debt_count=len(emi_txns),
        debt_status=debt_status,  # type: ignore[arg-type]
        basis=f"DTI {dti_ratio}% computed from detected monthly loan installments.",
    )


# ── 9. Risk Summary Calculator (Capacity-Only) ───────────────────────────────
def calculate_risk_summary(
    risk_profile_doc: Optional[Dict[str, Any]],
) -> RiskSummaryWidget:
    """Format capacity-only risk profile summary."""
    if not risk_profile_doc:
        return RiskSummaryWidget(
            status="insufficient_data",
            basis="No risk capacity profile completed yet. Take the capacity assessment to unlock.",
        )

    score = risk_profile_doc.get("capacity_score")
    category = risk_profile_doc.get("capacity_category") or risk_profile_doc.get("category")
    confidence = risk_profile_doc.get("confidence", "Medium")

    factors = risk_profile_doc.get("factors", {})
    basis_parts = []
    if factors:
        for k, v in list(factors.items())[:3]:
            basis_parts.append(f"{k.replace('_', ' ').capitalize()}: {v}/100")
    basis = "Capacity factors: " + ", ".join(basis_parts) if basis_parts else "Evaluated from financial stability metrics."

    try:
        score_val = round(float(score), 1) if score is not None else None
    except (ValueError, TypeError):
        score_val = None

    return RiskSummaryWidget(
        status="ok",
        capacity_score=score_val,
        capacity_category=category,
        confidence=confidence,
        basis=basis,
    )


# ── 10. Upcoming Recurring Payments Calculator (Next 14 Days) ────────────────
def calculate_upcoming_payments(
    all_transactions: List[Dict[str, Any]],
    as_of_date: date,
    window_days: int = 14,
) -> UpcomingPaymentsWidget:
    """Detect recurring payments and project those expected in the next 14 calendar days."""
    if not all_transactions:
        return UpcomingPaymentsWidget(
            status="insufficient_data",
            basis="No transaction history to predict upcoming debits.",
        )

    # Group debit transactions by payee / normalized merchant
    from app.ml.normalize import normalize_merchant
    grouped: Dict[str, List[Tuple[date, Decimal, str]]] = defaultdict(list)

    for t in all_transactions:
        amt = transaction_debit(t)
        if amt <= Decimal("0.00"):
            continue

        desc = str(t.get("description", t.get("narration", "")) or "").strip()
        norm = normalize_merchant(desc)
        payee = str(t.get("payee_id", "") or "").strip() or norm
        if not payee:
            continue

        d_str = str(t.get("date", t.get("transaction_date", "")))
        try:
            d = datetime.strptime(d_str[:10], "%Y-%m-%d").date()
            cat = str(t.get("category", "General")).strip()
            grouped[payee].append((d, amt, cat))
        except Exception:
            continue

    upcoming: List[UpcomingPaymentItem] = []
    target_dates = [as_of_date + timedelta(days=i) for i in range(window_days + 1)]
    days_set = {d.day for d in target_dates}

    total_upcoming = Decimal("0.00")

    for payee, txns in grouped.items():
        if len(txns) < 2:
            continue

        # Look for regular day of month
        days = [t[0].day for t in txns]
        avg_day = int(round(sum(days) / len(days)))
        amounts = [t[1] for t in txns]
        avg_amt = (sum(amounts) / Decimal(len(amounts))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        category = txns[-1][2]

        if avg_day in days_set:
            # Find the matching target date
            matching_date = next((d for d in target_dates if d.day == avg_day), None)
            if matching_date:
                total_upcoming += avg_amt
                upcoming.append(
                    UpcomingPaymentItem(
                        payee=payee[:25],
                        expected_date=matching_date.strftime("%Y-%m-%d"),
                        estimated_amount=avg_amt,
                        category=category,
                        day_of_month=avg_day,
                    )
                )

    upcoming.sort(key=lambda u: u.expected_date)

    return UpcomingPaymentsWidget(
        status="ok",
        payments=upcoming[:6],
        total_upcoming_14d=total_upcoming,
        basis=f"Projected from historical payment cycle patterns across {window_days} days.",
    )


# ── Cash Flow Sankey Detail Screen Calculator ────────────────────────────────
def calculate_cashflow_sankey(
    month_txns: List[Dict[str, Any]],
    user_id: str,
    target_month: str,
) -> DashboardCashflowResponse:
    """Build Cash Flow Sankey nodes and links."""
    if not month_txns:
        return DashboardCashflowResponse(
            user_id=user_id,
            month=target_month,
            status="insufficient_data",
            basis="No transactions recorded for this month.",
        )

    income_by_category: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    expense_by_category: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

    for t in month_txns:
        cat = str(t.get("category", "") or "Uncategorized").strip()
        debit, credit = transaction_amounts(t)

        if credit > Decimal("0.00"):
            income_by_category[cat] += credit
        elif debit > Decimal("0.00"):
            expense_by_category[cat] += debit

    total_inflow = sum(income_by_category.values())
    total_outflow = sum(expense_by_category.values())
    net_flow = total_inflow - total_outflow

    pool_node = "Total Inflow"
    nodes_set = {pool_node}
    links: List[CashflowLink] = []

    # Inflow sources -> Total Inflow
    for src, amt in income_by_category.items():
        if amt > Decimal("0.00"):
            nodes_set.add(src)
            links.append(CashflowLink(source=src, target=pool_node, value=float(amt)))

    # Total Inflow -> Expense categories
    for exp_cat, amt in expense_by_category.items():
        if amt > Decimal("0.00"):
            nodes_set.add(exp_cat)
            links.append(CashflowLink(source=pool_node, target=exp_cat, value=float(amt)))

    # Balance into Surplus or Deficit
    if net_flow > Decimal("0.00"):
        nodes_set.add("Surplus / Savings")
        links.append(CashflowLink(source=pool_node, target="Surplus / Savings", value=float(net_flow)))
    elif net_flow < Decimal("0.00"):
        nodes_set.add("Deficit / Burn")
        links.append(CashflowLink(source=pool_node, target="Deficit / Burn", value=float(-net_flow)))

    node_objects = [CashflowNode(id=n) for n in sorted(nodes_set)]

    return DashboardCashflowResponse(
        user_id=user_id,
        month=target_month,
        status="ok",
        nodes=node_objects,
        links=links,
        total_inflow=total_inflow,
        total_outflow=total_outflow,
        net_flow=net_flow,
        basis="Mapped all cash inflows and outflows into a balanced multi-stage network.",
    )

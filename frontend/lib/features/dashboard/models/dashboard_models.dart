// Strongly-typed models for Dashboard v2 and Cashflow Detail Screen.

double _toDouble(dynamic val, [double fallback = 0.0]) {
  if (val == null) return fallback;
  if (val is num) return val.toDouble();
  if (val is String) return double.tryParse(val) ?? fallback;
  return fallback;
}

double? _toNullableDouble(dynamic val) {
  if (val == null) return null;
  if (val is num) return val.toDouble();
  if (val is String) return double.tryParse(val);
  return null;
}

int _toInt(dynamic val, [int fallback = 0]) {
  if (val == null) return fallback;
  if (val is int) return val;
  if (val is num) return val.toInt();
  if (val is String) return int.tryParse(val) ?? fallback;
  return fallback;
}

class MonthlySnapshotData {
  final String status;
  final double totalIncome;
  final double totalExpense;
  final double netSavings;
  final double savingsRate;
  final double? prevMonthIncome;
  final double? prevMonthExpense;
  final double? prevMonthSavings;
  final double? incomeDeltaPct;
  final double? expenseDeltaPct;
  final bool isPartialMonth;
  final String? basis;

  MonthlySnapshotData({
    required this.status,
    required this.totalIncome,
    required this.totalExpense,
    required this.netSavings,
    required this.savingsRate,
    this.prevMonthIncome,
    this.prevMonthExpense,
    this.prevMonthSavings,
    this.incomeDeltaPct,
    this.expenseDeltaPct,
    required this.isPartialMonth,
    this.basis,
  });

  factory MonthlySnapshotData.fromJson(Map<String, dynamic> json) {
    return MonthlySnapshotData(
      status: json['status'] as String? ?? 'ok',
      totalIncome: _toDouble(json['total_income']),
      totalExpense: _toDouble(json['total_expense']),
      netSavings: _toDouble(json['net_savings']),
      savingsRate: _toDouble(json['savings_rate']),
      prevMonthIncome: _toNullableDouble(json['prev_month_income']),
      prevMonthExpense: _toNullableDouble(json['prev_month_expense']),
      prevMonthSavings: _toNullableDouble(json['prev_month_savings']),
      incomeDeltaPct: _toNullableDouble(json['income_delta_pct']),
      expenseDeltaPct: _toNullableDouble(json['expense_delta_pct']),
      isPartialMonth: json['is_partial_month'] as bool? ?? false,
      basis: json['basis'] as String?,
    );
  }
}

class SafeToSpendData {
  final String status;
  final double safeToSpendAmount;
  final double dailyRate;
  final int daysRemaining;
  final int totalDaysInMonth;
  final double bufferPercentage;
  final String? basis;

  SafeToSpendData({
    required this.status,
    required this.safeToSpendAmount,
    required this.dailyRate,
    required this.daysRemaining,
    required this.totalDaysInMonth,
    required this.bufferPercentage,
    this.basis,
  });

  factory SafeToSpendData.fromJson(Map<String, dynamic> json) {
    return SafeToSpendData(
      status: json['status'] as String? ?? 'ok',
      safeToSpendAmount: _toDouble(json['safe_to_spend_amount']),
      dailyRate: _toDouble(json['daily_rate']),
      daysRemaining: _toInt(json['days_remaining']),
      totalDaysInMonth: _toInt(json['total_days_in_month'], 30),
      bufferPercentage: _toDouble(json['buffer_percentage'], 15.0),
      basis: json['basis'] as String?,
    );
  }
}

class EmergencyFundData {
  final String status;
  final double? runwayMonths;
  final double targetRunwayMonths;
  final String healthStatus; // healthy, building, critical
  final bool isBurnRateHighlighted;
  final double monthlyBurnRate;
  final double? cashReserves;
  final String? basis;

  EmergencyFundData({
    required this.status,
    this.runwayMonths,
    required this.targetRunwayMonths,
    required this.healthStatus,
    required this.isBurnRateHighlighted,
    required this.monthlyBurnRate,
    this.cashReserves,
    this.basis,
  });

  factory EmergencyFundData.fromJson(Map<String, dynamic> json) {
    return EmergencyFundData(
      status: json['status'] as String? ?? 'ok',
      runwayMonths: _toNullableDouble(json['runway_months']),
      targetRunwayMonths: _toDouble(json['target_runway_months'], 6.0),
      healthStatus: json['health_status'] as String? ?? 'building',
      isBurnRateHighlighted: json['is_burn_rate_highlighted'] as bool? ?? false,
      monthlyBurnRate: _toDouble(json['monthly_burn_rate']),
      cashReserves: _toNullableDouble(json['cash_reserves']),
      basis: json['basis'] as String?,
    );
  }
}

class CategoryComparisonData {
  final String category;
  final double amount;
  final double avgAmount3m;
  final double deltaPct;
  final bool isOverspent;

  CategoryComparisonData({
    required this.category,
    required this.amount,
    required this.avgAmount3m,
    required this.deltaPct,
    required this.isOverspent,
  });

  factory CategoryComparisonData.fromJson(Map<String, dynamic> json) {
    return CategoryComparisonData(
      category: json['category'] as String? ?? 'General',
      amount: _toDouble(json['amount']),
      avgAmount3m: _toDouble(json['avg_amount_3m']),
      deltaPct: _toDouble(json['delta_pct']),
      isOverspent: json['is_overspent'] as bool? ?? false,
    );
  }
}

class CategoryVsAverageData {
  final String status;
  final List<CategoryComparisonData> categories;
  final String? basis;

  CategoryVsAverageData({
    required this.status,
    required this.categories,
    this.basis,
  });

  factory CategoryVsAverageData.fromJson(Map<String, dynamic> json) {
    final list = (json['categories'] as List? ?? [])
        .map((e) => CategoryComparisonData.fromJson(e as Map<String, dynamic>))
        .toList();
    return CategoryVsAverageData(
      status: json['status'] as String? ?? 'ok',
      categories: list,
      basis: json['basis'] as String?,
    );
  }
}

class AlertItemData {
  final String id;
  final String title;
  final String description;
  final double amount;
  final String severity; // low, medium, high
  final String category;
  final String? date;

  AlertItemData({
    required this.id,
    required this.title,
    required this.description,
    required this.amount,
    required this.severity,
    required this.category,
    this.date,
  });

  factory AlertItemData.fromJson(Map<String, dynamic> json) {
    return AlertItemData(
      id: json['id'] as String? ?? '',
      title: json['title'] as String? ?? 'Notice',
      description: json['description'] as String? ?? '',
      amount: _toDouble(json['amount']),
      severity: json['severity'] as String? ?? 'medium',
      category: json['category'] as String? ?? 'General',
      date: json['date'] as String?,
    );
  }
}

class AlertsFeedData {
  final String status;
  final List<AlertItemData> alerts;
  final String? basis;

  AlertsFeedData({
    required this.status,
    required this.alerts,
    this.basis,
  });

  factory AlertsFeedData.fromJson(Map<String, dynamic> json) {
    final list = (json['alerts'] as List? ?? [])
        .map((e) => AlertItemData.fromJson(e as Map<String, dynamic>))
        .toList();
    return AlertsFeedData(
      status: json['status'] as String? ?? 'ok',
      alerts: list,
      basis: json['basis'] as String?,
    );
  }
}

class TrendPointData {
  final String month;
  final double income;
  final double expense;
  final double netSavings;
  final double savingsRate;

  TrendPointData({
    required this.month,
    required this.income,
    required this.expense,
    required this.netSavings,
    required this.savingsRate,
  });

  factory TrendPointData.fromJson(Map<String, dynamic> json) {
    return TrendPointData(
      month: json['month'] as String? ?? '',
      income: _toDouble(json['income']),
      expense: _toDouble(json['expense']),
      netSavings: _toDouble(json['net_savings']),
      savingsRate: _toDouble(json['savings_rate']),
    );
  }
}

class TrendData {
  final String status;
  final List<TrendPointData> history;
  final String? basis;

  TrendData({
    required this.status,
    required this.history,
    this.basis,
  });

  factory TrendData.fromJson(Map<String, dynamic> json) {
    final list = (json['history'] as List? ?? [])
        .map((e) => TrendPointData.fromJson(e as Map<String, dynamic>))
        .toList();
    return TrendData(
      status: json['status'] as String? ?? 'ok',
      history: list,
      basis: json['basis'] as String?,
    );
  }
}

class SavingsOpportunityData {
  final String id;
  final String type;
  final String category;
  final String title;
  final double potentialMonthlySavings;
  final double potentialAnnualSavings;
  final double confidence;
  final String action;
  final String? rationale;

  SavingsOpportunityData({
    required this.id,
    required this.type,
    required this.category,
    required this.title,
    required this.potentialMonthlySavings,
    required this.potentialAnnualSavings,
    required this.confidence,
    required this.action,
    this.rationale,
  });

  factory SavingsOpportunityData.fromJson(Map<String, dynamic> json) {
    return SavingsOpportunityData(
      id: json['id'] as String? ?? '',
      type: json['type'] as String? ?? 'subscription',
      category: json['category'] as String? ?? 'General',
      title: json['title'] as String? ?? '',
      potentialMonthlySavings: _toDouble(json['potential_monthly_savings']),
      potentialAnnualSavings: _toDouble(json['potential_annual_savings']),
      confidence: _toDouble(json['confidence']),
      action: json['action'] as String? ?? '',
      rationale: json['rationale'] as String?,
    );
  }
}

class SavingsOpportunitiesData {
  final String status;
  final List<SavingsOpportunityData> opportunities;
  final double totalPotentialMonthlySavings;
  final String? basis;

  SavingsOpportunitiesData({
    required this.status,
    required this.opportunities,
    required this.totalPotentialMonthlySavings,
    this.basis,
  });

  factory SavingsOpportunitiesData.fromJson(Map<String, dynamic> json) {
    final list = (json['opportunities'] as List? ?? [])
        .map((e) => SavingsOpportunityData.fromJson(e as Map<String, dynamic>))
        .toList();
    return SavingsOpportunitiesData(
      status: json['status'] as String? ?? 'ok',
      opportunities: list,
      totalPotentialMonthlySavings: _toDouble(json['total_potential_monthly_savings']),
      basis: json['basis'] as String?,
    );
  }
}

class DebtLoadData {
  final String status;
  final double emiToIncomeRatio;
  final double totalMonthlyEmi;
  final int activeDebtCount;
  final String debtStatus; // healthy, moderate, heavy
  final String? basis;

  DebtLoadData({
    required this.status,
    required this.emiToIncomeRatio,
    required this.totalMonthlyEmi,
    required this.activeDebtCount,
    required this.debtStatus,
    this.basis,
  });

  factory DebtLoadData.fromJson(Map<String, dynamic> json) {
    return DebtLoadData(
      status: json['status'] as String? ?? 'ok',
      emiToIncomeRatio: _toDouble(json['emi_to_income_ratio']),
      totalMonthlyEmi: _toDouble(json['total_monthly_emi']),
      activeDebtCount: _toInt(json['active_debt_count']),
      debtStatus: json['debt_status'] as String? ?? 'healthy',
      basis: json['basis'] as String?,
    );
  }
}

class RiskSummaryData {
  final String status;
  final double? capacityScore;
  final String? capacityCategory;
  final String? confidence;
  final String? basis;

  RiskSummaryData({
    required this.status,
    this.capacityScore,
    this.capacityCategory,
    this.confidence,
    this.basis,
  });

  factory RiskSummaryData.fromJson(Map<String, dynamic> json) {
    return RiskSummaryData(
      status: json['status'] as String? ?? 'ok',
      capacityScore: _toNullableDouble(json['capacity_score']),
      capacityCategory: json['capacity_category'] as String?,
      confidence: json['confidence'] as String?,
      basis: json['basis'] as String?,
    );
  }
}

class UpcomingPaymentData {
  final String payee;
  final String expectedDate;
  final double estimatedAmount;
  final String category;
  final int dayOfMonth;

  UpcomingPaymentData({
    required this.payee,
    required this.expectedDate,
    required this.estimatedAmount,
    required this.category,
    required this.dayOfMonth,
  });

  factory UpcomingPaymentData.fromJson(Map<String, dynamic> json) {
    return UpcomingPaymentData(
      payee: json['payee'] as String? ?? '',
      expectedDate: json['expected_date'] as String? ?? '',
      estimatedAmount: _toDouble(json['estimated_amount']),
      category: json['category'] as String? ?? 'General',
      dayOfMonth: _toInt(json['day_of_month'], 1),
    );
  }
}

class UpcomingPaymentsData {
  final String status;
  final List<UpcomingPaymentData> payments;
  final double totalUpcoming14d;
  final String? basis;

  UpcomingPaymentsData({
    required this.status,
    required this.payments,
    required this.totalUpcoming14d,
    this.basis,
  });

  factory UpcomingPaymentsData.fromJson(Map<String, dynamic> json) {
    final list = (json['payments'] as List? ?? [])
        .map((e) => UpcomingPaymentData.fromJson(e as Map<String, dynamic>))
        .toList();
    return UpcomingPaymentsData(
      status: json['status'] as String? ?? 'ok',
      payments: list,
      totalUpcoming14d: _toDouble(json['total_upcoming_14d']),
      basis: json['basis'] as String?,
    );
  }
}

class DashboardSummaryData {
  final String userId;
  final String month;
  final String generatedAt;
  final MonthlySnapshotData snapshot;
  final SafeToSpendData safeToSpend;
  final EmergencyFundData emergencyFund;
  final CategoryVsAverageData categoryVsAverage;
  final AlertsFeedData alerts;
  final TrendData trend;
  final SavingsOpportunitiesData savings;
  final DebtLoadData debtLoad;
  final RiskSummaryData riskSummary;
  final UpcomingPaymentsData upcomingPayments;

  DashboardSummaryData({
    required this.userId,
    required this.month,
    required this.generatedAt,
    required this.snapshot,
    required this.safeToSpend,
    required this.emergencyFund,
    required this.categoryVsAverage,
    required this.alerts,
    required this.trend,
    required this.savings,
    required this.debtLoad,
    required this.riskSummary,
    required this.upcomingPayments,
  });

  factory DashboardSummaryData.fromJson(Map<String, dynamic> json) {
    return DashboardSummaryData(
      userId: json['user_id'] as String? ?? '',
      month: json['month'] as String? ?? '',
      generatedAt: json['generated_at'] as String? ?? '',
      snapshot: MonthlySnapshotData.fromJson(json['snapshot'] as Map<String, dynamic>? ?? {}),
      safeToSpend: SafeToSpendData.fromJson(json['safe_to_spend'] as Map<String, dynamic>? ?? {}),
      emergencyFund: EmergencyFundData.fromJson(json['emergency_fund'] as Map<String, dynamic>? ?? {}),
      categoryVsAverage: CategoryVsAverageData.fromJson(json['category_vs_average'] as Map<String, dynamic>? ?? {}),
      alerts: AlertsFeedData.fromJson(json['alerts'] as Map<String, dynamic>? ?? {}),
      trend: TrendData.fromJson(json['trend'] as Map<String, dynamic>? ?? {}),
      savings: SavingsOpportunitiesData.fromJson(json['savings'] as Map<String, dynamic>? ?? {}),
      debtLoad: DebtLoadData.fromJson(json['debt_load'] as Map<String, dynamic>? ?? {}),
      riskSummary: RiskSummaryData.fromJson(json['risk_summary'] as Map<String, dynamic>? ?? {}),
      upcomingPayments: UpcomingPaymentsData.fromJson(json['upcoming_payments'] as Map<String, dynamic>? ?? {}),
    );
  }
}

// ── Cash Flow Sankey Models ──────────────────────────────────────────────────
class SankeyNode {
  final String id;

  SankeyNode({required this.id});

  factory SankeyNode.fromJson(Map<String, dynamic> json) {
    return SankeyNode(id: json['id'] as String? ?? '');
  }
}

class SankeyLink {
  final String source;
  final String target;
  final double value;

  SankeyLink({
    required this.source,
    required this.target,
    required this.value,
  });

  factory SankeyLink.fromJson(Map<String, dynamic> json) {
    return SankeyLink(
      source: json['source'] as String? ?? '',
      target: json['target'] as String? ?? '',
      value: _toDouble(json['value']),
    );
  }
}

class DashboardCashflowData {
  final String userId;
  final String month;
  final String status;
  final List<SankeyNode> nodes;
  final List<SankeyLink> links;
  final double totalInflow;
  final double totalOutflow;
  final double netFlow;
  final String? basis;

  DashboardCashflowData({
    required this.userId,
    required this.month,
    required this.status,
    required this.nodes,
    required this.links,
    required this.totalInflow,
    required this.totalOutflow,
    required this.netFlow,
    this.basis,
  });

  factory DashboardCashflowData.fromJson(Map<String, dynamic> json) {
    return DashboardCashflowData(
      userId: json['user_id'] as String? ?? '',
      month: json['month'] as String? ?? '',
      status: json['status'] as String? ?? 'ok',
      nodes: (json['nodes'] as List? ?? [])
          .map((e) => SankeyNode.fromJson(e as Map<String, dynamic>))
          .toList(),
      links: (json['links'] as List? ?? [])
          .map((e) => SankeyLink.fromJson(e as Map<String, dynamic>))
          .toList(),
      totalInflow: _toDouble(json['total_inflow']),
      totalOutflow: _toDouble(json['total_outflow']),
      netFlow: _toDouble(json['net_flow']),
      basis: json['basis'] as String?,
    );
  }
}

// Backwards-compatible aliases for any transitional imports
typedef SankeyData = DashboardCashflowData;

class MonthlyIncomeExpense {
  const MonthlyIncomeExpense({
    required this.month,
    required this.isPartialMonth,
    required this.totalIncome,
    required this.salaryIncome,
    required this.otherIncome,
    required this.totalExpenditure,
    this.cardRepayments = 0,
    required this.expenditureByCategory,
    required this.net,
  });

  final String month;
  final bool isPartialMonth;
  final double totalIncome;
  final double salaryIncome;
  final double otherIncome;
  final double totalExpenditure;
  final double cardRepayments;
  final Map<String, double> expenditureByCategory;
  final double net;

  factory MonthlyIncomeExpense.fromJson(Map<String, dynamic> json) {
    return MonthlyIncomeExpense(
      month: json['month'] as String? ?? '',
      isPartialMonth: json['is_partial_month'] as bool? ?? false,
      totalIncome: (json['total_income'] as num? ?? 0).toDouble(),
      salaryIncome: (json['salary_income'] as num? ?? 0).toDouble(),
      otherIncome: (json['other_income'] as num? ?? 0).toDouble(),
      totalExpenditure: (json['total_expenditure'] as num? ?? 0).toDouble(),
      cardRepayments: (json['card_repayments'] as num? ?? 0).toDouble(),
      expenditureByCategory:
          (json['expenditure_by_category'] as Map<String, dynamic>? ?? {})
              .map((k, v) => MapEntry(k, (v as num).toDouble())),
      net: (json['net'] as num? ?? 0).toDouble(),
    );
  }
}

class RecurringIncomeSource {
  const RecurringIncomeSource({
    required this.occurrences,
    required this.avgAmount,
    required this.dayOfMonthSpread,
    required this.confidence,
  });

  final int occurrences;
  final double avgAmount;
  final int dayOfMonthSpread;
  final double confidence;

  factory RecurringIncomeSource.fromJson(Map<String, dynamic> json) {
    return RecurringIncomeSource(
      occurrences: json['occurrences'] as int? ?? 0,
      avgAmount: (json['avg_amount'] as num? ?? 0).toDouble(),
      dayOfMonthSpread: json['day_of_month_spread'] as int? ?? 0,
      confidence: (json['confidence'] as num? ?? 0).toDouble(),
    );
  }
}

class MonthlyReport {
  const MonthlyReport({
    required this.monthly,
    required this.recurringIncomeSources,
    this.transactionsNeedingReview = 0,
  });

  final List<MonthlyIncomeExpense> monthly;
  final Map<String, RecurringIncomeSource> recurringIncomeSources;
  final int transactionsNeedingReview;

  factory MonthlyReport.fromJson(Map<String, dynamic> json) {
    final monthlyList = (json['monthly'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .map(MonthlyIncomeExpense.fromJson)
        .toList();

    final sourcesMap =
        (json['recurring_income_sources'] as Map<String, dynamic>? ?? {}).map(
            (k, v) => MapEntry(
                k, RecurringIncomeSource.fromJson(v as Map<String, dynamic>)));

    return MonthlyReport(
      monthly: monthlyList,
      recurringIncomeSources: sourcesMap,
      transactionsNeedingReview:
          (json['transactions_needing_review'] as num? ?? 0).toInt(),
    );
  }
}

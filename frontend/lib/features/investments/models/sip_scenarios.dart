import 'dart:math' as math;

import 'investment_plan.dart';

/// All three paths use the same month-end payments and the same target basis.
class SipScenarios {
  SipScenarios({
    required InvestmentPlan plan,
    required this.rates,
    required this.inflation,
    required double? target,
    required this.targetIsToday,
  }) {
    if (rates.length != 3 ||
        rates[0] > rates[1] ||
        rates[1] > rates[2] ||
        !inflation.isFinite ||
        inflation < 0 ||
        inflation > 30) {
      throw ArgumentError('Check return assumptions and inflation');
    }
    paths = [
      for (final rate in rates)
        SipProjection(
          initial: plan.initialAmount,
          monthly: plan.monthlySip,
          months: plan.months,
          annualReturnPct: rate,
          annualIncomeGrowthPct: plan.annualIncomeGrowthPct,
          monthlyPoints: true,
          target: target,
          targetInflationPct: targetIsToday ? inflation : 0,
        ),
    ];
    // Each point is discounted for the time elapsed at that point.
    todayValues = [
      for (final path in paths)
        [
          for (final p in path.points)
            p.value / math.pow(1 + inflation / 100, p.month / 12)
        ]
    ];
  }

  final List<double> rates;
  final double inflation;
  final bool targetIsToday;
  late final List<SipProjection> paths;
  late final List<List<double>> todayValues;
  double? get futureTarget => paths.first.futureTarget;
}

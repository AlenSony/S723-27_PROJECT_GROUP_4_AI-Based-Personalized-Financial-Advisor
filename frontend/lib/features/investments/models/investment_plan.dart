import 'dart:math' as math;

import '../../../data/models/recommendations.dart';

class InvestmentPlan {
  const InvestmentPlan(
      {this.monthlyBudget,
      this.goalName = 'Custom scenario',
      this.targetAmount,
      this.initialAmount = 0,
      this.monthlySip = 0,
      this.months = 60,
      this.annualReturnPct = 0,
      this.monthlyIncome,
      this.annualIncomeGrowthPct = 0,
      this.reminderDay,
      this.updatedAt});

  final double? monthlyBudget, targetAmount;
  final String goalName;
  final double initialAmount, monthlySip, annualReturnPct;
  final int months;
  final double? monthlyIncome;
  final double annualIncomeGrowthPct;
  final int? reminderDay;
  final DateTime? updatedAt;

  factory InvestmentPlan.fromJson(Map<String, dynamic> json) => InvestmentPlan(
        monthlyBudget: (json['monthly_budget'] as num?)?.toDouble(),
        goalName: json['goal_name'] as String? ?? 'Custom scenario',
        targetAmount: (json['target_amount'] as num?)?.toDouble(),
        initialAmount: (json['initial_amount'] as num?)?.toDouble() ?? 0,
        monthlySip: (json['monthly_sip'] as num?)?.toDouble() ?? 0,
        months: (json['months'] as num?)?.toInt() ?? 60,
        annualReturnPct: (json['annual_return_pct'] as num?)?.toDouble() ?? 0,
        monthlyIncome: (json['monthly_income'] as num?)?.toDouble(),
        annualIncomeGrowthPct:
            (json['annual_income_growth_pct'] as num?)?.toDouble() ?? 0,
        reminderDay: (json['reminder_day'] as num?)?.toInt(),
        updatedAt: DateTime.tryParse(json['updated_at'] as String? ?? ''),
      );

  Map<String, dynamic> toJson() => {
        'monthly_budget': monthlyBudget,
        'goal_name': goalName,
        'target_amount': targetAmount,
        'initial_amount': initialAmount,
        'monthly_sip': monthlySip,
        'months': months,
        'annual_return_pct': annualReturnPct,
        'monthly_income': monthlyIncome,
        'annual_income_growth_pct': annualIncomeGrowthPct,
        'reminder_day': reminderDay,
      };
}

class ProjectionPoint {
  const ProjectionPoint(this.month, this.contributed, this.value);
  final int month;
  final double contributed, value;
}

/// Effective annual return converted to an equivalent monthly growth factor.
/// Contributions are added at month end. The target is in future rupees unless
/// the caller explicitly supplies an inflation rate for a present-day cost.
class SipProjection {
  SipProjection(
      {required double initial,
      required double monthly,
      required int months,
      required double annualReturnPct,
      double annualIncomeGrowthPct = 0,
      double targetInflationPct = 0,
      bool monthlyPoints = false,
      double? target}) {
    if (!initial.isFinite ||
        initial < 0 ||
        initial > 1e9 ||
        !monthly.isFinite ||
        monthly < 0 ||
        monthly > 1e8 ||
        !annualReturnPct.isFinite ||
        annualReturnPct < -20 ||
        annualReturnPct > 30 ||
        !annualIncomeGrowthPct.isFinite ||
        annualIncomeGrowthPct < 0 ||
        annualIncomeGrowthPct > 30 ||
        !targetInflationPct.isFinite ||
        targetInflationPct < 0 ||
        targetInflationPct > 30 ||
        months < 1 ||
        months > 600 ||
        (target != null &&
            (!target.isFinite || target <= 0 || target > 1e10))) {
      throw ArgumentError('Invalid investment simulation inputs');
    }
    final factor = math.pow(1 + annualReturnPct / 100, 1 / 12).toDouble();
    var value = initial;
    var initialGrowth = initial;
    var annuityFactor = 0.0;
    var contributionFactor = 1.0;
    var totalContributed = initial;
    points = [ProjectionPoint(0, initial, initial)];
    for (var month = 1; month <= months; month++) {
      if (month > 1 && (month - 1) % 12 == 0) {
        contributionFactor *= 1 + annualIncomeGrowthPct / 100;
      }
      final contribution = monthly * contributionFactor;
      value = value * factor + contribution;
      totalContributed += contribution;
      initialGrowth *= factor;
      annuityFactor = annuityFactor * factor + contributionFactor;
      if (monthlyPoints || month % 12 == 0 || month == months) {
        points.add(ProjectionPoint(month, totalContributed, value));
      }
    }
    futureValue = value;
    contributed = totalContributed;
    futureTarget = target == null
        ? null
        : target * math.pow(1 + targetInflationPct / 100, months / 12);
    requiredMonthly = futureTarget == null
        ? null
        : math.max(0.0, (futureTarget! - initialGrowth) / annuityFactor);
    gap = futureTarget == null ? null : math.max(0.0, futureTarget! - value);
  }

  late final List<ProjectionPoint> points;
  late final double futureValue, contributed;
  late final double? requiredMonthly, gap, futureTarget;
  double get growth => futureValue - contributed;
}

/// Financial availability is independent of simulator inputs. A saved or
/// hypothetical contribution never increases the recommendation's limit.
String? planUnavailableReason(PersonalizedRecommendationResponse? data) {
  if (data == null) {
    return 'Your financial plan is unavailable. You can still explore a scenario below.';
  }
  if (!data.hasRiskProfile) {
    return 'Complete your risk profile to personalize your monthly allocation.';
  }
  if (!data.surplus.sufficientData) {
    return 'Upload at least 3 complete months of statements to calculate your monthly budget.';
  }
  if (data.isDemoMode) {
    return 'Market data is illustrative. A personalized monthly allocation is unavailable.';
  }
  if (data.isStale) {
    return 'Refresh market data before using the monthly allocation.';
  }
  if (data.surplus.emergencyFundStatus != 'adequate') {
    return data.surplus.emergencyFundStatus == 'inadequate'
        ? 'Build your emergency reserve before committing to new investments.'
        : 'Verify your emergency reserve before committing to new investments.';
  }
  if (!data.surplus.monthlySurplus.isFinite ||
      data.surplus.monthlySurplus <= 0) {
    return 'No additional monthly investment budget is available from your current financial data.';
  }
  final weights = data.allocation.allocations;
  if (weights.isEmpty ||
      weights.any((e) => !e.weightPct.isFinite || e.weightPct < 0) ||
      (weights.fold(0.0, (sum, e) => sum + e.weightPct) - 100).abs() > 0.05) {
    return 'Your allocation is unavailable. Refresh your recommendations to try again.';
  }
  return null;
}

/// Distribute whole paise by largest remainder, so displayed amounts sum to
/// the chosen budget exactly, including budgets smaller than one rupee.
List<double> allocateMonthlyBudget(
    double budget, List<AllocationBucket> buckets) {
  if (!budget.isFinite ||
      budget < 0 ||
      budget > 1e8 ||
      buckets.isEmpty ||
      buckets.any((e) => !e.weightPct.isFinite || e.weightPct < 0)) {
    throw ArgumentError('Invalid budget or allocation');
  }
  final totalWeight = buckets.fold(0.0, (sum, e) => sum + e.weightPct);
  if ((totalWeight - 100).abs() > 0.05) {
    throw ArgumentError('Allocation must total 100%');
  }
  final paise = (budget * 100).round();
  final exact = buckets.map((e) => paise * e.weightPct / totalWeight).toList();
  final amounts = exact.map((e) => e.floor()).toList();
  final order = List.generate(buckets.length, (i) => i)
    ..sort((a, b) => (exact[b] - amounts[b]).compareTo(exact[a] - amounts[a]));
  final remainder = paise - amounts.fold(0, (sum, e) => sum + e);
  for (var i = 0; i < remainder; i++) {
    amounts[order[i]]++;
  }
  return amounts.map((amount) => amount / 100).toList();
}

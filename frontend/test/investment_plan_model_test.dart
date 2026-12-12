import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/investments/models/investment_plan.dart';
import 'support/investment_plan_fixtures.dart';

void main() {
  test('income growth steps up both contributions and starting SIP needed', () {
    final projection = SipProjection(
      initial: 0,
      monthly: 5000,
      months: 25,
      annualReturnPct: 0,
      annualIncomeGrowthPct: 5,
      target: 128512.50,
    );
    expect(projection.points.map((point) => point.month), [0, 12, 24, 25]);
    expect(projection.points[1].contributed, 60000);
    expect(projection.points[2].contributed, 123000);
    expect(projection.contributed, closeTo(128512.50, 1e-8));
    expect(projection.requiredMonthly, closeTo(5000, 1e-8));
  });

  test('zero return supports a goal, contributions and reverse SIP', () {
    final p = SipProjection(
        initial: 20000,
        monthly: 5000,
        months: 12,
        annualReturnPct: 0,
        target: 140000);
    expect(p.futureValue, 80000);
    expect(p.contributed, 80000);
    expect(p.growth, 0);
    expect(p.gap, 60000);
    expect(p.requiredMonthly, 10000);
  });
  test('effective annual conversion and end-of-month payments', () {
    final lump = SipProjection(
        initial: 1000, monthly: 0, months: 12, annualReturnPct: 10);
    expect(lump.futureValue, closeTo(1100, 1e-8));
    final sip = SipProjection(
        initial: 0,
        monthly: 1000,
        months: 12,
        annualReturnPct: 12.68250301319698,
        target: 12682.50301319698);
    expect(sip.futureValue, closeTo(12682.50301319698, 1e-6));
    expect(sip.requiredMonthly, closeTo(1000, 1e-6));
    final one = SipProjection(
        initial: 0, monthly: 1000, months: 1, annualReturnPct: 10);
    expect(one.futureValue, 1000);
  });
  test('loss scenarios, already funded goals and long horizons', () {
    final loss = SipProjection(
        initial: 1000,
        monthly: 0,
        months: 12,
        annualReturnPct: -10,
        target: 500);
    expect(loss.futureValue, closeTo(900, 1e-8));
    expect(loss.growth, closeTo(-100, 1e-8));
    expect(loss.requiredMonthly, 0);
    expect(loss.gap, 0);
    final long = SipProjection(
        initial: 1e9, monthly: 1e8, months: 600, annualReturnPct: 30);
    expect(long.futureValue.isFinite, isTrue);
    expect(long.points.last.month, 600);
  });
  test('invalid inputs are rejected rather than generating financial figures',
      () {
    expect(
        () => SipProjection(
            initial: 0, monthly: -1, months: 12, annualReturnPct: 0),
        throwsArgumentError);
    expect(
        () => SipProjection(
            initial: 0, monthly: 0, months: 0, annualReturnPct: 0),
        throwsArgumentError);
    expect(
        () => SipProjection(
            initial: double.nan, monthly: 0, months: 12, annualReturnPct: 0),
        throwsArgumentError);
    expect(
        () => SipProjection(
            initial: 0,
            monthly: 0,
            months: 12,
            annualReturnPct: double.infinity),
        throwsArgumentError);
  });
  test('allocation conserves the budget down to the paise', () {
    final buckets = [33.33, 33.33, 33.34]
        .map((weight) => AllocationBucket(
              assetClass: 'Asset',
              weightPct: weight,
              monthlyAmount: 0,
              rationale: '',
            ))
        .toList();
    for (final amount in [0.01, 100.0, 12345.67]) {
      final values = allocateMonthlyBudget(amount, buckets);
      expect(values.fold(0, (sum, v) => sum + (v * 100).round()),
          (amount * 100).round());
    }
  });
  test(
      'missing profile, stale, demo and zero surplus do not produce a live plan',
      () {
    expect(planUnavailableReason(planRecommendations()), isNull);
    for (final data in [
      null,
      planRecommendations(ready: false),
      planRecommendations(stale: true),
      planRecommendations(demo: true),
      planRecommendations(surplus: 0)
    ]) {
      expect(planUnavailableReason(data), isNotNull);
    }
  });
}

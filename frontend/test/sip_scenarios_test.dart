import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/investments/models/investment_plan.dart';
import 'package:frontend/features/investments/models/sip_scenarios.dart';
import 'package:frontend/features/investments/screens/sip_scenarios_screen.dart';
import 'package:frontend/features/investments/widgets/sip_scenarios_chart.dart';
import 'investment_plan_widget_test.dart' show openPlan, reveal;
import 'support/investment_plan_fixtures.dart';

const plan = InvestmentPlan(
    goalName: 'Retirement',
    monthlySip: 5000,
    initialAmount: 10000,
    months: 18,
    annualIncomeGrowthPct: 10,
    annualReturnPct: 0,
    targetAmount: 120000);

SipScenarios project(
        {bool today = false,
        double inflation = 5,
        List<double> rates = const [-4, 0, 8]}) =>
    SipScenarios(
        plan: plan,
        rates: rates,
        inflation: inflation,
        target: plan.targetAmount,
        targetIsToday: today);

void main() {
  test('future goal is unchanged and values are discounted at each month', () {
    final s = project();
    expect(s.futureTarget, 120000);
    expect(s.paths[1].points.length, 19);
    expect(s.paths[1].points[12].value, 70000);
    expect(s.paths[1].points[13].value, 75500);
    expect(s.paths[1].futureValue, 103000);
    expect(s.paths[1].gap, 17000);
    expect(s.todayValues[1][0], 10000);
    expect(s.todayValues[1][12], closeTo(70000 / 1.05, 1e-7));
    expect(s.todayValues[1].last, closeTo(103000 / math.pow(1.05, 1.5), 1e-7));
    expect(s.paths[0].futureValue, lessThan(s.paths[1].futureValue));
    expect(s.paths[2].futureValue, greaterThan(s.paths[1].futureValue));
    expect(project(inflation: 0).todayValues[1].last, 103000);
  });

  test('present goal inflates exactly once and each reverse SIP meets it', () {
    final s = project(today: true);
    expect(s.futureTarget, closeTo(120000 * math.pow(1.05, 1.5), 1e-6));
    for (final (i, p) in s.paths.indexed) {
      final replay = SipProjection(
          initial: 10000,
          monthly: p.requiredMonthly!,
          months: 18,
          annualReturnPct: s.rates[i],
          annualIncomeGrowthPct: 10);
      expect(replay.futureValue, closeTo(s.futureTarget!, 1e-5));
    }
  });

  test('unfunded and already funded targets, invalid assumptions', () {
    final s = SipScenarios(
        plan: const InvestmentPlan(months: 1, initialAmount: 1000),
        rates: [-20, 0, 30],
        inflation: 30,
        target: 100,
        targetIsToday: true);
    expect(s.paths.every((p) => p.requiredMonthly == 0), isTrue);
    expect(() => project(inflation: double.nan), throwsArgumentError);
    expect(() => project(inflation: -1), throwsArgumentError);
    expect(() => project(rates: [10, 5, 8]), throwsArgumentError);
    expect(() => project(rates: [-21, 0, 8]), throwsArgumentError);
  });

  testWidgets(
      'draft preview carries the unsaved SIP and never writes to My plan',
      (tester) async {
    final repo = MemoryPlanRepository();
    await openPlan(tester, repo);
    final example = find.text('Try ₹5,000 on ₹50,000 income');
    await reveal(tester, example);
    await tester.tap(example);
    await tester.pumpAndSettle();
    final button = find.text('Explore SIP scenarios');
    await reveal(tester, button);
    await tester.tap(button);
    await tester.pumpAndSettle();
    final preview =
        tester.widget<SipScenariosScreen>(find.byType(SipScenariosScreen));
    expect(preview.plan.monthlySip, 5000);
    expect(preview.plan.annualReturnPct, 8);
    await tester.enterText(find.widgetWithText(TextField, 'Inflation'), '7');
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(repo.saves, 0);
    final sip =
        tester.widget<TextFormField>(find.byKey(const ValueKey('goal-sip')));
    expect(sip.controller!.text, '5000');
  });

  testWidgets(
      'editing, validation and reset preserve the original target basis',
      (tester) async {
    tester.view.physicalSize = const Size(900, 1600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester
        .pumpWidget(const MaterialApp(home: SipScenariosScreen(plan: plan)));
    SipScenarios read() => tester
        .widget<SipScenariosChart>(find.byType(SipScenariosChart))
        .scenarios;
    expect(read().futureTarget, 120000);
    await tester.tap(find.text('Today’s rupees'));
    await tester.pumpAndSettle();
    expect(read().futureTarget, 120000);
    await tester.tap(find.text('Goal is in today’s rupees'));
    await tester.pumpAndSettle();
    expect(read().futureTarget, closeTo(120000 * math.pow(1.05, 1.5), 1e-6));
    await tester.enterText(find.widgetWithText(TextField, 'Baseline'), '15');
    await tester.pumpAndSettle();
    expect(find.byType(SipScenariosChart), findsNothing);
    expect(find.textContaining('Keep the baseline'), findsOneWidget);
    await tester.tap(find.text('Reset'));
    await tester.pumpAndSettle();
    expect(read().futureTarget, 120000);
    await tester.enterText(
        find.widgetWithText(TextField, 'Goal amount (optional)'), '');
    await tester.pumpAndSettle();
    expect(read().futureTarget, isNull);
    expect(find.textContaining('Enter a goal amount above'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
      'narrow screen with large text supports month selection and outcomes',
      (tester) async {
    tester.view.physicalSize = const Size(360, 920);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(MaterialApp(
        builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: const TextScaler.linear(1.4)),
            child: child!),
        home: const SipScenariosScreen(plan: plan)));
    await tester.scrollUntilVisible(find.byType(Slider), 220,
        scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    await tester.tap(find.byType(Slider));
    await tester.pumpAndSettle();
    expect(find.text('Month 9 of 18'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Starting SIP needed').last, 240,
        scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    expect(find.text('Shortfall'), findsNWidgets(3));
    expect(tester.takeException(), isNull);
  });
}

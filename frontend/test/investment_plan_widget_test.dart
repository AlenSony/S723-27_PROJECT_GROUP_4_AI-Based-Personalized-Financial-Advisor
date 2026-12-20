import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/providers/investment_plan_provider.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/screens/investment_recommendations_screen.dart';
import 'package:frontend/features/investments/widgets/plan_projection_chart.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';
import 'risk_recommendation_refresh_test.dart' show SignedInAuth;
import 'support/investment_plan_fixtures.dart';

final currentRecommendations =
    StateProvider<PersonalizedRecommendationResponse>(
        (ref) => planRecommendations());

Future<void> openPlan(WidgetTester tester, MemoryPlanRepository repository,
    {double width = 1100,
    double scale = 1,
    bool ready = true,
    ThemeData? theme}) async {
  FlutterSecureStorage.setMockInitialValues({});
  tester.view.physicalSize = Size(width, 1000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(ProviderScope(
      overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        investmentPlanRepositoryProvider.overrideWithValue(repository),
        riskProfileProvider.overrideWith((ref) => PlanRisk(ref)),
        currentRecommendations
            .overrideWith((ref) => planRecommendations(ready: ready)),
        recommendationsProvider
            .overrideWith((ref) async => ref.watch(currentRecommendations)),
      ],
      child: MaterialApp(
        theme: theme,
        builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: TextScaler.linear(scale)),
            child: child!),
        home: const InvestmentRecommendationsScreen(isSection: true),
      )));
  await tester.pumpAndSettle();
}

Future<void> reveal(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('saves a retirement SIP and schedules its chosen reminder day',
      (tester) async {
    const channel = MethodChannel('financial_advisor/sip_reminder');
    final messenger = tester.binding.defaultBinaryMessenger;
    final reminderDays = <int?>[];
    messenger.setMockMethodCallHandler(channel, (call) async {
      expect(call.method, 'update');
      reminderDays.add(call.arguments['day'] as int?);
      return true;
    });
    addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
    final repository = MemoryPlanRepository();
    await openPlan(tester, repository);

    final example = find.text('Try ₹5,000 on ₹50,000 income');
    await reveal(tester, example);
    await tester.tap(example);
    await tester.pumpAndSettle();
    final name = find.widgetWithText(TextFormField, 'Scenario name');
    await reveal(tester, name);
    await tester.enterText(name, 'Retirement savings');
    await tester.pumpAndSettle();
    expect(find.text('10%'), findsWidgets);
    expect(find.textContaining('5,250'), findsWidgets);

    final reminder =
        find.widgetWithText(SwitchListTile, 'Monthly mutual fund reminder');
    await reveal(tester, reminder);
    await tester.tap(reminder);
    await tester.pumpAndSettle();
    await tester.enterText(
        find.byKey(const ValueKey('goal-reminder-day')), '15');
    await reveal(tester, find.text('Save my plan'));
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(repository.saved!.goalName, 'Retirement savings');
    expect(repository.saved!.monthlyIncome, 50000);
    expect(repository.saved!.monthlySip, 5000);
    expect(repository.saved!.annualIncomeGrowthPct, 5);
    expect(repository.saved!.reminderDay, 15);
    expect(reminderDays, [15]);
    expect(find.text('Monthly reminder scheduled on this device.'),
        findsOneWidget);

    await reveal(tester, reminder);
    await tester.tap(reminder);
    await tester.pumpAndSettle();
    await reveal(tester, find.text('Save my plan'));
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(repository.saved!.reminderDay, isNull);
    expect(reminderDays, [15, null]);
  },
      variant: const TargetPlatformVariant({
        TargetPlatform.android,
        TargetPlatform.iOS,
      }));

  testWidgets('budget, goals, simulation and persistence work together',
      (tester) async {
    final repository = MemoryPlanRepository();
    await openPlan(tester, repository);
    expect(find.text('Your monthly investment plan'), findsOneWidget);
    final budget = find.byKey(const ValueKey('plan-budget'));
    expect(tester.widget<TextFormField>(budget).controller!.text, '10000');
    await reveal(tester, find.text('50% of surplus'));
    await tester.tap(find.text('50% of surplus'));
    await tester.pumpAndSettle();
    expect(tester.widget<TextFormField>(budget).controller!.text, '5000');
    await reveal(tester, find.text('Home Purchase · 3 yr'));
    await tester.tap(find.text('Home Purchase · 3 yr'));
    await tester.pumpAndSettle();
    expect(
        tester
            .widget<TextFormField>(find.byKey(const ValueKey('goal-target')))
            .controller!
            .text,
        '1000000');
    expect(
        tester
            .widget<TextFormField>(find.byKey(const ValueKey('goal-months')))
            .controller!
            .text,
        '36');
    await reveal(tester, find.text('Use my plan budget'));
    await tester.tap(find.text('Use my plan budget'));
    await tester.pumpAndSettle();
    expect(
        tester
            .widget<PlanProjectionChart>(find.byType(PlanProjectionChart))
            .projection
            .contributed,
        180000);
    await reveal(tester, find.text('Save my plan'));
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(repository.saved!.monthlyBudget, 5000);
    expect(repository.saved!.monthlySip, 5000);
    expect(repository.saved!.goalName, 'Home Purchase');
    expect(find.textContaining('Saved '), findsOneWidget);
    // Leave and reconstruct the entire screen to verify server-loaded inputs.
    await tester.pumpWidget(const SizedBox());
    await openPlan(tester, repository);
    expect(tester.widget<TextFormField>(budget).controller!.text, '5000');
    expect(
        tester
            .widget<TextFormField>(find.byKey(const ValueKey('goal-months')))
            .controller!
            .text,
        '36');
  });

  testWidgets(
      'invalid budget blocks saving and lower refreshed surplus withholds allocation',
      (tester) async {
    final repository = MemoryPlanRepository();
    await openPlan(tester, repository);
    final budget = find.byKey(const ValueKey('plan-budget'));
    await reveal(tester, budget);
    await tester.enterText(budget, '9000');
    final container = ProviderScope.containerOf(
        tester.element(find.byType(InvestmentRecommendationsScreen)));
    container.read(currentRecommendations.notifier).state =
        planRecommendations(surplus: 4000);
    await tester.pumpAndSettle();
    expect(tester.widget<TextFormField>(budget).controller!.text, '9000');
    expect(find.textContaining('Your budget exceeds'), findsOneWidget);
    expect(
        find.byType(ExpansionTile).evaluate().where((e) =>
            (e.widget as ExpansionTile).title is Text &&
            ((e.widget as ExpansionTile).title as Text).data ==
                'Large-Cap Equity'),
        isEmpty);
    await reveal(tester, find.text('Save my plan'));
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(repository.saves, 0);
  });

  testWidgets('save failure preserves inputs and permits retry',
      (tester) async {
    final repository = MemoryPlanRepository()..fail = true;
    await openPlan(tester, repository);
    await reveal(tester, find.text('Save my plan'));
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Could not save your plan.'), findsOneWidget);
    repository.fail = false;
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(repository.saved, isNotNull);
    expect(find.textContaining('Could not save your plan.'), findsNothing);
  });

  testWidgets(
      'missing financial data permits scenarios without actionable allocation',
      (tester) async {
    final repository = MemoryPlanRepository();
    await openPlan(tester, repository, ready: false);
    expect(find.byKey(const ValueKey('plan-budget')), findsNothing);
    expect(find.textContaining('Complete your risk profile'), findsWidgets);
    await tester.tap(find.text('Jump to SIP simulator'));
    await tester.pumpAndSettle();
    expect(find.text('Goal & SIP simulator').hitTestable(), findsOneWidget);
    final sip = find.byKey(const ValueKey('goal-sip'));
    await reveal(tester, sip);
    await tester.enterText(sip, '1000');
    await tester.pumpAndSettle();
    expect(
        tester
            .widget<PlanProjectionChart>(find.byType(PlanProjectionChart))
            .projection
            .futureValue,
        60000);
    expect(find.textContaining('Affordability is unverified'), findsOneWidget);
    await reveal(tester, find.text('Save my plan'));
    await tester.tap(find.text('Save my plan'));
    await tester.pumpAndSettle();
    expect(repository.saved!.monthlySip, 1000);
    expect(repository.saved!.monthlyBudget, isNull);
  });

  testWidgets('tab switching preserves unsaved plan edits', (tester) async {
    await openPlan(tester, MemoryPlanRepository());
    final budget = find.byKey(const ValueKey('plan-budget'));
    await reveal(tester, budget);
    await tester.enterText(budget, '4321');
    await tester.tap(find.text('Recommendations').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('My plan'));
    await tester.pumpAndSettle();
    expect(tester.widget<TextFormField>(budget).controller!.text, '4321');
  });

  for (final width in [360.0, 1280.0]) {
    testWidgets('my plan fits $width with enlarged text', (tester) async {
      await openPlan(tester, MemoryPlanRepository(), width: width, scale: 1.5);
      expect(tester.takeException(), isNull);
      await reveal(tester, find.byKey(const ValueKey('goal-rate')));
      expect(tester.takeException(), isNull);
      await reveal(tester, find.text('Save my plan'));
      expect(tester.takeException(), isNull);
    });
  }
}

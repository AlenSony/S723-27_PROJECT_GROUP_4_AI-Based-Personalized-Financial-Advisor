import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/dashboard/providers/dashboard_provider.dart';
import 'package:frontend/features/dashboard/screens/dashboard_screen.dart';
import 'package:frontend/features/dashboard/widgets/dashboard_panel.dart';
import 'package:frontend/features/dashboard/widgets/expenses_pie_chart.dart';
import 'package:frontend/features/monthly_report/models/monthly_report_model.dart';
import 'package:frontend/features/profile/providers/category_transactions_provider.dart';
import 'package:frontend/features/profile/screens/category_transactions_screen.dart';
import 'package:frontend/features/profile/providers/profile_provider.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';
import 'package:frontend/features/risk_profile/models/risk_profile.dart';
import 'package:frontend/routes/app_router.dart';

MonthlyReport report() => MonthlyReport.fromJson({
      'monthly': [
        {
          'month': '2026-09',
          'total_income': 120000,
          'total_expenditure': 30000,
          'expenditure_by_category': {
            'Food & Dining': 10000,
            'Rent': 15000,
            'Shopping': 4000,
            'Transport': 1000,
          },
          'net': 90000
        },
        {
          'month': '2026-10',
          'total_income': 80000,
          'total_expenditure': 20000,
          'expenditure_by_category': {
            'Food & Dining': 10000,
            'Rent': 5000,
            'Shopping': 4000,
            'Transport': 1000,
          },
          'net': 60000,
          'is_partial_month': true
        },
      ],
      'transactions_needing_review': 2,
    });

class TestAuth extends AuthNotifier {
  TestAuth() : super(ApiClient.instance) {
    state = const AuthAuthenticated(user: {'name': 'Test user'}, token: 'test');
  }
}

class EmptyRisk extends RiskProfileNotifier {
  EmptyRisk(super.ref);
  @override
  Future<void> loadProfile() async =>
      state = const AsyncData<RiskProfileMeResponse?>(null);
}

void main() {
  testWidgets(
      'dashboard shows cumulative totals and supporting data at mobile width',
      (tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(ProviderScope(overrides: [
      cumulativeReportProvider.overrideWith((ref) async => report()),
    ], child: const MaterialApp(home: DashboardScreen())));
    await tester.pumpAndSettle();
    expect(find.text('₹2,00,000'), findsOneWidget);
    expect(find.text('Tax analysis'), findsNothing);
    final spendingCard = find.ancestor(
        of: find.text('Total spending'), matching: find.byType(DashboardPanel));
    expect(find.descendant(of: spendingCard, matching: find.text('₹50,000')),
        findsOneWidget);
    expect(find.text('₹1,50,000'), findsOneWidget);
    expect(find.textContaining('Includes partial months'), findsOneWidget);
    expect(find.text('Statement coverage'), findsOneWidget);
    expect(
        find.textContaining('Sep 2026 to Oct 2026 · 2 months'), findsOneWidget);
    final expensesCard = find.ancestor(
        of: find.text('Expenses'), matching: find.byType(DashboardPanel));
    final chart = find.byType(ExpensesPieChart);
    Finder inExpenses(String label) =>
        find.descendant(of: expensesCard, matching: find.text(label));
    expect(inExpenses('₹50,000'), findsOneWidget);
    expect(tester.widget<ExpensesPieChart>(chart).categories, {
      'Food & Dining': 20000.0,
      'Rent': 20000.0,
      'Shopping': 8000.0,
      'Transport': 2000.0,
    });
    for (final label in ['Food & Dining', 'Rent', 'Shopping', 'Transport']) {
      expect(inExpenses(label), findsOneWidget);
    }
    expect(inExpenses('₹20,000'), findsNWidgets(2));
    expect(inExpenses('₹8,000'), findsOneWidget);
    expect(inExpenses('₹2,000'), findsOneWidget);

    final october = inExpenses('Oct');
    await tester.ensureVisible(find.text('Expenses'));
    await tester.pumpAndSettle();
    await tester.tap(october);
    await tester.pumpAndSettle();
    expect(inExpenses('Oct 2026'), findsOneWidget);
    expect(tester.widget<ExpensesPieChart>(chart).total, 20000);
    expect(tester.widget<ExpensesPieChart>(chart).categories['Food & Dining'],
        10000);
    await tester.tap(inExpenses('All'));
    await tester.pumpAndSettle();
    expect(inExpenses('₹50,000'), findsOneWidget);
    expect(tester.widget<ExpensesPieChart>(chart).total, 50000);
    expect(find.text('2 transactions need review'), findsOneWidget);
    expect(find.text('Risk Profile'), findsNothing);
    expect(find.text('Priority Alerts'), findsNothing);
    expect(find.text('Safe to Spend'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('dashboard handles income-only data and no pending reviews',
      (tester) async {
    await tester.pumpWidget(ProviderScope(overrides: [
      cumulativeReportProvider
          .overrideWith((ref) async => MonthlyReport.fromJson({
                'monthly': [
                  {'month': '2026-11', 'total_income': 1000}
                ],
                'transactions_needing_review': 0,
              })),
    ], child: const MaterialApp(home: DashboardScreen())));
    await tester.pumpAndSettle();
    expect(find.textContaining('Nov 2026 · 1 month'), findsOneWidget);
    expect(find.text('No spending categories to show yet.'), findsOneWidget);
    expect(find.text('No transactions need review.'), findsOneWidget);
    expect(find.text('Review transactions'), findsNothing);
    expect(find.textContaining('NaN'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('category transactions paginate without losing category filter',
      (tester) async {
    final pages = <int>[];
    await tester.pumpWidget(ProviderScope(
        overrides: [
          categoryTransactionsProvider.overrideWith((ref, page) async {
            expect(page.category, 'Food & Dining');
            pages.add(page.offset);
            return {
              'total': 51,
              'transactions': List.generate(
                  page.offset == 0 ? 50 : 1,
                  (i) => {
                        'description': 'Meal ${page.offset + i}',
                        'date': '2026-10-01',
                        'amount': 250,
                        'is_expense': page.offset == 0,
                      })
            };
          }),
        ],
        child: const MaterialApp(
            home: CategoryTransactionsScreen(category: 'Food & Dining'))));
    await tester.pumpAndSettle();
    expect(find.text('1–50 of 51'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Meal 50'), findsOneWidget);
    expect(find.text('+₹250'), findsOneWidget);
    expect(find.text('51–51 of 51'), findsOneWidget);
    expect(pages, [0, 50]);
  });

  testWidgets(
      'navigation has Investments and nests risk and categories under Profile',
      (tester) async {
    FlutterSecureStorage.setMockInitialValues({});
    final container = ProviderContainer(overrides: [
      authProvider.overrideWith((ref) => TestAuth()),
      cumulativeReportProvider.overrideWith((ref) async => report()),
      recommendationsProvider.overrideWith(
          (ref) async => PersonalizedRecommendationResponse.fromJson({})),
      profileProvider.overrideWith((ref) => ProfileNotifier((_) async => {})),
      riskProfileProvider.overrideWith((ref) => EmptyRisk(ref)),
      transactionCategoriesProvider.overrideWith((ref) async => {
            'categories': [
              {
                'category': 'Food & Dining',
                'count': 1,
                'debits': 250,
                'credits': 0
              },
            ]
          }),
      categoryTransactionsProvider.overrideWith((ref, page) async => {
            'total': 1,
            'transactions': [
              {
                'description': 'Synthetic lunch',
                'date': '2026-10-01',
                'amount': 250,
                'is_expense': true
              },
            ]
          }),
    ]);
    addTearDown(container.dispose);
    final router = container.read(routerProvider);
    await tester.pumpWidget(UncontrolledProviderScope(
        container: container, child: MaterialApp.router(routerConfig: router)));
    await tester.pumpAndSettle();
    expect(find.text('Investments'), findsOneWidget);
    expect(find.text('Risk Profile'), findsNothing);
    router.go('/investments');
    await tester.pumpAndSettle();
    expect(find.text('Explore stocks'), findsOneWidget);
    expect(find.byIcon(Icons.arrow_back), findsNothing);
    router.go('/profile');
    await tester.pumpAndSettle();
    expect(find.text('Risk profile'), findsOneWidget);
    await tester.ensureVisible(find.text('Transaction categories'));
    await tester.tap(find.text('Transaction categories'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Food & Dining'));
    await tester.tap(find.text('Food & Dining'));
    await tester.pumpAndSettle();
    expect(find.text('Synthetic lunch'), findsOneWidget);
    expect(
        router.namedLocation('categoryTransactions',
            pathParameters: {'category': 'Food & Dining'}),
        startsWith('/profile/categories/'));
    router.go('/risk-profile');
    await tester.pumpAndSettle();
    expect(router.routeInformationProvider.value.uri.path,
        '/profile/risk-profile');
    expect(find.text('Risk Profile'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

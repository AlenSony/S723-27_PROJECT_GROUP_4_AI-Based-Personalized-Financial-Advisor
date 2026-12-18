import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/dashboard/providers/dashboard_provider.dart';
import 'package:frontend/features/dashboard/screens/dashboard_screen.dart';
import 'package:frontend/features/dashboard/widgets/dashboard_cashflow_chart.dart';
import 'package:frontend/features/dashboard/widgets/expenses_pie_chart.dart';
import 'package:frontend/features/monthly_report/models/monthly_report_model.dart';

MonthlyReport sampleReport(
        {int count = 8, double income = 1000, double spending = 500}) =>
    MonthlyReport.fromJson({
      'monthly': [
        for (var i = count; i > 0; i--)
          {
            'month': '2026-${i.toString().padLeft(2, '0')}',
            'total_income': income,
            'total_expenditure': spending,
            'expenditure_by_category': {'Household spending': spending},
            'is_partial_month': i == count,
          }
      ],
    });

MonthlyReport multiYearReport() => MonthlyReport.fromJson({
      'monthly': [
        for (var i = 20; i >= 0; i--)
          {
            'month': DateTime(2025, 4 + i).toIso8601String().substring(0, 7),
            'total_income': 110000 + i,
            'total_expenditure': 71000 + i,
            'expenditure_by_category': {'Groceries': 71000 + i},
            'is_partial_month': i == 0 || i == 20,
          }
      ],
    });

void main() {
  testWidgets('chart starts with the latest months in chronological order',
      (tester) async {
    await tester.pumpWidget(MaterialApp(
        theme: AppTheme.light,
        home: Scaffold(
            body: DashboardCashflowChart(months: sampleReport().monthly))));
    await tester.pumpAndSettle();
    final chart = tester.widget<BarChart>(find.byType(BarChart));
    expect(chart.data.barGroups.length, 6);
    expect(chart.data.barGroups.first.barRods.map((r) => r.toY), [1000, 500]);
    expect(find.text('Mar 26'), findsOneWidget);
    expect(find.text('Aug 26*'), findsOneWidget);
    expect(find.text('Jan 26'), findsNothing);
    expect(find.text('Mar 2026 – Aug 2026'), findsOneWidget);
    expect(chart.data.maxY, greaterThan(1000));
    expect(tester.takeException(), isNull);
  });

  for (final width in [224.0, 700.0]) {
    testWidgets('both bars are reachable for all 21 months at width $width',
        (tester) async {
      final report = multiYearReport();
      await tester.pumpWidget(MaterialApp(
          home: Scaffold(
              body: SizedBox(
                  width: width,
                  child: DashboardCashflowChart(months: report.monthly)))));
      await tester.pumpAndSettle();
      expect(find.text('Dec 26*'), findsOneWidget);

      var remaining = report.monthly.length;
      while (remaining > 0) {
        final groups =
            tester.widget<BarChart>(find.byType(BarChart)).data.barGroups;
        expect(groups, isNotEmpty);
        for (final group in groups.reversed) {
          remaining--;
          expect(group.barRods.map((r) => r.toY),
              [110000 + remaining, 71000 + remaining]);
        }
        if (remaining > 0) {
          await tester.tap(find.byTooltip('Earlier months'));
          await tester.pumpAndSettle();
        }
      }
      expect(find.text('Apr 25*'), findsOneWidget);
      final earlier = find.byWidgetPredicate((widget) =>
          widget is IconButton && widget.tooltip == 'Earlier months');
      expect(tester.widget<IconButton>(earlier).onPressed, isNull);
      await tester.tap(find.byTooltip('Later months'));
      await tester.pumpAndSettle();
      expect(find.text('Jul 25'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('Expenses and cash flow select the right April across years',
      (tester) async {
    tester.view.physicalSize = const Size(1440, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final report = multiYearReport();
    await tester.pumpWidget(ProviderScope(
      overrides: [cumulativeReportProvider.overrideWith((ref) async => report)],
      child: MaterialApp(theme: AppTheme.light, home: const DashboardScreen()),
    ));
    await tester.pumpAndSettle();
    double spending() =>
        tester.widget<ExpensesPieChart>(find.byType(ExpensesPieChart)).total;
    final allSpending = spending();
    await tester.tap(find.text('Apr 25'));
    await tester.pumpAndSettle();
    expect(find.text('Apr 25*'), findsOneWidget);
    expect(find.text('Filtering: Apr 25'), findsOneWidget);
    expect(spending(), 71000);

    for (var i = 0; i < 2; i++) {
      await tester.tap(find.byTooltip('Later months'));
      await tester.pumpAndSettle();
    }
    expect(spending(), allSpending);
    await tester.tap(find.descendant(
        of: find.byType(DashboardCashflowChart),
        matching: find.text('Apr 26')));
    await tester.pumpAndSettle();
    expect(find.text('Filtering: Apr 26'), findsOneWidget);
    expect(spending(), 71012);
    expect(tester.takeException(), isNull);
  });

  testWidgets('zero totals keep a valid chart axis', (tester) async {
    await tester.pumpWidget(MaterialApp(
        home: Scaffold(
            body: DashboardCashflowChart(
                months:
                    sampleReport(count: 1, income: 0, spending: 0).monthly))));
    await tester.pumpAndSettle();
    final chart = tester.widget<BarChart>(find.byType(BarChart));
    expect(chart.data.maxY.isFinite, isTrue);
    expect(chart.data.maxY, greaterThan(0));
    expect(tester.takeException(), isNull);
  });

  for (final size in [
    const Size(320, 900),
    const Size(768, 1000),
    const Size(1440, 1000)
  ]) {
    testWidgets('dashboard reflows at ${size.width} with enlarged text',
        (tester) async {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(ProviderScope(
          overrides: [
            cumulativeReportProvider.overrideWith((ref) async => sampleReport())
          ],
          child: MaterialApp(
            theme: AppTheme.light,
            builder: (context, child) => MediaQuery(
                data: MediaQuery.of(context)
                    .copyWith(textScaler: const TextScaler.linear(1.5)),
                child: child!),
            home: const DashboardScreen(),
          )));
      await tester.pumpAndSettle();
      final expensesHeading = find.text('Expenses');
      await tester.ensureVisible(expensesHeading);
      await tester.pumpAndSettle();
      expect(expensesHeading.hitTestable(), findsOneWidget);
      expect(find.byType(ExpensesPieChart), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }
}

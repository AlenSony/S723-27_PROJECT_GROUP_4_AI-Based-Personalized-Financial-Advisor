import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/monthly_report/widgets/statement_months.dart';
import 'package:frontend/features/monthly_report/widgets/monthly_expense_chart.dart';
import 'package:frontend/features/statement_upload/providers/statement_upload_provider.dart';

void main() {
  testWidgets('card repayments appear separately from purchase spending',
      (tester) async {
    final result = StatementResult.fromJson({
      'monthly_report': {
        'monthly': [
          {
            'month': '2026-06',
            'total_income': 10000,
            'total_expenditure': 4500,
            'card_repayments': 1200,
            'net': 4300,
            'expenditure_by_category': {'Groceries': 4500},
          },
        ],
      },
    });
    await tester.pumpWidget(MaterialApp(home: StatementMonths(result: result)));
    expect(find.text('Card repayments'), findsOneWidget);
    expect(result.monthlyReport!.monthly.single.cardRepayments, 1200);
    final chart =
        tester.widget<MonthlyExpenseChart>(find.byType(MonthlyExpenseChart));
    expect(chart.total, 4500);
    expect(chart.expenses, {'Groceries': 4500.0});
  });

  testWidgets(
      'statement history switches months and opens scoped category rows',
      (tester) async {
    final result = StatementResult.fromJson({
      'monthly_report': {
        'monthly': [
          {'month': '2026-05', 'total_income': 5200, 'total_expenditure': 2300},
          {'month': '2026-06', 'total_income': 4300, 'total_expenditure': 1200},
        ],
      },
      'transactions': [
        {
          'date': '2026-05-15',
          'category': 'Rent',
          'description': 'May rent',
          'payee_name': 'Maple Apartments'
        },
        {'date': '2026-06-15', 'category': 'Rent', 'description': 'June rent'},
        {
          'date': '2026-05-02',
          'category': 'Salary',
          'description': 'May salary'
        },
      ],
    });
    await tester.pumpWidget(MaterialApp(home: StatementMonths(result: result)));
    expect(find.text('June 2026'), findsOneWidget);
    expect(find.text('Salary'), findsNothing);

    await tester.tap(find.byType(DropdownButtonFormField<String>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('May 2026').last);
    await tester.pumpAndSettle();
    expect(find.text('May 2026'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Rent'), 250,
        scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Rent'));
    await tester.pumpAndSettle();
    expect(find.text('May rent'), findsOneWidget);
    expect(find.text('Maple Apartments'), findsOneWidget);
    expect(find.text('June rent'), findsNothing);
    expect(find.text('May salary'), findsNothing);
  });

  testWidgets('expense chart follows month and uses reported expenses only',
      (tester) async {
    await tester.pumpWidget(
        MaterialApp(home: StatementMonths(result: activityFixture())));
    var chart =
        tester.widget<MonthlyExpenseChart>(find.byType(MonthlyExpenseChart));
    expect(chart.total, 1000);
    expect(chart.expenses, {'Groceries': 750.0, 'Transport': 250.0});
    expect(chart.expenses.containsKey('Transfer'), isFalse);
    expect(find.byTooltip('Next statement month'), findsOneWidget);
    expect(
        tester
            .widget<IconButton>(
                find.widgetWithIcon(IconButton, Icons.chevron_right_rounded))
            .onPressed,
        isNull);

    await tester.tap(find.byTooltip('Previous statement month'));
    await tester.pumpAndSettle();
    chart =
        tester.widget<MonthlyExpenseChart>(find.byType(MonthlyExpenseChart));
    expect(chart.expenses, {'Rent': 500.0});
    expect(chart.total, 500);
    await tester.scrollUntilVisible(find.text('Rent').first, 200,
        scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Rent').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Rent').first);
    await tester.pumpAndSettle();
    expect(find.text('May rent'), findsOneWidget);
    expect(find.text('June groceries'), findsNothing);
  });

  testWidgets('category search filters rows and clears when changing months',
      (tester) async {
    await tester.pumpWidget(
        MaterialApp(home: StatementMonths(result: activityFixture())));
    await tester.scrollUntilVisible(find.byType(TextField), 250,
        scrollable: find.byType(Scrollable).first);
    await tester.enterText(find.byType(TextField), 'missing');
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
        find.text('No matching categories. Try another search.'), 120,
        scrollable: find.byType(Scrollable).first);
    expect(find.text('No matching categories. Try another search.'),
        findsOneWidget);
    await tester.tap(find.byTooltip('Clear search'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'gROc');
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
        find.widgetWithText(ListTile, 'Groceries'), 120,
        scrollable: find.byType(Scrollable).first);
    expect(find.widgetWithText(ListTile, 'Groceries'), findsOneWidget);
    expect(find.widgetWithText(ListTile, 'Transfer'), findsNothing);
    await tester.scrollUntilVisible(
        find.byTooltip('Previous statement month'), -300,
        scrollable: find.byType(Scrollable).first);
    await tester.tap(find.byTooltip('Previous statement month'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.byType(TextField), 250,
        scrollable: find.byType(Scrollable).first);
    expect(tester.widget<TextField>(find.byType(TextField)).controller!.text,
        isEmpty);
  });

  for (final width in [360.0, 1280.0]) {
    testWidgets('activity fits width $width with enlarged text',
        (tester) async {
      tester.view.physicalSize = Size(width, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(MaterialApp(
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context)
              .copyWith(textScaler: const TextScaler.linear(1.5)),
          child: child!,
        ),
        home: StatementMonths(result: activityFixture()),
      ));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      await tester.scrollUntilVisible(find.byType(TextField), 200,
          scrollable: find.byType(Scrollable).first);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('empty and missing breakdowns are distinguished', (tester) async {
    for (final total in <double?>[0, 1200, null]) {
      await tester.pumpWidget(MaterialApp(
          home: Scaffold(
        body: MonthlyExpenseChart(expenses: const {}, total: total),
      )));
      expect(
          find.byKey(const ValueKey('monthly-expense-doughnut')), findsNothing);
      expect(
          find.text(total == 0
              ? 'No expenses recorded this month.'
              : 'Expense breakdown is unavailable for this month.'),
          findsOneWidget);
      expect(tester.takeException(), isNull);
    }
  });
}

StatementResult activityFixture() => StatementResult.fromJson({
      'monthly_report': {
        'monthly': [
          {
            'month': '2026-05',
            'total_income': 2000,
            'total_expenditure': 500,
            'net': 1500,
            'expenditure_by_category': {'Rent': 500}
          },
          {
            'month': '2026-06',
            'total_income': 3000,
            'total_expenditure': 1000,
            'net': 2000,
            'expenditure_by_category': {'Groceries': 750, 'Transport': 250}
          },
        ],
      },
      'transactions': [
        {
          'date': '2026-05-15',
          'category': 'Rent',
          'description': 'May rent',
          'amount': 500,
          'is_expense': true
        },
        {
          'date': '2026-06-15',
          'category': 'Groceries',
          'description': 'June groceries',
          'amount': 750,
          'is_expense': true
        },
        {
          'date': '2026-06-16',
          'category': 'Transport',
          'description': 'June transport',
          'amount': 250,
          'is_expense': true
        },
        {
          'date': '2026-06-18',
          'category': 'Transfer',
          'description': 'Internal transfer',
          'amount': 5000,
          'is_expense': true
        },
      ],
    });

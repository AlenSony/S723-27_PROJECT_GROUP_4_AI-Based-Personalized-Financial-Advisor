import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/dashboard/widgets/spending_breakdown.dart';

void main() {
  Future<void> showChart(
      WidgetTester tester, Map<String, double> categories, double total,
      {double width = 360, double scale = 1}) async {
    tester.view.physicalSize = Size(width, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(MaterialApp(
      theme: AppTheme.light,
      home: MediaQuery(
          data: MediaQueryData(textScaler: TextScaler.linear(scale)),
          child: Scaffold(
              body: SingleChildScrollView(
                  child: Padding(
            padding: const EdgeInsets.all(24),
            child: SpendingBreakdown(categories: categories, total: total),
          )))),
    ));
    await tester.pumpAndSettle();
  }

  testWidgets(
      'shares include uncategorized remainder and reject invalid amounts',
      (tester) async {
    await showChart(tester,
        {'Rent': 60, 'Food': 20, 'Invalid': double.nan, 'Refund': -10}, 100);
    expect(find.text('60.0%'), findsOneWidget);
    expect(find.text('20.0%'), findsNWidgets(2));
    expect(find.text('Uncategorized spending'), findsOneWidget);
    expect(find.text('Invalid'), findsNothing);
    final bars = tester.widgetList<LinearProgressIndicator>(
        find.byType(LinearProgressIndicator));
    expect(bars.map((bar) => bar.value).toList(), [0.6, 0.2, 0.2]);
    expect(tester.takeException(), isNull);
  });

  testWidgets('empty spending avoids invalid percentages', (tester) async {
    await showChart(tester, {}, 0);
    expect(find.text('No spending categories to show yet.'), findsOneWidget);
    expect(find.byType(LinearProgressIndicator), findsNothing);
  });

  testWidgets('inconsistent totals are explained with bounded bars',
      (tester) async {
    await showChart(tester, {'Rent': 80, 'Food': 80}, 100);
    expect(find.textContaining('Category totals exceed'), findsOneWidget);
    expect(find.text('50.0%'), findsNWidgets(2));
  });

  for (final width in [320.0, 768.0, 1440.0]) {
    testWidgets('chart fits width $width with enlarged text', (tester) async {
      await showChart(tester,
          {'A long household spending category': 9999999, 'Food': 1}, 10000000,
          width: width, scale: 2);
      expect(tester.takeException(), isNull);
    });
  }
}

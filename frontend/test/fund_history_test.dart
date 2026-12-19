import 'dart:convert';

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/investments/models/fund_history.dart';
import 'package:frontend/features/investments/providers/fund_history_provider.dart';
import 'package:frontend/features/investments/providers/fund_provider.dart';
import 'package:frontend/features/investments/screens/fund_history_screen.dart';
import 'package:frontend/features/investments/widgets/fund_history_chart.dart';
import 'package:frontend/features/investments/widgets/mutual_funds_view.dart';
import 'mutual_funds_test.dart' show example;

ResearchFund sample(int i) => ResearchFund.fromJson({
      'code': i,
      'category': 'Liquid',
      'risk': 'Moderate',
      'expense_pct': 0.15,
      'nav_date': '2026-12-10',
      'nav': 100,
      'name': 'Issuer$i Liquid Direct Plan Growth',
    });

FundHistory history(Map<String, dynamic> req) {
  final codes = List<int>.from(req['codes']);
  final n = req['months'] as int;
  final total = req['monthly_sip'] as int;
  final split = req['split'] as List?;
  Map<String, dynamic> result(int amount) => {
        'values': [for (var i = 0; i <= n; i++) i * amount],
        'value': n * amount,
        'invested': n * amount,
        'gain': 0,
        'xirr': 0,
      };
  return FundHistory.fromJson({
    'dates': [
      for (int i = 0; i <= n; i++)
        DateTime(2026, 12 - n + i, 0).toIso8601String()
    ],
    'buy_dates': [
      for (int i = 1; i <= n; i++)
        DateTime(2026, 11 - n + i, 1).toIso8601String()
    ],
    'invested': [for (int i = 0; i <= n; i++) i * total],
    'funds': [
      for (final (j, c) in codes.indexed)
        {
          'code': c,
          ...result(split?[j] ?? total),
          'purchases': [
            for (var i = 0; i < n; i++)
              {'nav': 100, 'amount': split?[j] ?? total, 'units': 50 * (i + 1)}
          ],
          'navs': List.filled(n + 1, 100),
          'returns': List.filled(n + 1, 0),
        }
    ],
    if (split != null) 'portfolio': result(total),
  });
}

Future<List<Map<String, dynamic>>> openScreen(
    WidgetTester tester, Widget screen,
    {double width = 1200, double scale = 1}) async {
  tester.view.physicalSize = Size(width, 1050);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  final calls = <Map<String, dynamic>>[];
  await tester.pumpWidget(ProviderScope(
      overrides: [
        fundPortfolioProvider.overrideWith((ref) async => example()),
        fundCatalogueProvider.overrideWith(
            (ref) async => [...List.generate(6, sample), sample(119110)]),
        historyProvider.overrideWith((ref, body) async {
          final req = jsonDecode(body) as Map<String, dynamic>;
          calls.add(req);
          return history(req);
        }),
      ],
      child: MaterialApp(
        builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: TextScaler.linear(scale)),
            child: child!),
        home: screen,
      )));
  await tester.pumpAndSettle();
  return calls;
}

Future<void> tap(WidgetTester tester, String label) async {
  final finder = find.text(label).first;
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('shortlist opens both a split replay and independent comparisons',
      (tester) async {
    final calls = await openScreen(
        tester, Scaffold(body: MutualFundsView(onPlan: () {})));
    await tap(tester, 'Backtest my mix');
    expect(calls.last['codes'], [119110]);
    expect(calls.last['split'], [5000]);
    expect(find.text('Backtest SIP mix'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tap(tester, 'Compare funds');
    expect(calls.last['codes'], [119110]);
    expect(calls.last.containsKey('split'), isFalse);
    expect(find.text('Cumulative return'), findsOneWidget);
  });

  testWidgets(
      'search and compare funds, switch period, inspect NAV and returns',
      (tester) async {
    final calls = await openScreen(tester, const FundHistoryScreen());
    expect(calls, isEmpty);
    await tap(tester, 'Choose funds');
    await tester.enterText(find.byType(TextField), 'issuer0');
    await tester.pumpAndSettle();
    expect(find.byType(CheckboxListTile), findsOneWidget);
    await tap(tester, 'Issuer0 Liquid Direct Plan Growth');
    await tester.enterText(find.byType(TextField), 'issuer1');
    await tester.pumpAndSettle();
    await tap(tester, 'Issuer1 Liquid Direct Plan Growth');
    await tap(tester, 'Apply');
    expect(calls.last['codes'], [0, 1]);
    expect(find.text('Cumulative return'), findsOneWidget);
    await tap(tester, '5Y');
    expect(calls.last['months'], 60);
    await tap(tester, 'NAV');
    expect(find.text('Month-end NAV'), findsOneWidget);
    final bars =
        tester.widget<LineChart>(find.byType(LineChart)).data.lineBarsData;
    expect(bars.length, 2);
    expect(bars.first.spots.last.y, 100);
    expect(bars.first.spots.length, 61);
    tester.widget<Slider>(find.byType(Slider)).onChanged!(1);
    await tester.pumpAndSettle();
    expect(find.text('31 Dec 2021'), findsOneWidget);
    expect(find.text('Side by side'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('independent SIP reruns only after valid inputs', (tester) async {
    final calls =
        await openScreen(tester, const FundHistoryScreen(codes: [0, 1]));
    await tap(tester, 'SIP backtest');
    await tester.enterText(find.byType(TextFormField).first, '0');
    await tap(tester, 'Run backtest');
    expect(find.text('Enter ₹1 to ₹10 crore'), findsOneWidget);
    expect(find.byType(FundHistoryChart), findsNothing);
    await tester.enterText(find.byType(TextFormField).first, '4000');
    await tester.enterText(find.byType(TextFormField).last, '10');
    await tap(tester, 'Run backtest');
    expect(calls.last['monthly_sip'], 4000);
    expect(calls.last['annual_step_pct'], 10);
    expect(calls.last.containsKey('split'), isFalse);
    expect(
        tester
            .widget<LineChart>(find.byType(LineChart))
            .data
            .lineBarsData
            .length,
        3);
    expect(tester.takeException(), isNull);
  });

  for (final width in [360.0, 1200.0]) {
    testWidgets('one combined portfolio and contribution line at $width',
        (tester) async {
      final calls = await openScreen(
          tester,
          const FundHistoryScreen(
              codes: [0, 1, 2, 3],
              split: [2000, 1500, 1000, 500],
              sip: 5000,
              startWithSip: true),
          width: width,
          scale: width < 450 ? 1.35 : 1);
      expect(calls.single['split'], [2000, 1500, 1000, 500]);
      await tester.scrollUntilVisible(find.byType(LineChart), 250,
          scrollable: find.byType(Scrollable).first);
      await tester.pumpAndSettle();
      final bars =
          tester.widget<LineChart>(find.byType(LineChart)).data.lineBarsData;
      expect(bars.length, 2);
      expect(bars.last.spots.last.y, 180000);
      expect(find.textContaining('Purchase on'), findsOneWidget);
      expect(find.textContaining('units held'), findsNWidgets(4));
      await tester.scrollUntilVisible(find.byType(DataTable), 250,
          scrollable: find.byType(Scrollable).first);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });
  }
}

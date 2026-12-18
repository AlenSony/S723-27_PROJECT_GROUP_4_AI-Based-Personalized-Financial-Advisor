import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/core/providers/financial_data_provider.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/tax/tax_screen.dart';

class _FakeTax implements ApiClient {
  final requests = <Map<String, dynamic>>[];
  Future<Map<String, dynamic>> Function(int)? preview;
  Map<String, dynamic> sample(int year) => {
        'months': year == 2025 ? 12 : 9,
        'salary': year == 2025 ? 1320000 : 990000,
        'interest': 12000.25,
        'bank_interest': 6000.25,
        'deposit_interest': 6000,
        'other_income': 0,
        'business_receipts': 0,
      };
  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    final p = data!;
    if (path == '/tax/statement-income') {
      if (preview != null) return preview!(p['year']);
      return sample(p['year']);
    }
    expect(path, '/tax/analysis');
    requests.add(p);
    final choice = p['overrides']['credit'] ?? 'Review';
    return {
      'statement_income': {
        ...sample(p['year']),
        if (choice == 'Exempt gift') 'salary': 980000
      },
      'totals': {
        'count': 1,
        'months': 1,
        'credits': 1000,
        'debits': 0,
        'spending': 0,
        'business': 0,
        'excluded': 0,
        'income': 0,
        'recurring': 0,
        'flagged': 1
      },
      'comparison': p['ordinary_resident']
          ? {
              'lower': 'New',
              'savings': 5000,
              'new': {'payable': 0},
              'old': {'payable': 5000}
            }
          : null,
      'tax_lines': {'payable': 'Net payable'},
      'inputs': {'salary': 1300000},
      'input_sources': {'salary': 'Entered'},
      'blockers': ['Verify residency'],
      'notes': ['Check AIS'],
      'methods': {
        'UPI': {'credits': 1000, 'debits': 0, 'count': 1}
      },
      'monthly': {
        '2026-06': {
          'income': 0,
          'spending': 0,
          'count': 1,
          'business': 0,
          'credits': 1000,
          'debits': 0
        }
      },
      'receipts': {
        'Review': choice == 'Review' ? 1000 : 0,
        'Exempt gift': choice == 'Exempt gift' ? 1000 : 0
      },
      'transactions': [
        {
          'id': 'credit',
          'date': '2026-06-05',
          'name': 'Test Payee',
          'description': 'UPI-IN',
          'amount': 1000,
          'method': 'UPI',
          'kind': choice,
          'category': 'Transfer',
          'debit': false,
          'reasons': ['Check source'],
          'recurring': false
        }
      ],
    };
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  String field(WidgetTester tester, String name) =>
      tester.widget<TextFormField>(find.byKey(ValueKey(name))).controller!.text;
  Future<void> open(WidgetTester tester, _FakeTax api) async {
    await tester.pumpWidget(ProviderScope(overrides: [
      apiClientProvider.overrideWithValue(api),
      authSessionTokenProvider.overrideWithValue('session')
    ], child: const MaterialApp(home: TaxScreen())));
    await tester.pump();
  }

  testWidgets('preview refresh respects edits, zero and reset', (tester) async {
    final api = _FakeTax();
    await open(tester, api);
    await tester.pumpAndSettle();
    expect(field(tester, 'salary'), '990000');
    expect(field(tester, 'interest'), '12000.25');
    expect(field(tester, 'other_income'), '');
    await tester.enterText(find.byKey(const ValueKey('interest')), '0');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pumpAndSettle();
    api.preview = (year) async => {...api.sample(year), 'salary': 1100000};
    ProviderScope.containerOf(tester.element(find.byType(TaxScreen)),
            listen: false)
        .read(financialDataRevisionProvider.notifier)
        .state++;
    await tester.pumpAndSettle();
    expect(field(tester, 'salary'), '1100000');
    expect(field(tester, 'interest'), '0');
    final restore = find
        .byTooltip('Restore statement amount for Bank and deposit interest');
    await tester.ensureVisible(restore);
    await tester.pumpAndSettle();
    await tester.tap(restore);
    await tester.pumpAndSettle();
    expect(field(tester, 'interest'), '12000.25');
  });

  testWidgets('a slow preview cannot replace a newer year', (tester) async {
    final first = Completer<Map<String, dynamic>>();
    final api = _FakeTax();
    api.preview =
        (year) => year == 2026 ? first.future : Future.value(api.sample(year));
    await open(tester, api);
    final year = find.byType(DropdownButtonFormField<int>);
    await tester.ensureVisible(year);
    await tester.tap(year);
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pump(const Duration(milliseconds: 400));
    await tester.tap(find.textContaining('FY 2025').last);
    await tester.pumpAndSettle();
    expect(field(tester, 'salary'), '1320000');
    first.complete(api.sample(2026));
    await tester.pumpAndSettle();
    expect(field(tester, 'salary'), '1320000');
  });

  testWidgets('failed preview can retry without replacing a manual amount',
      (tester) async {
    final api = _FakeTax()..preview = (_) => Future.error(Exception('offline'));
    await open(tester, api);
    await tester.pumpAndSettle();
    expect(find.text('Retry'), findsOneWidget);
    await tester.enterText(find.byKey(const ValueKey('salary')), '1250000');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pumpAndSettle();
    api.preview = null;
    await tester.ensureVisible(find.text('Retry'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(field(tester, 'salary'), '1250000');
    expect(field(tester, 'interest'), '12000.25');
  });

  testWidgets(
      'year, report scope, credit adjustment and regime inputs on a phone',
      (tester) async {
    tester.view.physicalSize = const Size(360, 760);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final api = _FakeTax();
    await tester.pumpWidget(ProviderScope(overrides: [
      apiClientProvider.overrideWithValue(api),
      authSessionTokenProvider.overrideWithValue('session')
    ], child: const MaterialApp(home: TaxScreen())));
    Future<void> tap(Finder f) async {
      await tester.ensureVisible(f);
      await tester.pumpAndSettle();
      await tester.tap(f);
      await tester.pumpAndSettle();
    }

    await tap(find.byType(DropdownButtonFormField<String>).first);
    await tester.tap(find.text('Salaried').last);
    await tester.pumpAndSettle();
    await tap(find.text('Analyse statements'));
    expect(api.requests.single['year'], 2026);
    expect(api.requests.single['ordinary_resident'], false);
    expect(api.requests.single.containsKey('salary'), false);
    expect(api.requests.single.containsKey('interest'), false);
    expect(find.text('Verify residency'), findsOneWidget);
    await tap(find.text('Review transactions'));
    await tap(find.text('Test Payee'));
    await tap(find.text('Exempt gift').last);
    await tap(find.text('Update report'));
    expect(api.requests.last['overrides'], {'credit': 'Exempt gift'});
    await tap(find.text('Edit inputs'));
    expect(field(tester, 'salary'), '980000');
    await tap(find.byType(Checkbox));
    await tester.enterText(find.byKey(const ValueKey('salary')), '1300000');
    await tester.enterText(find.byKey(const ValueKey('interest')), '0');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pumpAndSettle();
    await tap(find.text('Compare regimes'));
    expect(api.requests.last['salary'], '1300000');
    expect(api.requests.last['interest'], '0');
    expect(find.textContaining('New regime is lower'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

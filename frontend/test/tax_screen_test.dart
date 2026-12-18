import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/tax/tax_screen.dart';

class _FakeTax implements ApiClient {
  final requests = <Map<String, dynamic>>[];
  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    expect(path, '/tax/analysis');
    final p = data!;
    requests.add(p);
    final choice = p['overrides']['credit'] ?? 'Review';
    return {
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
    expect(find.text('Verify residency'), findsOneWidget);
    await tap(find.text('Review transactions'));
    await tap(find.text('Test Payee'));
    await tap(find.text('Exempt gift').last);
    await tap(find.text('Update report'));
    expect(api.requests.last['overrides'], {'credit': 'Exempt gift'});
    await tap(find.text('Edit inputs'));
    await tap(find.byType(Checkbox));
    await tap(find.text('Annual income, deductions and TDS'));
    await tester.enterText(find.byKey(const ValueKey('salary')), '1300000');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pumpAndSettle();
    await tap(find.text('Compare regimes'));
    expect(api.requests.last['salary'], '1300000');
    expect(find.textContaining('New regime is lower'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

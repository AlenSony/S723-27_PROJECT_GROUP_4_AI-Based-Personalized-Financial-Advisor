import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/routes/app_router.dart';
import 'dashboard_reorganization_test.dart' show TestAuth;

class _StatementApi extends Fake implements ApiClient {
  bool corrected = false;
  Map<String, dynamic> get calculation => {
        'months': ['2026-09', '2026-10', '2026-11'],
        'income': 75000,
        'existing_emi': corrected ? 3000 : 4500,
        'fixed_obligations': corrected ? 3000 : 4500,
        'essential_expense': 20000,
        'target_foir': .4,
        'additional_capacity': corrected ? 27000 : 25500,
        'recorded_credits': 75000,
        'recorded_debits': 34500,
        'spending_debits': corrected ? 23000 : 24500,
        'own_transfer_debits': corrected ? 11500 : 10000,
        'own_transfer_credits': 0,
      };

  @override
  Future<Map<String, dynamic>> get(String path) async {
    final uri = Uri.parse(path);
    switch (uri.path) {
      case '/loan-recommendation/capacity':
        return {
          'calculation': calculation,
          'scenarios': [
            {
              'tenure_months': 36,
              'max_safe_emi': calculation['additional_capacity'],
              'annual_interest_rate': 10
            }
          ]
        };
      case '/loan-recommendation/catalogue':
        return {'verdict': 'catalogue', 'schemes': []};
      case '/transactions':
        expect(uri.queryParameters['month'], '2026-11');
        expect(uri.queryParameters['loan_evidence'], 'true');
        return {
          'total': 1,
          'categories': ['Loan/EMI', 'Own Account Transfer'],
          'transactions': [
            {
              'transaction_id': 'entry',
              'description': 'Bank debit',
              'date': '2026-11-05',
              'amount': 4500,
              'is_expense': true,
              'imported_category': 'Loan/EMI',
              'category': corrected ? 'Own Account Transfer' : 'Loan/EMI',
              'manual_category': corrected ? 'Own Account Transfer' : null,
              'loan_role': corrected
                  ? 'Between your own accounts'
                  : 'Existing EMI and recorded debit'
            }
          ]
        };
      default:
        throw StateError(path);
    }
  }

  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    if (path == '/transactions/categorize/correct') {
      expect(data, {
        'transaction_id': 'entry',
        'corrected_category': 'Own Account Transfer'
      });
      corrected = true;
      return {'status': 'recorded'};
    }
    expect(path, '/loan-recommendation/assess');
    expect(data, {
      'loan_amount': 200000,
      'annual_interest_rate': 10,
      'tenure_months': 36
    });
    return {
      'emi': 6453.44,
      'verdict': 'recommended',
      'calculation': calculation,
      'evidence': {
        'total_monthly_emi': corrected ? 9453.44 : 10953.44,
        'remaining_additional_capacity': corrected ? 20546.56 : 19046.56,
        'cash_after_recorded_outflows_and_emi': 34046.56,
      }
    };
  }
}

void main() {
  testWidgets(
      'review the statement behind an assessment and return to recalculated loan figures',
      (tester) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(390, 844);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.view.resetPhysicalSize);
    FlutterSecureStorage.setMockInitialValues({});
    final container = ProviderContainer(overrides: [
      authProvider.overrideWith((ref) => TestAuth()),
      apiClientProvider.overrideWithValue(_StatementApi()),
    ]);
    addTearDown(container.dispose);
    final router = container.read(routerProvider)..go('/loans');
    await tester.pumpWidget(UncontrolledProviderScope(
        container: container, child: MaterialApp.router(routerConfig: router)));
    await tester.pumpAndSettle();
    Future<void> tap(Finder target) async {
      await tester.ensureVisible(target);
      await tester.tap(target);
      await tester.pumpAndSettle();
    }

    await tap(find.text('How was this calculated?'));
    expect(find.textContaining('40.0% × ₹75,000 − ₹4,500'), findsOneWidget);
    await tap(find.text('Assess a Specific Loan'));
    final fields = find.byType(TextFormField);
    await tester.enterText(fields.at(0), '200000');
    await tester.enterText(fields.at(1), '10');
    await tester.enterText(fields.at(2), '36');
    await tester.pumpAndSettle();
    await tap(find.text('Assess Affordability'));
    for (final amount in ['₹10,953', '₹19,047', '₹34,047']) {
      expect(find.text(amount), findsOneWidget);
    }
    await tap(find.text('How was this calculated?'));
    await tap(find.text('November 2026'));
    await tap(find.byTooltip('Correct category'));
    await tap(find.text('Own Account Transfer'));
    expect(find.textContaining('Imported as Loan/EMI'), findsOneWidget);
    await tap(find.byTooltip('Back'));
    for (final amount in ['₹9,453', '₹20,547', '₹34,047']) {
      expect(find.text(amount), findsOneWidget);
    }
    await tap(find.byTooltip('Back'));
    expect(find.textContaining('₹27,000', findRichText: true), findsWidgets);
  });
}

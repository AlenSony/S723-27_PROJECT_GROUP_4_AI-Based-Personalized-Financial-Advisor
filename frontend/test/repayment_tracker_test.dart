import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/core/network/api_exceptions.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/payment_review_screen.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/repayment_screens.dart';
import 'dashboard_reorganization_test.dart' show TestAuth;

class _Api extends Fake implements ApiClient {
  ApiException? failure;
  bool empty = false;
  bool partial = false;
  Map<String, dynamic>? decision;
  @override
  Future<List<Map<String, dynamic>>> getList(String path) async {
    if (failure != null) throw failure!;
    if (empty) return [];
    if (path == '/loans?include_progress=true') {
      return [
        for (final id in ['8842', '3317'])
          {
            'loan_id': id,
            'bank_name': 'Same Bank',
            'nickname': 'Car',
            'loan_reference': 'LN$id',
            'tenure_months': 3,
            'emi_amount': 5250,
            'progress': {
              'months_paid': 0,
              'next_due_date': '2026-09-05',
              'remaining_principal': null
            }
          }
      ];
    }
    if (path.endsWith('/schedule')) {
      return [
        {
          'payment_id': 'p2',
          'due_date': '2026-09-05',
          'emi_amount': 5250,
          'paid_amount': partial ? 250.25 : 0,
          'remaining_amount': partial ? 4999.75 : 5250,
          'payment_status': partial ? 'partially_paid' : 'unpaid',
          if (partial) ...{
            'last_payment_date': '2026-09-06',
            'statement_coverage_end': '2026-09-07',
            'allocations': [
              {
                'kind': 'payment',
                'amount': 250.25,
                'transaction_id': 'v2:abc',
                'reason': 'Original allocation reason',
              }
            ],
          }
        }
      ];
    }
    expect(path, '/loans/matches?status=all');
    if (decision != null) return [];
    return [
      {
        'transaction_id': 'v2:abc',
        'status': partial ? 'confirmed' : 'review',
        'reason': 'No lender found',
        'transaction': {
          'date': '2026-09-06',
          'raw_narration': 'NACH DEBIT',
          'amount': 5250,
          'is_expense': true
        },
        'candidates': [
          {
            'loan_id': '8842',
            'bank_name': 'Same Bank',
            'payment_id': 'p1',
            'due_date': '2026-09-05',
            'remaining_amount': 5250
          }
        ]
      }
    ];
  }

  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    expect(path, '/loans/matches/v2%3Aabc');
    if (failure != null) throw failure!;
    decision = data;
    return {};
  }
}

void main() {
  Future<_Api> render(WidgetTester tester, Widget screen,
      {ApiException? failure, bool partial = false}) async {
    FlutterSecureStorage.setMockInitialValues({});
    final api = _Api()
      ..failure = failure
      ..partial = partial;
    tester.view.physicalSize = const Size(375, 840);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(ProviderScope(overrides: [
      apiClientProvider.overrideWithValue(api),
      authProvider.overrideWith((ref) => TestAuth()),
    ], child: MaterialApp(home: screen)));
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    await tester.pumpAndSettle();
    return api;
  }

  testWidgets('unknown principal stays hidden and references are masked',
      (tester) async {
    await render(tester, const MyLoansScreen());
    expect(find.textContaining('•••• 8842'), findsOneWidget);
    expect(find.textContaining('LN8842'), findsNothing);
    expect(find.text('Outstanding principal'), findsNothing);
  });

  testWidgets('empty state after retry and expired session', (tester) async {
    final api = await render(tester, const MyLoansScreen(),
        failure: const NetworkException());
    api.failure = null;
    api.empty = true;
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text('No loans yet'), findsOneWidget);
    api.failure = const ServerException('Expired', statusCode: 401);
    await tester.tap(find.byTooltip('Refresh'));
    await tester.pumpAndSettle();
    expect(find.text('Sign in again'), findsOneWidget);
  });

  testWidgets('partial instalment opens the original allocation explanation',
      (tester) async {
    final api = await render(
        tester, const RepaymentScheduleScreen(loanId: '3317'),
        partial: true);
    expect(find.text('Partially paid'), findsOneWidget);
    expect(find.text('₹5,250'), findsOneWidget);
    expect(find.text('₹250.25'), findsOneWidget);
    expect(find.text('₹4,999.75'), findsOneWidget);
    expect(find.text('6 Sep 2026'), findsNWidgets(2));
    expect(find.text('Statement coverage through 7 Sep 2026'), findsOneWidget);
    final entry = find.text('Payment · ₹250.25');
    await tester.ensureVisible(entry);
    await tester.tap(entry);
    await tester.pumpAndSettle();
    expect(find.text('NACH DEBIT'), findsOneWidget);
    expect(find.text('Original allocation reason'), findsOneWidget);
    await tester.tap(find.byTooltip('Close'));
    await tester.pumpAndSettle();
    api.empty = true;
    await tester.tap(find.byTooltip('Refresh'));
    await tester.pumpAndSettle();
    expect(find.text('No instalments'), findsOneWidget);
  });

  testWidgets('expired session during a decision leaves the item unresolved',
      (tester) async {
    final api = await render(tester, const PaymentReviewScreen());
    api.failure = const ServerException('Expired', statusCode: 401);
    await tester.ensureVisible(find.text('Confirm match'));
    await tester.tap(find.text('Confirm match'));
    await tester.pumpAndSettle();
    expect(find.text('Sign in again'), findsOneWidget);
    expect(find.text('NACH DEBIT'), findsOneWidget);
    expect(api.decision, isNull);
  });

  for (final action in ['confirm', 'reject', 'allocate']) {
    testWidgets('review debit and $action', (tester) async {
      final api = await render(tester, const PaymentReviewScreen());
      expect(find.text('NACH DEBIT'), findsOneWidget);
      expect(find.text('No lender found'), findsOneWidget);
      Future<void> tap(Finder target) async {
        await tester.ensureVisible(target);
        await tester.tap(target);
        await tester.pumpAndSettle();
      }

      if (action == 'allocate') {
        await tap(find.text('Correct match'));
        await tap(find.byType(DropdownButton<String>).first);
        await tap(find.textContaining('3317').last);
        await tap(find.byType(DropdownButton<String>).last);
        await tap(find.textContaining('5 Sep 2026 ·').last);
        await tap(find.text('Save correction'));
        expect(api.decision?['loan_id'], '3317');
        expect(api.decision?['payment_id'], 'p2');
      } else {
        await tap(find.text(action == 'reject' ? 'Reject' : 'Confirm match'));
      }
      expect(api.decision?['action'], action);
      expect(find.text('All caught up'), findsOneWidget);
    });
  }
}

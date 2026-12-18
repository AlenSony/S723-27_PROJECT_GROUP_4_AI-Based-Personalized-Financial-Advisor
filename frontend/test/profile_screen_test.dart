import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/monthly_report/models/monthly_report_model.dart';
import 'package:frontend/features/profile/providers/category_transactions_provider.dart';
import 'package:frontend/features/profile/providers/profile_provider.dart';
import 'package:frontend/features/profile/screens/combined_monthly_history_screen.dart';
import 'package:frontend/features/profile/screens/profile_screen.dart';

class SignedInAuth extends AuthNotifier {
  SignedInAuth() : super(ApiClient.instance) {
    state = const AuthAuthenticated(
        user: {'name': 'Test User', 'email': 'test@example.com'},
        token: 'test');
  }
}

void main() {
  testWidgets('upload history opens the combined month and category drill-down',
      (tester) async {
    FlutterSecureStorage.setMockInitialValues({});
    await tester.pumpWidget(ProviderScope(
      overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        profileProvider.overrideWith((ref) => ProfileNotifier((_) async => {})),
        combinedHistoryProvider
            .overrideWith((ref) async => MonthlyReport.fromJson({
                  'monthly': [
                    {
                      'month': '2026-09',
                      'total_income': 500,
                      'total_expenditure': 200
                    },
                    {
                      'month': '2026-10',
                      'total_income': 400,
                      'total_expenditure': 100
                    },
                  ],
                })),
        monthlyCategoriesProvider.overrideWith((ref, month) async => {
              'categories': [
                {'category': 'Food', 'count': 1}
              ],
            }),
        categoryTransactionsProvider.overrideWith((ref, page) async => {
              'total': 1,
              'transactions': [
                {
                  'description': '${page.category} in ${page.month}',
                  'amount': 42
                }
              ],
            }),
      ],
      child: const MaterialApp(home: ProfileScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Tax analysis'), findsOneWidget);
    final open = find.text('View all statements by month');
    await tester.ensureVisible(open);
    await tester.tap(open);
    await tester.pumpAndSettle();
    expect(find.text('October 2026'), findsOneWidget);
    expect(find.text('Income'), findsOneWidget);
    expect(find.text('Expenses'), findsOneWidget);
    await tester.tap(find.byType(DropdownButtonFormField<String>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('September 2026').last);
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Food'));
    await tester.tap(find.text('Food'));
    await tester.pumpAndSettle();
    expect(find.text('Food in 2026-09'), findsOneWidget);
  });

  testWidgets(
      'summary error remains visible with upload history and can be retried',
      (tester) async {
    FlutterSecureStorage.setMockInitialValues({});
    var summaryRequests = 0;
    final profile = ProfileNotifier((path) async {
      if (path.startsWith('/statements/history')) {
        return {
          'items': [
            {
              'job_id': 'upload',
              'filename': 'statement.csv',
              'status': 'done',
              'created_at': '2026-04-30T00:00:00Z'
            },
          ]
        };
      }
      summaryRequests++;
      throw StateError('Summary unavailable');
    });
    await profile.refresh();

    await tester.pumpWidget(ProviderScope(
      overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        profileProvider.overrideWith((ref) => profile),
      ],
      child: const MaterialApp(home: ProfileScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.textContaining('Summary unavailable'), findsOneWidget);
    expect(profile.state.history, hasLength(1));
    expect(find.text('No financial summary yet'), findsNothing);
    await tester.ensureVisible(find.text('Retry summary'));
    await tester.tap(find.text('Retry summary'));
    await tester.pumpAndSettle();
    expect(summaryRequests, 2);
    expect(find.textContaining('Summary unavailable'), findsOneWidget);
  });
}

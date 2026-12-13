import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/core/providers/financial_data_provider.dart';
import 'package:frontend/core/storage/secure_storage.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/dashboard/providers/dashboard_provider.dart';
import 'package:frontend/features/financial_summary/providers/financial_summary_provider.dart';
import 'package:frontend/features/profile/providers/profile_provider.dart';
import 'package:frontend/features/profile/screens/transaction_review_screen.dart';
import 'package:frontend/features/statement_upload/providers/statement_upload_provider.dart';
import 'package:frontend/routes/app_router.dart';

class FakeApiClient implements ApiClient {
  final calls = <String>[];
  String email = '';
  Completer<Map<String, dynamic>>? pendingResult;
  bool reviewScenario = false;
  bool correctedCredit = false;

  @override
  Future<Map<String, dynamic>> get(String path) async {
    calls.add(path);
    if (reviewScenario && path.startsWith('/transactions/review')) {
      return {
        'total': correctedCredit ? 0 : 1,
        'categories': ['Transfer', 'Salary/Income'],
        'transactions': [
          if (!correctedCredit)
            {
              'transaction_id': 'credit',
              'description': 'Pending credit',
              'is_expense': false,
              'category': 'Transfer',
              'amount': 900,
            },
        ],
      };
    }
    if (reviewScenario &&
        (path == '/statements/summary' ||
            path == '/auth/me/financial-overview')) {
      return {
        'monthly': [
          {
            'month': '2026-10',
            'total_income': correctedCredit ? 900 : 0,
            'net': 125
          },
        ],
      };
    }
    if (path.contains('/status/')) return {'status': 'done'};
    if (path.contains('/result/')) {
      return pendingResult?.future ?? Future.value(<String, dynamic>{});
    }
    return {};
  }

  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    calls.add(path);
    if (reviewScenario && path == '/transactions/categorize/correct-batch') {
      expect(data?['changes'], [
        {'transaction_id': 'credit', 'corrected_category': 'Salary/Income'},
      ]);
      correctedCredit = true;
      return {'status': 'recorded', 'count': 1};
    }
    if (path == '/auth/login') {
      email = data!['email'] as String;
      return {
        'access_token': 'token-$email',
        'user': {'id': email, 'email': email, 'name': 'Test'},
      };
    }
    return {};
  }

  @override
  Future<Map<String, dynamic>> postMultipart(String path, MultipartFile file,
      {Map<String, String?> fields = const {},
      String fileFieldName = 'file'}) async {
    calls.add(path);
    return {'job_id': 'upload-1'};
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late FakeApiClient api;
  late ProviderContainer container;

  setUp(() {
    FlutterSecureStorage.setMockInitialValues({});
    api = FakeApiClient();
    container = ProviderContainer(overrides: [
      apiClientProvider.overrideWithValue(api),
    ]);
  });

  tearDown(() => container.dispose());

  Future<void> login([String email = 'one@example.com']) =>
      container.read(authProvider.notifier).login(email, 'password123');

  testWidgets(
      'saving review refreshes overall and monthly totals before leaving',
      (tester) async {
    api.reviewScenario = true;
    await login();
    container.listen(cumulativeReportProvider, (_, __) {});
    container.listen(monthlySummariesProvider, (_, __) {});
    expect(
        (await container.read(cumulativeReportProvider.future))
            .monthly
            .single
            .totalIncome,
        0);
    expect(
        (await container.read(monthlySummariesProvider.future))
            .single
            .totalIncome,
        0);
    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: const MaterialApp(home: TransactionReviewScreen()),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('review-credit')));
    await tester.pumpAndSettle();
    final picker = find.byKey(const ValueKey('category-credit'));
    await tester.ensureVisible(picker);
    await tester.pumpAndSettle();
    await tester.tap(picker);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Salary/Income').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save changes (1)'));
    await tester.pumpAndSettle();
    expect(find.byType(TransactionReviewScreen), findsOneWidget);
    expect(
        (await container.read(cumulativeReportProvider.future))
            .monthly
            .single
            .totalIncome,
        900);
    final monthly =
        (await container.read(monthlySummariesProvider.future)).single;
    expect(monthly.totalIncome, 900);
    expect(monthly.netExpense, 125);
  });

  test('cumulative dashboard reloads on session and financial changes',
      () async {
    final subscription = container.listen(cumulativeReportProvider, (_, __) {});
    addTearDown(subscription.close);
    await container.read(cumulativeReportProvider.future);
    expect(api.calls, isEmpty);
    await login();
    await container.read(cumulativeReportProvider.future);
    expect(
        api.calls.where((path) => path == '/statements/summary'), hasLength(1));
    container.read(financialDataRevisionProvider.notifier).state++;
    await container.read(cumulativeReportProvider.future);
    expect(
        api.calls.where((path) => path == '/statements/summary'), hasLength(2));
    await container.read(authProvider.notifier).logout();
    expect((await container.read(cumulativeReportProvider.future)).monthly,
        isEmpty);
    await login('two@example.com');
    await container.read(cumulativeReportProvider.future);
    expect(
        api.calls.where((path) => path == '/statements/summary'), hasLength(3));
  });

  test('signup persists an authenticated session without another login',
      () async {
    await container
        .read(authProvider.notifier)
        .register('new@example.com', 'password123', 'New User');

    expect(api.calls, ['/auth/register', '/auth/login']);
    expect(container.read(authProvider), isA<AuthAuthenticated>());
    expect(await SecureStorage.getToken(), 'token-new@example.com');
  });

  test('router instance survives login, logout and account switching',
      () async {
    final router = container.read(routerProvider);
    await login();
    expect(container.read(routerProvider), same(router));
    await container.read(authProvider.notifier).logout();
    expect(container.read(routerProvider), same(router));
    await login('two@example.com');
    expect(container.read(routerProvider), same(router));
  });

  test('dashboard reloads after login and financial changes', () async {
    final subscription = container.listen(dashboardSummaryProvider, (_, __) {});
    addTearDown(subscription.close);
    await container.read(dashboardSummaryProvider.future);
    expect(api.calls, isEmpty);

    await login();
    await container.read(dashboardSummaryProvider.future);
    int summaryRequests() =>
        api.calls.where((path) => path.contains('/dashboard/summary')).length;
    expect(summaryRequests(), 1);

    container.read(financialDataRevisionProvider.notifier).state++;
    await container.read(dashboardSummaryProvider.future);
    expect(summaryRequests(), 2);

    await container.read(authProvider.notifier).logout();
    await container.read(dashboardSummaryProvider.future);
    expect(summaryRequests(), 2);
    await login('two@example.com');
    await container.read(dashboardSummaryProvider.future);
    expect(summaryRequests(), 3);
  });

  testWidgets('completed upload reloads profile and dashboard automatically',
      (tester) async {
    await login();
    container.listen(profileProvider, (_, __) {});
    container.listen(dashboardSummaryProvider, (_, __) {});
    await tester.pump();
    await container.read(dashboardSummaryProvider.future);
    expect(container.read(profileProvider).hasFetched, isTrue);
    api.calls.clear();

    final upload = container.read(statementUploadProvider.notifier);
    upload.selectDroppedFile(PlatformFile(
        name: 'statement.csv', size: 1, bytes: Uint8List.fromList([1])));
    await upload.upload();
    expect(container.read(statementUploadProvider), isA<Processing>());
    await tester.pump(const Duration(seconds: 2));
    await tester.pump();
    await container.read(dashboardSummaryProvider.future);

    expect(container.read(statementUploadProvider), isA<Success>());
    expect(container.read(financialDataRevisionProvider), 1);
    expect(api.calls, contains('/statements/history?limit=50'));
    expect(api.calls, contains('/statements/summary'));
    expect(
        api.calls.any((path) => path.contains('/dashboard/summary')), isTrue);
    expect(container.read(profileProvider).hasFetched, isTrue);
  });

  test('logout discards an in-flight upload result', () async {
    await login();
    api.pendingResult = Completer<Map<String, dynamic>>();
    final upload = container.read(statementUploadProvider.notifier);
    upload.selectDroppedFile(PlatformFile(
        name: 'statement.csv', size: 1, bytes: Uint8List.fromList([1])));
    await upload.upload();
    await Future<void>.delayed(const Duration(milliseconds: 2100));
    expect(api.calls, contains('/statements/result/upload-1'));
    expect(container.read(statementUploadProvider), isA<Processing>());
    await container.read(authProvider.notifier).logout();
    await Future<void>.delayed(Duration.zero);
    api.pendingResult!.complete({});
    await Future<void>.delayed(Duration.zero);

    expect(container.read(statementUploadProvider), isA<Idle>());
    expect(container.read(financialDataRevisionProvider), 0);
  });
}

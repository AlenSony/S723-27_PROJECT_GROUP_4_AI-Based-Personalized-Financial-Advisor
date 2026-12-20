// Opt-in local HTTP test. Start scripts.loan_demo first. Each run uses a
// separate synthetic account so the interactive demo remains untouched.
import 'dart:convert';
import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/constants/api_endpoints.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/providers/repayment_tracker_provider.dart';
import 'package:frontend/features/statement_upload/providers/statement_upload_provider.dart';
import 'package:frontend/routes/app_router.dart';

void main() {
  testWidgets('September demo through the authenticated Flutter client',
      (tester) async {
    expect(ApiEndpoints.baseUrl, 'http://127.0.0.1:8010');
    final original = HttpOverrides.current;
    HttpOverrides.global = null;
    addTearDown(() => HttpOverrides.global = original);
    FlutterSecureStorage.setMockInitialValues({});
    final container = ProviderContainer();
    addTearDown(container.dispose);
    tester.view.physicalSize = const Size(1100, 1450);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.runAsync(() => container.read(authProvider.notifier).register(
        'demo${DateTime.now().microsecondsSinceEpoch}@example.com',
        'September5250!',
        'Flutter demo'));
    expect(container.read(authProvider), isA<AuthAuthenticated>());
    for (final suffix in ['8842', '3317']) {
      await tester.runAsync(
          () => container.read(repaymentWriterProvider)(ApiEndpoints.loans, {
                'nickname': suffix == '8842' ? 'Car loan' : 'Home repairs',
                'bank_name': 'Example Bank',
                'loan_reference': '****$suffix',
                'loan_type': 'personal',
                'principal_amount': 15750,
                'interest_rate': 0,
                'tenure_months': 3,
                'emi_amount': 5250,
                'start_date': '2026-08-05',
                'repayment_account_id': 'salary',
              }));
    }
    final router = container.read(routerProvider)..go('/loans');
    await tester.pumpWidget(UncontrolledProviderScope(
        container: container, child: MaterialApp.router(routerConfig: router)));

    Future<void> waitFor(Finder finder) async {
      for (int i = 0; i < 80; i++) {
        await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 70)));
        await tester.pump(const Duration(milliseconds: 100));
        if (finder.evaluate().isNotEmpty) {
          await tester.pump(const Duration(milliseconds: 500));
          return;
        }
      }
      fail(
          'Waiting for $finder. Visible text: ${tester.widgetList<Text>(find.byType(Text)).map((t) => t.data).join(", ")}');
    }

    Future<void> tap(Finder target) async {
      await tester.ensureVisible(target);
      await tester.tap(target);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
    }

    await waitFor(find.text('My Loans'));
    await tap(find.text('My Loans'));
    final car = find.textContaining('8842');
    await waitFor(car);
    expect(find.textContaining('3317'), findsOneWidget);
    expect(find.text('5 Sep 2026'), findsNWidgets(2));

    Future<void> upload(String rows) async {
      final bytes = utf8.encode(
          'transaction_date,description,debit_amount,credit_amount,bank_transaction_id\n$rows');
      // Inject only the native file selection. Use the regular multipart
      // uploader, job polling, result parsing and financial revision.
      container.read(statementUploadProvider.notifier).selectDroppedFile(
          PlatformFile(
              name: 'september.csv', size: bytes.length, bytes: bytes));
      await tap(find.text('Upload statement'));
      await tester.enterText(find.byType(TextField), 'salary');
      await tap(find.text('Process Statement'));
      await waitFor(find.text('Statement Analytics'));
      await tap(find.byIcon(Icons.arrow_back_ios_new_rounded));
      await waitFor(car);
      final loans = container.read(loanBookProvider).requireValue.loans.values;
      expect(loans.singleWhere((l) => l.paid == 1).reference, '****8842');
      expect(loans.singleWhere((l) => l.paid == 0).reference, '****3317');
    }

    const first = '2026-09-06,NACH DEBIT LN8842,5250,0,D8842\n';
    const second = '2026-09-06,NACH DEBIT,5250,0,D0002\n';
    await upload(first);
    expect(container.read(loanBookProvider).requireValue.pending, isEmpty);
    await upload(second);
    expect(
        container.read(loanBookProvider).requireValue.pending.single.narration,
        'NACH DEBIT');
    await upload(second);
    await upload(first + second);
    await upload('2026-09-07,NACH RETURN,0,5250,C0001\n');
    expect(find.text('1 of 3 instalments paid'), findsOneWidget);
    expect(find.text('0 of 3 instalments paid'), findsOneWidget);
    await tap(car);
    await waitFor(find.text('Paid late'));
    expect(find.text('Due 5 Sep 2026'), findsOneWidget);
    expect(find.text('Statement coverage through 7 Sep 2026'), findsOneWidget);
    await tap(find.text('Payment · ₹5,250'));
    await waitFor(find.text('NACH DEBIT LN8842'));
    expect(find.textContaining('Unique loan reference'), findsOneWidget);
    await tap(find.byTooltip('Close'));
    await tap(find.text('Payments to Review'));
    await waitFor(find.text('Confirm reversal'));
    expect(find.text('NACH DEBIT'), findsOneWidget);
    await tap(find.text('Confirm reversal'));
    // Return immediately, even if the decision request is still pending.
    await tap(find.byType(BackButton).last);
    await waitFor(find.text('Reversal · ₹5,250'));
    expect(find.text('Payment · ₹5,250'), findsOneWidget);
    expect(find.text('Paid late'), findsNothing);
    expect(find.text('Unpaid'), findsNWidgets(3));
    final book = container.read(loanBookProvider).requireValue;
    expect(book.loans.values.every((loan) => loan.paid == 0), isTrue);
    expect(book.pending.single.narration, 'NACH DEBIT');
    await tap(find.text('Reversal · ₹5,250'));
    await waitFor(find.text('NACH RETURN'));
    await tap(find.byTooltip('Close'));

    // Check all three debit actions with the same generic transaction.
    await tap(find.text('Payments to Review'));
    await waitFor(find.text('Confirm match'));
    expect(find.textContaining('without a unique lender'), findsOneWidget);
    expect(find.textContaining('3317'), findsOneWidget);
    await tap(find.text('Reject'));
    await waitFor(find.text('All caught up'));
    await tap(find.text('Decision history'));
    await waitFor(find.text('REJECTED'));
    await tap(find.text('Undo decision').first);
    await waitFor(find.textContaining('REVERSED'));
    await tap(find.text('Show pending'));
    await waitFor(find.text('Confirm match'));
    await tap(find.text('Confirm match'));
    await waitFor(find.text('All caught up'));
    expect(
        container
            .read(loanBookProvider)
            .requireValue
            .loans
            .values
            .singleWhere((loan) => loan.paid == 1)
            .reference,
        '****3317');
    await tap(find.text('Decision history'));
    await waitFor(find.textContaining('CONFIRMED · Home repairs'));
    await tap(find.text('Undo decision').first);
    await waitFor(find.text('Correct match'));
    await tap(find.text('Correct match'));
    await tap(find.byType(DropdownButton<String>).first);
    await tap(find.textContaining('Car loan').last);
    await waitFor(find.text('Select instalment'));
    await tap(find.byType(DropdownButton<String>).last);
    await tap(find.textContaining('5 Sep 2026 ·').last);
    await tap(find.text('Save correction'));
    await waitFor(find.textContaining('Owner selected the corrected loan'));
    await tap(find.byType(BackButton).last);
    await waitFor(find.text('Paid late'));
    expect(find.text('Payment · ₹5,250'), findsNWidgets(2));
    expect(find.text('Reversal · ₹5,250'), findsOneWidget);
    // Let dart:io close its idle keep-alive connections before test teardown.
    await tester.pump(const Duration(seconds: 5));
  });
}

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/core/providers/financial_data_provider.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/profile/screens/transaction_review_screen.dart';

Widget reviewApp({required Widget home, ThemeData? theme}) =>
    ProviderScope(child: MaterialApp(home: home, theme: theme));

class _ReviewBatchApi implements ApiClient {
  final batches = <List<Map<String, String>>>[];

  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    expect(path, '/transactions/categorize/correct-batch');
    final changes = (data!['changes'] as List).cast<Map<String, String>>();
    batches.add(changes);
    return {'status': 'recorded', 'count': changes.length};
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _AutomationApi implements ApiClient {
  bool enabled = false;

  @override
  Future<Map<String, dynamic>> get(String path) async {
    expect(path, '/transactions/review/automation');
    return {
      'rules': [
        if (enabled)
          {
            'payee': 'store@upi',
            'merchant_name': 'Corner Market',
            'category': 'Groceries',
            'mode': 'always',
            'assigned_count': 2,
            'transaction_id': 'out1'
          },
      ]
    };
  }

  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    expect(path, '/transactions/review/automation');
    expect(data, {
      'transaction_id': 'out1',
      'category': enabled ? null : 'Groceries',
      if (!enabled) 'merchant_name': 'Corner Market',
    });
    enabled = !enabled;
    return {};
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Map<String, dynamic> row(String id) => {
      'transaction_id': id,
      'description': 'Transfer $id',
      'amount': 1500,
      'date': '2026-09-30',
      'category': 'Transfer',
      'needs_review': true
    };
Future<void> choose(WidgetTester tester, String id, String category) async {
  if (find.byKey(ValueKey('category-$id')).evaluate().isEmpty) {
    final summary = find.byKey(ValueKey('review-$id'));
    await tester.ensureVisible(summary);
    await tester.pumpAndSettle();
    await tester.tap(summary);
    await tester.pumpAndSettle();
  }
  await tester.ensureVisible(find.byKey(ValueKey('category-$id')));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(ValueKey('category-$id')));
  await tester.pumpAndSettle();
  await tester.tap(find.text(category).last);
  await tester.pumpAndSettle();
}

Future<void> saveChanges(WidgetTester tester) async {
  await tester.ensureVisible(find.text('Save changes (1)'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Save changes (1)'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
      'partial UPI address shows merchant type and the original narration',
      (tester) async {
    const raw = 'UPIOUT/123456789012/partial@/Paid/5812';
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, __) async => {
        'total': 1,
        'unit_total': 1,
        'categories': ['Transfer', 'Groceries'],
        'transactions': [
          {
            ...row('partial'),
            'is_expense': true,
            'is_upi': true,
            'description': raw,
            'payee_address_partial': true,
            'review_payee_label': 'partial@…',
            'merchant_type': 'Restaurant',
            'merchant_code': '5812',
            'payment_reference': '123456789012',
          },
        ],
      },
    )));
    await tester.pumpAndSettle();
    expect(find.textContaining('Restaurant · Partial UPI ID'), findsOneWidget);
    await tester.tap(find.text('partial@…'));
    await tester.pumpAndSettle();
    expect(find.text('Always categorize this payee…'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('review-partial')));
    await tester.pumpAndSettle();
    expect(find.textContaining('MCC 5812'), findsOneWidget);
    expect(find.text(raw), findsOneWidget);
  });

  testWidgets(
      'incoming rules offer only credit labels and keep outliers out of bulk suggestions',
      (tester) async {
    tester.view.physicalSize = const Size(820, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, __) async => {
        'total': 2,
        'unit_total': 1,
        'categories': [
          'Transfer',
          'Groceries',
          'Family Support',
          'Reimbursement'
        ],
        'expense_categories': ['Groceries'],
        'credit_categories': ['Family Support', 'Reimbursement'],
        'transactions': [
          for (final id in ['normal', 'exception'])
            {
              ...row(id),
              'is_expense': false,
              'is_upi': true,
              'review_payee_key': 'sample@upi',
              'review_payee_label': 'Sender',
              'learning_mode': 'suggest',
              'confirmation_count': 1,
              'suggested_category': 'Reimbursement',
              if (id == 'exception') 'context_note': 'Check the amount.',
            },
        ],
      },
    )));
    await tester.pumpAndSettle();
    Future<void> tap(String text) async {
      await tester.tap(find.text(text));
      await tester.pumpAndSettle();
    }

    await tap('Sender');
    expect(find.textContaining('earlier and future credits'), findsOneWidget);
    await tap('Always categorize credits from this sender…');
    expect(find.text('Groceries'), findsNothing);
    await tap('Reimbursement');
    expect(find.textContaining('unresolved credits'), findsOneWidget);
    await tap('Cancel');
    await tap('Apply suggestion to 1 matching transaction');
    expect(find.text('Save changes (1)'), findsOneWidget);
    expect(find.textContaining('Check the amount.'), findsOneWidget);
  });

  testWidgets(
      'preserves ranked groups and supports enabling and undoing payee rules',
      (tester) async {
    tester.view.physicalSize = const Size(820, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final api = _AutomationApi();
    await tester.pumpWidget(ProviderScope(
      overrides: [apiClientProvider.overrideWithValue(api)],
      child: MaterialApp(
          home: TransactionReviewScreen(
              load: (_, __) async => {
                    'total': api.enabled ? 3 : 5,
                    'unit_total': api.enabled ? 1 : 2,
                    'priority_groups': api.enabled ? 1 : 2,
                    'priority_transactions': api.enabled ? 3 : 5,
                    'categories': ['Transfer', 'Groceries'],
                    'expense_categories': ['Groceries'],
                    'transactions': [
                      for (var i = 1; i <= 3; i++)
                        {
                          ...row('in$i'),
                          'is_upi': true,
                          'is_expense': false,
                          'review_payee_key': 'person@upi',
                          'review_payee_label': 'Person'
                        },
                      if (!api.enabled)
                        for (var i = 1; i <= 2; i++)
                          {
                            ...row('out$i'),
                            'is_upi': true,
                            'is_expense': true,
                            'review_payee_key': 'store@upi',
                            'review_payee_label': 'Store',
                            'learning_mode': 'suggest',
                            'confirmation_count': 1,
                            'suggested_category': 'Groceries',
                            'date': '2026-10-0$i'
                          },
                    ],
                  })),
    ));
    await tester.pumpAndSettle();
    expect(tester.getTopLeft(find.text('Person')).dy,
        lessThan(tester.getTopLeft(find.text('Store')).dy));
    expect(find.text('The first 2 groups cover 5 pending transactions.'),
        findsOneWidget);
    Future<void> tap(String label) async {
      await tester.tap(find.text(label));
      await tester.pumpAndSettle();
    }

    await tap('Store');
    expect(find.textContaining('Daily on average'), findsOneWidget);
    expect(find.textContaining('1 of 3 matching corrections'), findsOneWidget);
    await tap('Always categorize this payee…');
    await tap('Groceries');
    expect(api.enabled, isFalse);
    await tester.enterText(
        find.byKey(const ValueKey('merchant-name')), 'Corner Market');
    await tap('Always apply');
    expect(api.enabled, isTrue);
    expect(find.text('Store'), findsNothing);
    await tap('Automatic categories');
    expect(find.text('Corner Market'), findsOneWidget);
    await tap('Undo');
    await tap('Stop and undo');
    expect(api.enabled, isFalse);
    expect(find.text('Store'), findsOneWidget);
  });

  testWidgets('group suggestion stages all matching rows for one batch save',
      (tester) async {
    tester.view.physicalSize = const Size(1000, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    Map<String, dynamic> payment(String id,
            {bool matches = true,
            bool hasSuggestion = true,
            bool debit = true,
            String payee = 'sample'}) =>
        {
          ...row(id),
          'description': matches ? 'Monthly payment $id' : 'Other payment $id',
          'is_upi': true,
          'is_expense': debit,
          'review_payee_key': '$payee@upi',
          'review_payee_label': 'Payee $payee',
          if (hasSuggestion) 'suggested_category': 'Rent',
        };
    final items = [
      for (var i = 0; i < 7; i++) payment('d$i'),
      payment('without-suggestion', hasSuggestion: false),
      payment('outside-filter', matches: false),
      payment('credit', hasSuggestion: false, debit: false),
      payment('other-payee', payee: 'other'),
    ];
    final api = _ReviewBatchApi();
    await tester.pumpWidget(ProviderScope(
      overrides: [apiClientProvider.overrideWithValue(api)],
      child: MaterialApp(
        home: TransactionReviewScreen(load: (_, search) async {
          final savedIds = {
            for (final batch in api.batches)
              for (final change in batch) change['transaction_id'],
          };
          final pending = items
              .where((item) =>
                  !savedIds.contains(item['transaction_id']) &&
                  (item['description'] as String).contains(search))
              .toList();
          return {
            'total': pending.length,
            'unit_total': 3,
            'categories': ['Rent', 'Shopping', 'Transfer'],
            'transactions': pending,
          };
        }),
      ),
    ));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'Monthly');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();
    final debits = find.widgetWithText(
        ExpansionTile, 'sample@upi\n8 transactions · Suggestions available');
    await tester
        .tap(find.descendant(of: debits, matching: find.text('Payee sample')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('review-d6')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('review-d0')));
    await tester.pumpAndSettle();
    final picker = find.byType(DropdownButtonFormField<String>);
    await tester.ensureVisible(picker);
    await tester.pumpAndSettle();
    await tester.tap(picker);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Shopping').last);
    await tester.pumpAndSettle();

    final apply = find.text('Apply suggestion to 6 matching transactions');
    await tester.ensureVisible(apply);
    await tester.pumpAndSettle();
    await tester.tap(apply);
    await tester.pumpAndSettle();
    expect(api.batches, isEmpty);
    await tester.tap(find.text('Save changes (7)'));
    await tester.pumpAndSettle();

    expect(api.batches, [
      [
        {'transaction_id': 'd0', 'corrected_category': 'Shopping'},
        for (var i = 1; i < 7; i++)
          {'transaction_id': 'd$i', 'corrected_category': 'Rent'},
      ],
    ]);
    expect(find.text('3 matching transactions'), findsOneWidget);
  });

  testWidgets('a learned category is saved only after the user chooses it',
      (tester) async {
    final saved = <String, String>{};
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, __) async => {
        'total': saved.isEmpty ? 1 : 0,
        'categories': ['Rent', 'Transfer'],
        'transactions': [
          if (saved.isEmpty) {...row('new'), 'suggested_category': 'Rent'},
        ],
      },
      save: (id, category) async => saved[id] = category,
    )));
    await tester.pumpAndSettle();
    expect(find.textContaining('Suggested · Rent'), findsOneWidget);
    expect(find.text('Save changes (1)'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('review-new')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Use Rent'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use Rent'));
    await tester.pumpAndSettle();
    expect(saved, isEmpty);
    expect(find.textContaining('Unsaved · Rent'), findsOneWidget);
    await saveChanges(tester);
    expect(saved, {'new': 'Rent'});
    expect(find.text('No transactions to review'), findsOneWidget);
  });

  testWidgets('search resets the page and stays active across result pages',
      (tester) async {
    final requests = <(int, String)>[];
    await tester.pumpWidget(reviewApp(home: TransactionReviewScreen(
      load: (offset, search) async {
        requests.add((offset, search));
        return {
          'total': search == 'Missing' ? 0 : 24,
          'unit_total': search == 'Missing' ? 0 : 24,
          'categories': ['Transfer'],
          'transactions': search == 'Missing'
              ? []
              : [row(search.isEmpty ? '$offset' : '$search $offset')],
        };
      },
    )));
    final search = find.byType(TextField);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    await tester.enterText(search, ' Rent & bills ');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();
    expect(find.text('Transfer Rent & bills 0'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Transfer Rent & bills 12'), findsOneWidget);
    expect(tester.widget<TextField>(search).controller!.text, ' Rent & bills ');
    await tester.enterText(search, 'Missing');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();
    expect(find.text('No matching transactions'), findsOneWidget);
    await tester.tap(find.byTooltip('Clear search'));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();
    expect(find.text('Transfer 0'), findsOneWidget);
    expect(requests, [
      (0, ''),
      (12, ''),
      (0, 'Rent & bills'),
      (12, 'Rent & bills'),
      (0, 'Missing'),
      (0, '')
    ]);
  });

  testWidgets('an older search response cannot replace newer results',
      (tester) async {
    final oldResult = Completer<Map<String, dynamic>>();
    Map<String, dynamic> results(String id) => {
          'total': 1,
          'unit_total': 1,
          'transactions': [row(id)],
        };
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, search) =>
          search == 'old' ? oldResult.future : Future.value(results(search)),
    )));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'old');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.enterText(find.byType(TextField), 'new');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();
    expect(find.text('Transfer new'), findsOneWidget);
    oldResult.complete(results('old'));
    await tester.pumpAndSettle();
    expect(find.text('Transfer new'), findsOneWidget);
    expect(find.text('Transfer old'), findsNothing);
  });

  testWidgets('large payee groups open a few rows at a time on a phone',
      (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final items = [
      for (var i = 0; i < 40; i++)
        {
          ...row('$i'),
          'is_upi': true,
          'review_payee_label': 'Corner shop',
          'review_payee_key': 'shop@upi',
        },
    ];
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, search) async => {
        'total': search.isEmpty ? items.length : 1,
        'unit_total': 1,
        'transactions': items
            .where((row) => (row['description'] as String).contains(search))
            .toList(),
        'categories': ['Rent', 'Transfer'],
      },
    )));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Corner shop'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('review-4')), findsOneWidget);
    expect(find.byKey(const ValueKey('review-5')), findsNothing);
    expect(find.byType(DropdownButtonFormField<String>), findsNothing);
    final more = find.text('Show more (35 remaining)');
    await tester.ensureVisible(more);
    await tester.pumpAndSettle();
    await tester.tap(more);
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('review-5')), findsOneWidget);
    expect(find.byKey(const ValueKey('review-10')), findsNothing);
    await tester.enterText(find.byType(TextField), 'Transfer 39');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('review-39')), findsOneWidget);
    expect(find.byKey(const ValueKey('review-5')), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('selecting a UPI debit group stages the debits only',
      (tester) async {
    tester.view.physicalSize = const Size(1000, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final saved = <String, String>{};
    final items = [
      for (final id in ['d1', 'd2', 'c1'])
        {
          ...row(id),
          'is_upi': true,
          'is_expense': id.startsWith('d'),
          'review_payee_key': 'sample@upi',
          'review_payee_label': 'Example payee',
        },
    ];
    await tester.pumpWidget(reviewApp(
      home: TransactionReviewScreen(
        load: (_, __) async => {
          'total': items.length - saved.length,
          'unit_total': saved.isEmpty ? 2 : 1,
          'categories': ['Rent', 'Transfer'],
          'transactions': items
              .where((r) => !saved.containsKey(r['transaction_id']))
              .toList(),
        },
        save: (id, category) async => saved[id] = category,
      ),
    ));
    await tester.pumpAndSettle();
    final scope = ProviderScope.containerOf(
      tester.element(find.byType(TransactionReviewScreen)),
    );
    expect(find.text('UPI debits'), findsOneWidget);
    expect(find.text('UPI credits'), findsOneWidget);
    final debit =
        find.widgetWithText(ExpansionTile, 'sample@upi\n2 transactions');
    await tester
        .tap(find.descendant(of: debit, matching: find.text('Example payee')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Select all 2 transactions'));
    await tester.tap(find.text('Select all 2 transactions'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Set category (2)'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(SimpleDialogOption, 'Rent'));
    await tester.pumpAndSettle();
    expect(saved, isEmpty);
    expect(scope.read(financialDataRevisionProvider), 0);
    await tester.tap(find.text('Save changes (2)'));
    await tester.pumpAndSettle();
    expect(saved, {'d1': 'Rent', 'd2': 'Rent'});
    expect(scope.read(financialDataRevisionProvider), 1);
    expect(find.text('UPI credits'), findsOneWidget);
  });

  testWidgets('shared save submits only edits and retries only failures',
      (tester) async {
    final calls = <String>[];
    final saved = <String>{};
    var failB = true;
    await tester.pumpWidget(reviewApp(
      home: TransactionReviewScreen(
        load: (_, __) async => {
          'total': 3 - saved.length,
          'categories': ['Rent', 'Transfer'],
          'transactions': [
            for (final id in ['a', 'b', 'c'])
              if (!saved.contains(id)) row(id),
          ],
        },
        save: (id, category) async {
          calls.add(id);
          expect(category, 'Rent');
          if (id == 'b' && failB) throw Exception('offline');
          saved.add(id);
        },
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.byType(FilledButton), findsNothing);
    await choose(tester, 'a', 'Rent');
    await choose(tester, 'b', 'Rent');
    await choose(tester, 'c', 'Rent');
    await choose(tester, 'c', 'Transfer');
    expect(calls, isEmpty);
    expect(find.byType(FilledButton), findsOneWidget);
    await tester.tap(find.text('Save changes (2)'));
    await tester.pumpAndSettle();
    expect(calls, ['a', 'b']);
    expect(find.text('Save changes (1)'), findsOneWidget);
    failB = false;
    await saveChanges(tester);
    expect(calls, ['a', 'b', 'b']);
    expect(find.text('Transfer c'), findsOneWidget);
    expect(saved, {'a', 'b'});
    expect(find.byType(FilledButton), findsNothing);
    expect(tester.takeException(), isNull);
  });

  for (final category in ['Rent', 'Own Account Transfer']) {
    testWidgets(
        'saved $category leaves the queue and remains absent after refresh',
        (tester) async {
      var saved = false;
      var savedId = '';
      await tester.pumpWidget(reviewApp(
          theme: AppTheme.light,
          home: TransactionReviewScreen(
            load: (_, __) async => {
              'total': saved ? 0 : 1,
              'categories': ['Rent', 'Own Account Transfer'],
              'transactions': saved ? [] : [row('a')]
            },
            save: (id, value) async {
              savedId = id;
              expect(value, category);
              saved = true;
            },
          )));
      await tester.pumpAndSettle();
      await choose(tester, 'a', category);
      await saveChanges(tester);
      expect(savedId, 'a');
      expect(find.text('Transfer a'), findsNothing);
      expect(find.text('No transactions to review'), findsOneWidget);
      expect(find.text('0 pending transactions'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('failed save keeps the selection and succeeds on retry',
      (tester) async {
    var attempts = 0;
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, __) async => {
        'total': attempts > 1 ? 0 : 1,
        'categories': ['Rent'],
        'transactions': attempts > 1 ? [] : [row('a')]
      },
      save: (_, __) async {
        if (++attempts == 1) throw Exception('offline');
      },
    )));
    await tester.pumpAndSettle();
    await choose(tester, 'a', 'Rent');
    await saveChanges(tester);
    expect(find.textContaining('Could not save this category'), findsOneWidget);
    expect(find.text('Transfer a'), findsOneWidget);
    await tester.tap(find.text('Save changes (1)'));
    await tester.pumpAndSettle();
    expect(attempts, 2);
    expect(find.text('Transfer a'), findsNothing);
  });

  testWidgets('successful save stays removed if refresh fails', (tester) async {
    var saved = false;
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (_, __) async {
        if (saved) throw Exception('offline');
        return {
          'total': 1,
          'categories': ['Rent'],
          'transactions': [row('a')]
        };
      },
      save: (_, __) async => saved = true,
    )));
    await tester.pumpAndSettle();
    await choose(tester, 'a', 'Rent');
    await saveChanges(tester);
    expect(find.text('Transfer a'), findsNothing);
    expect(find.textContaining('Your saved changes are kept'), findsOneWidget);
  });

  testWidgets('last-page completion returns to the remaining page',
      (tester) async {
    var saved = false;
    final offsets = <int>[];
    await tester.pumpWidget(reviewApp(
        home: TransactionReviewScreen(
      load: (offset, _) async {
        offsets.add(offset);
        return {
          'total': saved ? 12 : 13,
          'categories': ['Rent'],
          'transactions': offset == 12
              ? (saved ? [] : [row('last')])
              : [for (var i = 0; i < 12; i++) row('$i')]
        };
      },
      save: (_, __) async => saved = true,
    )));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    await choose(tester, 'last', 'Rent');
    await saveChanges(tester);
    expect(offsets, [0, 12, 12, 0]);
    expect(find.text('Transfer last'), findsNothing);
    expect(find.text('12 pending transactions'), findsOneWidget);
    expect(find.text('Next'), findsNothing);
  });
}

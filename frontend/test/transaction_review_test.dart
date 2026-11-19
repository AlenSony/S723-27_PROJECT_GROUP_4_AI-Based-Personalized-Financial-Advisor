import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/profile/screens/transaction_review_screen.dart';

Map<String, dynamic> row(String id) => {
      'transaction_id': id,
      'description': 'Transfer $id',
      'amount': 1500,
      'date': '2026-09-30',
      'category': 'Transfer',
      'needs_review': true
    };
Future<void> choose(WidgetTester tester, String id, String category) async {
  await tester.ensureVisible(find.byKey(ValueKey('category-$id')));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(ValueKey('category-$id')));
  await tester.pumpAndSettle();
  await tester.tap(find.text(category).last);
  await tester.pumpAndSettle();
  await tester.ensureVisible(find.text('Save category').first);
  await tester.pumpAndSettle();
  await tester.tap(find.text('Save category').first);
  await tester.pumpAndSettle();
}

void main() {
  for (final category in ['Rent', 'Own Account Transfer']) {
    testWidgets(
        'saved $category leaves the queue and remains absent after refresh',
        (tester) async {
      var saved = false;
      var savedId = '';
      await tester.pumpWidget(MaterialApp(
          theme: AppTheme.light,
          home: TransactionReviewScreen(
            load: (_) async => {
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
    await tester.pumpWidget(MaterialApp(
        home: TransactionReviewScreen(
      load: (_) async => {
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
    expect(find.textContaining('Could not save this category'), findsOneWidget);
    expect(find.text('Transfer a'), findsOneWidget);
    await tester.tap(find.text('Save category'));
    await tester.pumpAndSettle();
    expect(attempts, 2);
    expect(find.text('Transfer a'), findsNothing);
  });

  testWidgets('successful save stays removed if refresh fails', (tester) async {
    var saved = false;
    await tester.pumpWidget(MaterialApp(
        home: TransactionReviewScreen(
      load: (_) async {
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
    expect(find.text('Transfer a'), findsNothing);
    expect(find.textContaining('Your saved changes are kept'), findsOneWidget);
  });

  testWidgets('last-page completion returns to the remaining page',
      (tester) async {
    var saved = false;
    final offsets = <int>[];
    await tester.pumpWidget(MaterialApp(
        home: TransactionReviewScreen(
      load: (offset) async {
        offsets.add(offset);
        return {
          'total': saved ? 50 : 51,
          'categories': ['Rent'],
          'transactions': offset == 50
              ? (saved ? [] : [row('last')])
              : [for (var i = 0; i < 50; i++) row('$i')]
        };
      },
      save: (_, __) async => saved = true,
    )));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    await choose(tester, 'last', 'Rent');
    expect(offsets, [0, 50, 50, 0]);
    expect(find.text('Transfer last'), findsNothing);
    expect(find.text('1–50 of 50'), findsOneWidget);
  });
}

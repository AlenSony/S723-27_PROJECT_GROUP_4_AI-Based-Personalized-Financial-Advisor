import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/profile/screens/transaction_review_screen.dart';

void main() {
  testWidgets('correct unclear transaction and show the persisted decision',
      (tester) async {
    var category = 'Transfer';
    var savedId = '';
    await tester.pumpWidget(MaterialApp(
        home: TransactionReviewScreen(
      load: (offset) async => {
        'total': 1,
        'categories': ['Rent', 'Own Account Transfer'],
        'transactions': [
          {
            'transaction_id': 'owned-id',
            'date': '2026-09-30',
            'description': 'UPI unclear payee',
            'amount': 1500,
            'category': category,
            'needs_review': category == 'Transfer',
            'account_id': 'savings'
          }
        ],
      },
      save: (id, value) async {
        savedId = id;
        category = value;
      },
    )));
    await tester.pumpAndSettle();
    expect(find.textContaining('needs review'), findsOneWidget);
    await tester.tap(find.text('Correct'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Rent'));
    await tester.pumpAndSettle();
    expect(savedId, 'owned-id');
    expect(find.textContaining('Rent'), findsOneWidget);
    expect(find.textContaining('needs review'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('failed save remains visible and can be retried', (tester) async {
    await tester.pumpWidget(MaterialApp(
        home: TransactionReviewScreen(
      load: (_) async => {
        'total': 1,
        'categories': ['Rent'],
        'transactions': [
          {
            'transaction_id': 'a',
            'description': 'Unknown',
            'category': 'Transfer'
          }
        ]
      },
      save: (_, __) async => throw Exception('offline'),
    )));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Correct'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Rent'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Could not finish updating'), findsOneWidget);
    expect(find.text('Correct'), findsOneWidget);
  });
}

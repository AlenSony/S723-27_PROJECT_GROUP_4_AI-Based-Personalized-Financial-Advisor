import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/advisor_chat/models/chat_message.dart';
import 'package:frontend/features/advisor_chat/widgets/chat_bubble.dart';

void main() {
  testWidgets('quoted long loan shows an interest warning below lender cards',
      (tester) async {
    final message = ChatMessage.fromJson({
      'role': 'assistant',
      'content': 'Here are the published loan products.',
      'structured_response': {
        'loan_options': {
          'loan_amount': 900000,
          'tenure_months': 360,
          'verdict': 'not_recommended',
          'message': 'Your monthly repayments could strain your budget.',
          'available_schemes': [
            {
              'institution': 'Test Lender',
              'product_name': 'Long Home Loan',
              'interest_rate': 10,
              'emi': 7898.14,
            },
            {
              'institution': 'Test Lender',
              'product_name': 'Interest-free Loan',
              'interest_rate': 0,
              'emi': 2500,
            },
          ],
        },
      },
    });
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(child: ChatBubble(message: message)),
      ),
    ));
    final warning = find.text('Long-tenure interest warning');
    expect(find.text('Test Lender · Long Home Loan'), findsOneWidget);
    expect(find.text('Test Lender · Interest-free Loan'), findsNothing);
    expect(tester.getTopLeft(find.text('Interest-free Loan')).dy,
        lessThan(tester.getTopLeft(warning).dy));
    expect(tester.getTopLeft(warning).dy,
        lessThan(tester.getTopLeft(find.text('Loan not recommended')).dy));
  });

  testWidgets('chat shows published car loans and compares editable terms',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final message = ChatMessage.fromJson({
      'role': 'assistant',
      'content': 'Here are the published car loans.',
      'structured_response': {
        'loan_scenario': {
          'loan_amount': 900000,
          'annual_interest_rate': 10,
          'tenure_months': 60,
        },
        'loan_options': {
          'verdict': 'not_recommended',
          'message': 'Your monthly repayments could strain your budget.',
          'available_schemes': [
            {
              'institution': 'Test Lender',
              'product_name': 'Car Finance',
              'interest_rate': 10,
              'emi': 19122.34,
              'repayment_before_fees': 1147340.40,
              'processing_fee_missing': true,
            },
          ],
        },
      },
    });
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: MediaQuery(
          data: const MediaQueryData(
            size: Size(360, 850),
            textScaler: TextScaler.linear(1.2),
          ),
          child: SingleChildScrollView(child: ChatBubble(message: message)),
        ),
      ),
    ));
    await tester.pumpAndSettle();

    expect(find.text('Loan simulator'), findsOneWidget);
    expect(find.text('₹19,122.34'), findsOneWidget);
    expect(find.text('₹2,47,340.41'), findsOneWidget);
    expect(find.text('Published loan products'), findsOneWidget);
    expect(find.text('Car Finance'), findsOneWidget);
    expect(find.text('10%'), findsOneWidget);
    expect(find.text('Estimated EMI'), findsOneWidget);
    expect(tester.getTopLeft(find.text('Car Finance')).dy,
        lessThan(tester.getTopLeft(find.text('Loan not recommended')).dy));

    final chart = find.byType(BarChart);
    List<double> bars() => tester
        .widget<BarChart>(chart)
        .data
        .barGroups
        .map((group) => group.barRods.single.toY)
        .toList();

    expect(bars().first, greaterThan(bars().last));
    for (final option in ['Amount', 'Interest rate', 'Total interest']) {
      final chip = find.widgetWithText(ChoiceChip, option);
      await tester.ensureVisible(chip);
      await tester.tap(chip);
      await tester.pumpAndSettle();
      expect(bars().first, lessThan(bars().last));
    }

    final fields = find.byType(TextFormField);
    await tester.enterText(fields.at(0), '8,00,000');
    await tester.enterText(fields.at(1), '8');
    await tester.enterText(fields.at(2), '48');
    await tester.pumpAndSettle();
    expect(find.text('₹19,530.34'), findsOneWidget);
    expect(find.text('₹1,37,456.22'), findsOneWidget);

    await tester.enterText(fields.at(1), '0');
    await tester.pumpAndSettle();
    expect(find.text('₹16,666.67'), findsOneWidget);
    expect(find.text('₹0.00'), findsOneWidget);

    await tester.enterText(fields.at(2), '0');
    await tester.pumpAndSettle();
    expect(find.text('Enter 1 to 480 months'), findsOneWidget);
    expect(chart, findsNothing);
    expect(tester.takeException(), isNull);
  });
}

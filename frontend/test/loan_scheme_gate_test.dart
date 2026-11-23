import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/utils/currency_format.dart';
import 'package:frontend/features/loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loans_screen.dart';

void main() {
  testWidgets(
      'browse database products first and check affordability with chosen terms',
      (tester) async {
    final queries = <String>[];
    final catalogueTypes = <String>[];
    await tester.pumpWidget(ProviderScope(
      overrides: [
        loanCapacityProvider.overrideWith((ref) async => null),
        schemeCatalogueProvider.overrideWith((ref, type) async {
          catalogueTypes.add(type);
          return SchemeRecommendationResponse.fromJson({
            'schemes': [
              {
                'institution': 'Catalogue Bank',
                'product_name': 'Published Loan'
              }
            ],
            'verdict': 'catalogue',
            'synthesis': 'Affordability has not been assessed.',
            'disclaimer': 'Not an offer',
          });
        }),
        allSchemesProvider.overrideWith((ref, query) async {
          queries.add(query);
          return SchemeRecommendationResponse(
              schemes: [],
              synthesis: 'Three complete statement months are required.',
              disclaimer: 'Not an offer',
              verdict: 'insufficient_data');
        }),
      ],
      child: const MaterialApp(home: LoansScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Catalogue Bank'), findsOneWidget);
    expect(find.text('1 published loan products'), findsOneWidget);
    expect(catalogueTypes, ['all']);
    expect(find.text('Affordability has not been assessed.'), findsOneWidget);
    expect(find.text('Rate not published'), findsOneWidget);
    expect(find.text('Estimated EMI'), findsNothing);
    expect(queries, isEmpty);
    await tester.tap(find.byType(DropdownButton<double>));
    await tester.pumpAndSettle();
    await tester.tap(find.text(formatINR(50000)).last);
    await tester.pumpAndSettle();
    await tester.tap(find.byType(DropdownButton<int>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('12 months').last);
    await tester.pumpAndSettle();
    expect(queries, isEmpty);
    await tester.tap(find.text('Check affordability'));
    await tester.pumpAndSettle();
    expect(queries.last, contains('loan_amount=50000.0'));
    expect(queries.last, contains('tenure_months=12'));
    expect(find.text('Three complete statement months are required.'),
        findsOneWidget);
    await tester.tap(find.text('Browse all schemes'));
    await tester.pumpAndSettle();
    expect(find.text('Catalogue Bank'), findsOneWidget);
    await tester.tap(find.byWidgetPredicate(
        (widget) => widget is DropdownButton<String> && widget.value == 'all'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Two Wheeler Loan').last);
    await tester.pumpAndSettle();
    expect(catalogueTypes.last, 'vehicle_two_wheeler');
  });

  test('blocked recommendations preserve their server verdict and explanation',
      () {
    final response = SchemeRecommendationResponse.fromJson({
      'schemes': [],
      'synthesis': 'No schemes passed the affordability threshold.',
      'disclaimer': 'Not an offer',
      'verdict': 'consider_with_caution',
    });
    expect(response.schemes, isEmpty);
    expect(response.verdict, 'consider_with_caution');
    expect(response.synthesis, contains('affordability threshold'));
  });

  testWidgets(
      'affordable offers keep the fee-aware order and flag partial costs',
      (tester) async {
    await tester.pumpWidget(ProviderScope(
      overrides: [
        loanCapacityProvider.overrideWith((ref) async => null),
        schemeCatalogueProvider.overrideWith((ref, type) async =>
            SchemeRecommendationResponse.fromJson({'verdict': 'catalogue'})),
        allSchemesProvider.overrideWith(
            (ref, query) async => SchemeRecommendationResponse.fromJson({
                  'verdict': 'recommended',
                  'schemes': [
                    {
                      'product_name': 'Known fee offer',
                      'interest_rate': 10,
                      'emi': 4400,
                      'processing_fee_amount': 500,
                      'total_cost': 53300,
                    },
                    {
                      'product_name': 'Unknown fee offer',
                      'interest_rate': 8,
                      'emi': 4300,
                      'repayment_before_fees': 51600,
                      'processing_fee_missing': true,
                    },
                  ],
                })),
      ],
      child: const MaterialApp(home: LoansScreen()),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(DropdownButton<double>));
    await tester.pumpAndSettle();
    await tester.tap(find.text(formatINR(50000)).last);
    await tester.pumpAndSettle();
    await tester.tap(find.byType(DropdownButton<int>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('12 months').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Check affordability'));
    await tester.pumpAndSettle();
    expect(tester.getTopLeft(find.text('Known fee offer')).dy,
        lessThan(tester.getTopLeft(find.text('Unknown fee offer')).dy));
    expect(find.text('Processing fee unknown. Full cost unavailable.'),
        findsOneWidget);
    expect(find.text('Repayment before fees'), findsOneWidget);
    expect(find.text('Repayment incl. processing fee'), findsOneWidget);
  });
}

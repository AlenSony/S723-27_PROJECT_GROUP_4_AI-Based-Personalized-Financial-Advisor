import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/utils/currency_format.dart';
import 'package:frontend/features/loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loans_screen.dart';

void main() {
  testWidgets('keeps matching products visible above an affordability warning',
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
          return SchemeRecommendationResponse.fromJson({
            'schemes': [],
            'available_schemes': [
              {
                'institution': 'Catalogue Bank',
                'product_name': 'Published Loan',
                'interest_rate': 12,
                'emi': 4442,
                'repayment_before_fees': 53304,
                'processing_fee_missing': true,
              },
            ],
            'synthesis': 'Your monthly repayments could strain your budget.',
            'disclaimer': 'Not an offer',
            'verdict': 'not_recommended',
          });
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
    expect(find.text('Published Loan'), findsOneWidget);
    expect(find.text('Estimated EMI'), findsOneWidget);
    expect(find.text('Your monthly repayments could strain your budget.'),
        findsOneWidget);
    expect(find.text('Long-tenure interest warning'), findsNothing);
    expect(tester.getTopLeft(find.text('Published Loan')).dy,
        lessThan(tester.getTopLeft(find.text('Loan not recommended')).dy));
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

  testWidgets('compares all products and names the recommendation below them',
      (tester) async {
    const recommended = {
      'institution': 'Comparison Bank',
      'product_name': 'Known fee offer',
      'interest_rate': 10,
      'emi': 482.51,
      'processing_fee_amount': 500,
      'total_cost': 116302.40,
    };
    await tester.pumpWidget(ProviderScope(
      overrides: [
        loanCapacityProvider.overrideWith((ref) async => null),
        schemeCatalogueProvider.overrideWith((ref, type) async =>
            SchemeRecommendationResponse.fromJson({'verdict': 'catalogue'})),
        allSchemesProvider.overrideWith(
            (ref, query) async => SchemeRecommendationResponse.fromJson({
                  'verdict': 'recommended',
                  'schemes': [recommended],
                  'available_schemes': [
                    recommended,
                    {
                      'product_name': 'Unknown fee offer',
                      'interest_rate': 8,
                      'emi': 418.22,
                      'repayment_before_fees': 100372.80,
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
    await tester.tap(find.text('240 months').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Check affordability'));
    await tester.pumpAndSettle();
    expect(tester.getTopLeft(find.text('Known fee offer')).dy,
        lessThan(tester.getTopLeft(find.text('Unknown fee offer')).dy));
    expect(find.text('Processing fee unknown. Full cost unavailable.'),
        findsOneWidget);
    expect(find.text('Repayment before fees'), findsOneWidget);
    expect(find.text('Repayment incl. processing fee'), findsOneWidget);
    expect(find.text('Comparison Bank · Known fee offer'), findsNWidgets(2));
    expect(find.text('The other listed products are for comparison only.'),
        findsOneWidget);
    expect(
        tester.getTopLeft(find.text('Unknown fee offer')).dy,
        lessThan(
            tester.getTopLeft(find.text('Long-tenure interest warning')).dy));
    expect(tester.getTopLeft(find.text('Long-tenure interest warning')).dy,
        lessThan(tester.getTopLeft(find.text('Recommended options')).dy));
  });
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/core/network/api_exceptions.dart';
import 'package:frontend/core/utils/currency_format.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/models/loan_assessment.dart';
import 'package:frontend/features/loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loan_assessment_screen.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loans_screen.dart';
import 'package:frontend/routes/app_router.dart';
import 'dashboard_reorganization_test.dart' show TestAuth;

class _ExpiredSessionClient extends Fake implements ApiClient {
  @override
  Future<Map<String, dynamic>> get(String path) async {
    throw const ServerException('Token expired', statusCode: 401);
  }
}

void main() {
  for (final ranged in [false, true]) {
    testWidgets(
        'assess a ${ranged ? "range recommendation" : "fixed catalogue product"} and return to the filtered cards',
        (tester) async {
      FlutterSecureStorage.setMockInitialValues({});
      const product = 'Personal instalment loan';
      const lender = 'Example Bank';
      final terms = {
        'loan_type': 'personal',
        'loan_amount': '200000.0',
        'tenure_months': '36'
      };
      final requests = <Map<String, dynamic>>[];
      SchemeRecommendationResponse cards(String query, String verdict) {
        final params = Uri.splitQueryString(query);
        return SchemeRecommendationResponse.fromJson({
          'verdict': verdict,
          'schemes': [
            if (params['loan_type'] == 'personal')
              {
                'product_name': product,
                'institution': lender,
                'interest_rate_min': 10,
                'interest_rate_max': ranged ? 12 : 10,
                if (params['tenure_months'] != null) ...{
                  'emi': ranged ? 6642.86 : 6453.44,
                  if (ranged) 'emi_at_min_rate': 6453.44,
                },
              }
          ],
        });
      }

      final container = ProviderContainer(overrides: [
        authProvider.overrideWith((ref) => TestAuth()),
        loanCapacityProvider
            .overrideWith((ref) async => LoanCapacityResponse.fromJson({
                  'scenarios': [
                    {'tenure_months': 36}
                  ],
                })),
        schemeCatalogueProvider
            .overrideWith((ref, query) async => cards(query, 'catalogue')),
        allSchemesProvider.overrideWith((ref, query) async {
          expect(Uri.splitQueryString(query), terms);
          return cards(query, 'recommended');
        }),
        loanAssessmentProvider.overrideWith((ref, params) async {
          requests.add(params);
          return LoanAssessResponse.fromJson({
            'verdict': 'recommended',
            'evidence': <String, dynamic>{},
            'emi': ranged ? 6642.86 : 6453.44,
            if (ranged) 'emi_at_min_rate': 6453.44,
          });
        }),
      ]);
      addTearDown(container.dispose);
      final router = container.read(routerProvider)..go('/loans');
      await tester.pumpWidget(UncontrolledProviderScope(
        container: container,
        child: MaterialApp.router(routerConfig: router),
      ));
      await tester.pumpAndSettle();
      Future<void> tap(Finder target) async {
        await tester.ensureVisible(target);
        await tester.tap(target);
        await tester.pumpAndSettle();
      }

      await tap(find.text('All Loans').first);
      await tap(find.text('Personal Loan').last);
      await tap(find.byType(DropdownButton<double>));
      await tap(find.text(formatINR(200000)).last);
      await tap(find.byType(DropdownButton<int>));
      await tap(find.text('36 months').last);
      if (ranged) await tap(find.text('Check affordability'));
      final emiText = ranged ? '₹6,453 at 10.0% · ₹6,643 at 12.0%' : '₹6,453';
      expect(find.text(emiText), findsOneWidget);
      await tap(find.text('Assess this loan'));
      expect(find.text(product), findsOneWidget);
      expect(find.text(lender), findsOneWidget);
      final fields = tester.widgetList<TextField>(find.byType(TextField));
      expect(fields.map((f) => num.parse(f.controller!.text)),
          [200000, ranged ? 12 : 10, 36]);
      await tap(find.text('Assess Affordability'));
      expect(requests.single, {
        'loan_amount': 200000,
        'tenure_months': 36,
        'annual_interest_rate': ranged ? 12 : 10,
        if (ranged) 'annual_interest_rate_min': 10,
      });
      expect(find.text('Estimated EMI: $emiText.'), findsOneWidget);
      await tap(find.byTooltip('Back'));
      expect(find.text(product), findsOneWidget);
      expect(find.text('Browse all schemes'),
          ranged ? findsOneWidget : findsNothing);
      expect(
          tester
              .widget<DropdownButton<double>>(
                  find.byType(DropdownButton<double>))
              .value,
          200000);
      expect(
          tester
              .widget<DropdownButton<int>>(find.byType(DropdownButton<int>))
              .value,
          36);
      expect(
          find.byWidgetPredicate(
              (w) => w is DropdownButton<String> && w.value == 'personal'),
          findsOneWidget);
      await tap(find.text('Assess a Specific Loan'));
      expect(find.text('Check Affordability'), findsOneWidget);
      for (final field
          in tester.widgetList<TextField>(find.byType(TextField))) {
        expect(field.controller!.text, isEmpty);
      }
    });
  }

  for (final kind in ['starting', 'unpublished', 'manual']) {
    testWidgets('$kind assessment uses only the displayed assumptions',
        (tester) async {
      final requests = <Map<String, dynamic>>[];
      await tester.pumpWidget(ProviderScope(
        overrides: [
          loanAssessmentProvider.overrideWith((ref, params) async {
            requests.add(params);
            return LoanAssessResponse.fromJson({
              'emi': 6453.44,
              'verdict': 'insufficient_data',
              'message': 'More history required.',
            });
          }),
        ],
        child: MaterialApp(
            home: LoanAssessmentScreen(
          productTerms: kind == 'manual'
              ? null
              : {
                  'institution': 'Test Bank',
                  'product_name': 'Personal loan',
                  'loan_amount': 200000,
                  'tenure_months': 36,
                  if (kind == 'starting') 'interest_rate_min': 10,
                },
        )),
      ));
      final fields = find.byType(TextField);
      final rate = tester.widget<TextField>(fields.at(1));
      if (kind == 'manual') {
        for (final field in tester.widgetList<TextField>(fields)) {
          expect(field.controller!.text, isEmpty);
        }
        await tester.enterText(fields.first, '200000');
        await tester.enterText(fields.last, '36');
      }
      final submit = find.text('Assess Affordability');
      if (kind == 'starting') {
        expect(tester.widget<TextField>(find.byType(TextField).at(1)).readOnly,
            isTrue);
        expect(double.parse(rate.controller!.text), 10);
      } else {
        expect(rate.controller!.text, isEmpty);
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        expect(requests, isEmpty);
        await tester.enterText(fields.at(1), '10');
        await tester.pumpAndSettle();
      }
      await tester.ensureVisible(submit);
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(requests.single, {
        'loan_amount': 200000,
        'annual_interest_rate': 10,
        'tenure_months': 36
      });
      final label = switch (kind) {
        'starting' => 'Starting EMI estimate',
        'unpublished' => 'EMI using your illustrative rate',
        _ => 'Your estimated EMI is',
      };
      expect(find.textContaining(RegExp('$label.*6,453')), findsOneWidget);
    });
  }

  testWidgets('keeps matching products visible above an affordability warning',
      (tester) async {
    final queries = <String>[];
    final catalogueTypes = <String>[];
    await tester.pumpWidget(ProviderScope(
      overrides: [
        loanCapacityProvider.overrideWith((ref) async => null),
        schemeCatalogueProvider.overrideWith((ref, query) async {
          catalogueTypes.add(Uri.splitQueryString(query)['loan_type']!);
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

  testWidgets(
      'session restoration and a rejected session never show an empty catalogue',
      (tester) async {
    final token = StateProvider<String?>((ref) => null);
    final container = ProviderContainer(overrides: [
      loanCapacityProvider.overrideWith((ref) async => null),
      authSessionTokenProvider.overrideWith((ref) => ref.watch(token)),
      apiClientProvider.overrideWithValue(_ExpiredSessionClient()),
    ]);
    addTearDown(container.dispose);
    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: const MaterialApp(home: LoansScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.text('No loan schemes available'), findsNothing);
    expect(find.text('Sign in again'), findsNothing);

    container.read(token.notifier).state = 'expired-test-session';
    await tester.pumpAndSettle();
    expect(find.text('Your session has expired. Please sign in again.'),
        findsOneWidget);
    expect(find.text('Sign in again'), findsOneWidget);
    expect(find.text('Retry'), findsNothing);
    expect(find.text('No loan schemes available'), findsNothing);
  });

  test('a missing schemes list is an invalid response', () {
    expect(
        () => SchemeRecommendationResponse.fromJson({}), throwsFormatException);
  });

  testWidgets(
      'Retry keeps the personal loan filters through service and network errors',
      (tester) async {
    final queries = <String>[];
    final failures = [
      const ServerException('Server error. Please try again later.',
          statusCode: 503),
      const NetworkException(),
    ];
    await tester.pumpWidget(ProviderScope(
      overrides: [
        loanCapacityProvider.overrideWith((ref) async => null),
        schemeCatalogueProvider.overrideWith((ref, type) async =>
            SchemeRecommendationResponse.fromJson(
                {'verdict': 'catalogue', 'schemes': []})),
        allSchemesProvider.overrideWith((ref, query) async {
          queries.add(query);
          if (queries.length <= failures.length) {
            throw failures[queries.length - 1];
          }
          return SchemeRecommendationResponse.fromJson({
            'schemes': [],
            'verdict': 'no_matching_schemes',
            'synthesis': 'No schemes match these terms.',
          });
        }),
      ],
      child: const MaterialApp(home: LoansScreen()),
    ));
    await tester.pumpAndSettle();

    Future<void> tap(Finder target) async {
      await tester.ensureVisible(target);
      await tester.tap(target);
      await tester.pumpAndSettle();
    }

    await tap(find.text('All Loans').first);
    await tap(find.text('Personal Loan').last);
    await tap(find.byType(DropdownButton<double>));
    await tap(find.text(formatINR(200000)).last);
    await tap(find.byType(DropdownButton<int>));
    await tap(find.text('36 months').last);
    await tap(find.text('Check affordability'));

    for (final failure in failures) {
      expect(find.textContaining(failure.message), findsOneWidget);
      expect(find.text('Sign in again'), findsNothing);
      expect(find.text('No matching loan schemes'), findsNothing);
      await tap(find.text('Retry'));
    }

    expect(queries, hasLength(3));
    expect(queries.toSet(), hasLength(1));
    final params = Uri.splitQueryString(queries.first);
    expect(params['loan_type'], 'personal');
    expect(double.parse(params['loan_amount']!), 200000);
    expect(params['tenure_months'], '36');
    expect(find.text('No matching loan schemes'), findsOneWidget);
    expect(find.text('No schemes match these terms.'), findsOneWidget);
    expect(find.text('Retry'), findsNothing);
    expect(find.text('Sign in again'), findsNothing);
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
            SchemeRecommendationResponse.fromJson(
                {'verdict': 'catalogue', 'schemes': []})),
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

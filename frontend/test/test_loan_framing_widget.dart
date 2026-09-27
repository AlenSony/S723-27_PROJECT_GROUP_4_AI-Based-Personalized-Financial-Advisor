import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:frontend/features/loan_based_recommendation_agent/models/loan_assessment.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loan_assessment_screen.dart';

/// Helper to wrap a widget in the required providers and router context.
Widget _wrapWithApp(Widget child) {
  return ProviderScope(
    child: MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(child: child),
      ),
    ),
  );
}

void main() {
  group('FramingOut model', () {
    test('parses JSON with framing data correctly', () {
      final json = {
        'framing_hint': 'Some framing hint text',
        'risk_category_used': 'Conservative',
        'risk_profile_available': true,
      };
      final framing = FramingOut.fromJson(json);

      expect(framing.framingHint, 'Some framing hint text');
      expect(framing.riskCategoryUsed, 'Conservative');
      expect(framing.riskProfileAvailable, true);
    });

    test('handles missing framing data gracefully', () {
      final json = <String, dynamic>{};
      final framing = FramingOut.fromJson(json);

      expect(framing.framingHint, '');
      expect(framing.riskCategoryUsed, 'Moderate');
      expect(framing.riskProfileAvailable, false);
    });
  });

  group('LoanAssessResponse with framing', () {
    test('parses response with framing field', () {
      final json = {
        'emi': 21247.04,
        'foir': 0.20,
        'disposable_income_after_loan': 50000.0,
        'verdict': 'recommended',
        'evidence': {
          'monthly_reliable_income': 100000.0,
          'existing_fixed_obligations': 10000.0,
          'hypothetical_emi': 10000.0,
          'essential_expense': 30000.0,
          'foir': 0.20,
          'disposable_income_after_loan': 50000.0,
        },
        'disclaimer': 'This is an affordability estimate.',
        'framing': {
          'framing_hint': 'State plainly that this loan looks affordable.',
          'risk_category_used': 'Moderate',
          'risk_profile_available': true,
        },
      };
      final response = LoanAssessResponse.fromJson(json);

      expect(response.framing, isNotNull);
      expect(response.framing!.framingHint,
          'State plainly that this loan looks affordable.');
      expect(response.framing!.riskCategoryUsed, 'Moderate');
      expect(response.framing!.riskProfileAvailable, true);
      // Existing fields unchanged
      expect(response.verdict, 'recommended');
      expect(response.emi, 21247.04);
    });

    test('parses response without framing field (backward compat)', () {
      final json = {
        'emi': 21247.04,
        'foir': 0.20,
        'disposable_income_after_loan': 50000.0,
        'verdict': 'recommended',
        'disclaimer': 'This is an affordability estimate.',
      };
      final response = LoanAssessResponse.fromJson(json);

      expect(response.framing, isNull);
      expect(response.verdict, 'recommended');
    });

    test('framing with risk_profile_available=false', () {
      final json = {
        'emi': 10000.0,
        'foir': 0.41,
        'disposable_income_after_loan': 39000.0,
        'verdict': 'consider_with_caution',
        'disclaimer': 'Disclaimer text.',
        'framing': {
          'framing_hint': 'Present this as a balanced assessment.',
          'risk_category_used': 'Moderate',
          'risk_profile_available': false,
        },
      };
      final response = LoanAssessResponse.fromJson(json);

      expect(response.framing, isNotNull);
      expect(response.framing!.riskProfileAvailable, false);
    });
  });
}

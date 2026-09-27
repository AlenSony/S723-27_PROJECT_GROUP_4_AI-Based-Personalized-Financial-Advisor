import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:frontend/features/risk_profile/models/risk_profile.dart';
import 'package:frontend/features/risk_profile/widgets/risk_profile_summary_card.dart';

void main() {
  final baseProfile = RiskProfile(
    userId: 'user123',
    toleranceResponses: {},
    questionnaireVersion: 'v1',
    toleranceScore: 20,
    toleranceCategory: 'Aggressive',
    capacityCategory: 'Conservative',
    factorBreakdown: const FactorBreakdown(
      incomeStability: 'Aggressive',
      debtBurden: 'Conservative',
      emergencyFund: 'Conservative',
      disposableIncome: 'Moderate',
    ),
    evidence: {},
    finalCategory: 'Conservative',
    mismatch: true,
    usedToleranceOnly: false,
    computedAt: DateTime.now().subtract(const Duration(days: 30)),
    nextReassessmentDue: DateTime.now().add(const Duration(days: 150)),
  );

  testWidgets('RiskProfileSummaryCard renders mismatch callout ONLY when mismatch is true',
      (WidgetTester tester) async {
    // 1. Mismatch is TRUE
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: RiskProfileSummaryCard(
                profileOverride: baseProfile,
              ),
            ),
          ),
        ),
      ),
    );

    // Mismatch explanation callout text should be present
    expect(find.textContaining('You indicated comfort with higher risk'), findsOneWidget);

    // 2. Mismatch is FALSE
    final matchingProfile = RiskProfile(
      userId: 'user123',
      toleranceResponses: {},
      questionnaireVersion: 'v1',
      toleranceScore: 15,
      toleranceCategory: 'Moderate',
      capacityCategory: 'Moderate',
      factorBreakdown: const FactorBreakdown(
        incomeStability: 'Moderate',
        debtBurden: 'Moderate',
        emergencyFund: 'Moderate',
        disposableIncome: 'Moderate',
      ),
      evidence: {},
      finalCategory: 'Moderate',
      mismatch: false,
      usedToleranceOnly: false,
      computedAt: DateTime.now().subtract(const Duration(days: 30)),
      nextReassessmentDue: DateTime.now().add(const Duration(days: 150)),
    );

    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: RiskProfileSummaryCard(
                profileOverride: matchingProfile,
              ),
            ),
          ),
        ),
      ),
    );

    // Mismatch explanation callout text should NOT be present
    expect(find.textContaining('You indicated comfort with higher risk'), findsNothing);
    expect(find.textContaining('stated preference is'), findsNothing);
  });

  testWidgets('RiskProfileSummaryCard renders reassessment prompt ONLY when next_reassessment_due has passed',
      (WidgetTester tester) async {
    // 1. Reassessment due is in the PAST (expired)
    final expiredProfile = RiskProfile(
      userId: 'user123',
      toleranceResponses: {},
      questionnaireVersion: 'v1',
      toleranceScore: 15,
      toleranceCategory: 'Moderate',
      capacityCategory: 'Moderate',
      factorBreakdown: const FactorBreakdown(
        incomeStability: 'Moderate',
        debtBurden: 'Moderate',
        emergencyFund: 'Moderate',
        disposableIncome: 'Moderate',
      ),
      evidence: {},
      finalCategory: 'Moderate',
      mismatch: false,
      usedToleranceOnly: false,
      computedAt: DateTime.now().subtract(const Duration(days: 200)),
      nextReassessmentDue: DateTime.now().subtract(const Duration(days: 18)),
    );

    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: RiskProfileSummaryCard(
                profileOverride: expiredProfile,
              ),
            ),
          ),
        ),
      ),
    );

    expect(
      find.textContaining('Your risk profile may be out of date'),
      findsOneWidget,
    );
    expect(find.text('Retake'), findsOneWidget);

    // 2. Reassessment due is in the FUTURE (not expired)
    final freshProfile = RiskProfile(
      userId: 'user123',
      toleranceResponses: {},
      questionnaireVersion: 'v1',
      toleranceScore: 15,
      toleranceCategory: 'Moderate',
      capacityCategory: 'Moderate',
      factorBreakdown: const FactorBreakdown(
        incomeStability: 'Moderate',
        debtBurden: 'Moderate',
        emergencyFund: 'Moderate',
        disposableIncome: 'Moderate',
      ),
      evidence: {},
      finalCategory: 'Moderate',
      mismatch: false,
      usedToleranceOnly: false,
      computedAt: DateTime.now().subtract(const Duration(days: 10)),
      nextReassessmentDue: DateTime.now().add(const Duration(days: 172)),
    );

    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: RiskProfileSummaryCard(
                profileOverride: freshProfile,
              ),
            ),
          ),
        ),
      ),
    );

    expect(
      find.textContaining('Your risk profile may be out of date'),
      findsNothing,
    );
  });

  test('RiskProfile.fromJson correctly handles floating point tolerance_score (e.g. 41.18)', () {
    final json = {
      'user_id': 'user_123',
      'tolerance_responses': {'q1': 'opt_a'},
      'questionnaire_version': 'v1',
      'tolerance_raw_score': 27,
      'tolerance_score': 41.18,
      'tolerance_category': 'Moderate',
      'capacity_score': 55.5,
      'capacity_category': 'Moderate',
      'factor_breakdown': {
        'income_stability': 'Moderate',
        'debt_burden': 'Moderate',
        'emergency_fund': 'Conservative',
        'disposable_income': 'Moderate',
      },
      'evidence': {},
      'final_risk_score': 48.34,
      'final_category': 'Moderate',
      'mismatch': false,
      'used_tolerance_only': false,
      'llm_explanation': 'Your risk profile is Moderate.',
      'computed_at': '2026-09-27T10:00:00.000Z',
      'next_reassessment_due': '2027-03-27T10:00:00.000Z',
    };

    final profile = RiskProfile.fromJson(json);
    expect(profile.toleranceScore, 41.18);
    expect(profile.toleranceRawScore, 27);
    expect(profile.capacityScore, 55.5);
    expect(profile.finalRiskScore, 48.34);
    expect(profile.llmExplanation, 'Your risk profile is Moderate.');
  });
}

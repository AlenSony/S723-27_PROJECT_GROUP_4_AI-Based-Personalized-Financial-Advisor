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
}

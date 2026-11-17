import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/risk_profile/models/risk_profile.dart';
import 'package:frontend/features/risk_profile/models/tolerance_question.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';
import 'package:frontend/features/risk_profile/screens/risk_questionnaire_screen.dart';

class RecordingRiskProfile extends RiskProfileNotifier {
  RecordingRiskProfile(super.ref);
  Map<String, String>? submitted;
  Map<String, dynamic>? declaration;

  @override
  Future<void> loadProfile() async {
    state = AsyncValue.data(RiskProfileMeResponse(
        hasProfile: true,
        profile: RiskProfile.fromJson({
          'user_id': 'owner',
          'financial_declaration': {
            'monthly_income': 100000,
            'essential_expenses': 30000,
            'monthly_emi': 10000,
            'liquid_savings': 0,
            'age': 28,
            'employment_type': 'private',
          },
          'tolerance_responses': <String, String>{},
        })));
  }

  @override
  Future<RiskProfile> submitAssessment({
    Map<String, dynamic>? financialDeclaration,
    List<Map<String, dynamic>>? goals,
    Map<String, String> responses = const {},
  }) async {
    submitted = Map.of(responses);
    declaration = financialDeclaration;
    // Keep this test on the form without navigating or making an HTTP request.
    throw Exception('Submission captured');
  }
}

void main() {
  testWidgets(
      'all attitude answers are required and submitted from the third step',
      (tester) async {
    final questionnaire = QuestionnaireResponse(
      version: 'grable_lytton_adapted_v3',
      questions: List.generate(
          7,
          (i) => ToleranceQuestion(
                id: 'q$i',
                text: 'Attitude question $i',
                options: [
                  ToleranceOption(id: 'low', text: 'Choose low $i'),
                  ToleranceOption(id: 'high', text: 'Choose high $i')
                ],
              )),
    );
    late RecordingRiskProfile recording;
    await tester.pumpWidget(ProviderScope(
      overrides: [
        riskQuestionnaireProvider.overrideWith((ref) async => questionnaire),
        riskProfileProvider
            .overrideWith((ref) => recording = RecordingRiskProfile(ref)),
      ],
      child: const MaterialApp(home: RiskQuestionnaireScreen()),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.text('3. Attitude'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Submit Assessment'));
    await tester.pumpAndSettle();
    expect(recording.submitted, isNull);
    expect(find.textContaining('Please answer all risk tolerance'),
        findsOneWidget);

    for (var i = 0; i < 7; i++) {
      final option = find.text('Choose high $i');
      await tester.ensureVisible(option);
      await tester.tap(option);
      await tester.pump();
    }
    await tester.tap(find.text('Submit Assessment'));
    await tester.pumpAndSettle();
    expect(recording.submitted, {for (var i = 0; i < 7; i++) 'q$i': 'high'});
    expect(recording.declaration?['liquid_savings'], 0);
    expect(find.textContaining('Submission captured'), findsOneWidget);
  });

  test('absent tolerance is displayed as unassessed instead of Moderate', () {
    final profile = RiskProfile.fromJson({
      'user_id': 'owner',
      'tolerance_score': null,
      'tolerance_category': null
    });
    expect(profile.toleranceResponses, isEmpty);
    expect(profile.toleranceCategory, 'Not assessed');
  });
}

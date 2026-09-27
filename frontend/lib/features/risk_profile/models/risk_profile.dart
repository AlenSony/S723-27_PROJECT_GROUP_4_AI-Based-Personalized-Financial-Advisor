/// Models for the computed user risk profile.

class FactorBreakdown {
  final String incomeStability;
  final String debtBurden;
  final String emergencyFund;
  final String disposableIncome;

  const FactorBreakdown({
    required this.incomeStability,
    required this.debtBurden,
    required this.emergencyFund,
    required this.disposableIncome,
  });

  factory FactorBreakdown.fromJson(Map<String, dynamic> json) {
    return FactorBreakdown(
      incomeStability: json['income_stability']?.toString() ?? 'insufficient_data',
      debtBurden: json['debt_burden']?.toString() ?? 'insufficient_data',
      emergencyFund: json['emergency_fund']?.toString() ?? 'insufficient_data',
      disposableIncome: json['disposable_income']?.toString() ?? 'insufficient_data',
    );
  }

  Map<String, dynamic> toJson() => {
        'income_stability': incomeStability,
        'debt_burden': debtBurden,
        'emergency_fund': emergencyFund,
        'disposable_income': disposableIncome,
      };
}

class RiskProfile {
  final String userId;
  final Map<String, String> toleranceResponses;
  final String questionnaireVersion;
  final double toleranceScore;
  final int? toleranceRawScore;
  final String toleranceCategory;
  final double? capacityScore;
  final String capacityCategory;
  final FactorBreakdown factorBreakdown;
  final Map<String, dynamic> evidence;
  final double? finalRiskScore;
  final String finalCategory;
  final bool mismatch;
  final bool usedToleranceOnly;
  final String? llmExplanation;
  final DateTime computedAt;
  final DateTime nextReassessmentDue;

  const RiskProfile({
    required this.userId,
    required this.toleranceResponses,
    required this.questionnaireVersion,
    required this.toleranceScore,
    this.toleranceRawScore,
    required this.toleranceCategory,
    this.capacityScore,
    required this.capacityCategory,
    required this.factorBreakdown,
    required this.evidence,
    this.finalRiskScore,
    required this.finalCategory,
    required this.mismatch,
    required this.usedToleranceOnly,
    this.llmExplanation,
    required this.computedAt,
    required this.nextReassessmentDue,
  });

  /// Whether the 6-month reassessment interval has elapsed.
  bool get isReassessmentDue => DateTime.now().toUtc().isAfter(nextReassessmentDue);

  factory RiskProfile.fromJson(Map<String, dynamic> json) {
    final responsesRaw = (json['tolerance_responses'] as Map?)?.cast<String, dynamic>() ?? {};
    final responses = responsesRaw.map((k, v) => MapEntry(k, v.toString()));

    final factorBreakdownRaw =
        (json['factor_breakdown'] as Map?)?.cast<String, dynamic>() ?? {};
    final evidenceRaw = (json['evidence'] as Map?)?.cast<String, dynamic>() ?? {};

    return RiskProfile(
      userId: json['user_id']?.toString() ?? '',
      toleranceResponses: responses,
      questionnaireVersion: json['questionnaire_version'] as String? ?? 'v1',
      toleranceScore: (json['tolerance_score'] as num?)?.toDouble() ?? 0.0,
      toleranceRawScore: (json['tolerance_raw_score'] as num?)?.toInt(),
      toleranceCategory: json['tolerance_category'] as String? ?? 'Moderate',
      capacityScore: (json['capacity_score'] as num?)?.toDouble(),
      capacityCategory: json['capacity_category'] as String? ?? 'insufficient_data',
      factorBreakdown: FactorBreakdown.fromJson(factorBreakdownRaw),
      evidence: evidenceRaw,
      finalRiskScore: (json['final_risk_score'] as num?)?.toDouble(),
      finalCategory: json['final_category'] as String? ?? 'Moderate',
      mismatch: json['mismatch'] as bool? ?? false,
      usedToleranceOnly: json['used_tolerance_only'] as bool? ?? false,
      llmExplanation: json['llm_explanation'] as String?,
      computedAt: json['computed_at'] != null
          ? DateTime.parse(json['computed_at'] as String)
          : DateTime.now(),
      nextReassessmentDue: json['next_reassessment_due'] != null
          ? DateTime.parse(json['next_reassessment_due'] as String)
          : DateTime.now().add(const Duration(days: 182)),
    );
  }

  Map<String, dynamic> toJson() => {
        'user_id': userId,
        'tolerance_responses': toleranceResponses,
        'questionnaire_version': questionnaireVersion,
        'tolerance_score': toleranceScore,
        if (toleranceRawScore != null) 'tolerance_raw_score': toleranceRawScore,
        'tolerance_category': toleranceCategory,
        if (capacityScore != null) 'capacity_score': capacityScore,
        'capacity_category': capacityCategory,
        'factor_breakdown': factorBreakdown.toJson(),
        'evidence': evidence,
        if (finalRiskScore != null) 'final_risk_score': finalRiskScore,
        'final_category': finalCategory,
        'mismatch': mismatch,
        'used_tolerance_only': usedToleranceOnly,
        if (llmExplanation != null) 'llm_explanation': llmExplanation,
        'computed_at': computedAt.toIso8601String(),
        'next_reassessment_due': nextReassessmentDue.toIso8601String(),
      };
}

class RiskProfileMeResponse {
  final bool hasProfile;
  final RiskProfile? profile;

  const RiskProfileMeResponse({
    required this.hasProfile,
    this.profile,
  });

  factory RiskProfileMeResponse.fromJson(Map<String, dynamic> json) {
    return RiskProfileMeResponse(
      hasProfile: json['has_profile'] as bool? ?? false,
      profile: json['profile'] != null
          ? RiskProfile.fromJson(json['profile'] as Map<String, dynamic>)
          : null,
    );
  }
}

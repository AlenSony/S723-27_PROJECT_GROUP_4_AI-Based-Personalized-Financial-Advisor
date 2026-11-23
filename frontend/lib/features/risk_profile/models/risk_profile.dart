/// Models for the computed user risk profile.
library;

import 'tolerance_question.dart';

class FactorBreakdown {
  final String incomeStability;
  final String debtRatio;
  final String savingsBuffer;
  final String expenseRatio;

  const FactorBreakdown({
    required this.incomeStability,
    String? debtRatio,
    String? savingsBuffer,
    String? expenseRatio,
    String? debtBurden,
    String? emergencyFund,
    String? disposableIncome,
  })  : debtRatio = debtRatio ?? debtBurden ?? 'insufficient_data',
        savingsBuffer = savingsBuffer ?? emergencyFund ?? 'insufficient_data',
        expenseRatio = expenseRatio ?? disposableIncome ?? 'insufficient_data';

  // Backward compatibility getters for legacy screens
  String get debtBurden => debtRatio;
  String get emergencyFund => savingsBuffer;
  String get disposableIncome => expenseRatio;

  factory FactorBreakdown.fromJson(Map<String, dynamic> json) {
    return FactorBreakdown(
      incomeStability:
          json['income_stability']?.toString() ?? 'insufficient_data',
      debtRatio: (json['debt_ratio'] ?? json['debt_burden'])?.toString() ??
          'insufficient_data',
      savingsBuffer:
          (json['savings_buffer'] ?? json['emergency_fund'])?.toString() ??
              'insufficient_data',
      expenseRatio:
          (json['expense_ratio'] ?? json['disposable_income'])?.toString() ??
              'insufficient_data',
    );
  }

  Map<String, dynamic> toJson() => {
        'income_stability': incomeStability,
        'debt_ratio': debtRatio,
        'savings_buffer': savingsBuffer,
        'expense_ratio': expenseRatio,
        'debt_burden': debtRatio,
        'emergency_fund': savingsBuffer,
        'disposable_income': expenseRatio,
      };
}

class RiskProfile {
  final String userId;
  final Map<String, String> toleranceResponses;
  final Map<String, dynamic>? financialDeclaration;
  final List<GoalItemData> goals;
  final String questionnaireVersion;
  final double toleranceScore;
  final int? toleranceRawScore;
  final String toleranceCategory;
  final double? capacityScore;
  final String capacityCategory;
  final FactorBreakdown factorBreakdown;
  final Map<String, double?> factorScores;
  final String confidence;
  final Map<String, String> dataSource;
  final Map<String, dynamic>? declarationDiscrepancy;
  final String bindingConstraint;
  final Map<String, dynamic> evidence;
  final Map<String, dynamic> guidance;
  final double? finalRiskScore;
  final String finalCategory;
  final bool mismatch;
  final bool usedToleranceOnly;
  final String? llmExplanation;
  final DateTime computedAt;
  final DateTime? updatedAt;
  final DateTime nextReassessmentDue;
  final bool needsReassessment;

  const RiskProfile({
    required this.userId,
    required this.toleranceResponses,
    this.financialDeclaration,
    this.goals = const [],
    required this.questionnaireVersion,
    required this.toleranceScore,
    this.toleranceRawScore,
    required this.toleranceCategory,
    this.capacityScore,
    required this.capacityCategory,
    required this.factorBreakdown,
    this.factorScores = const {},
    this.confidence = 'medium',
    this.dataSource = const {},
    this.declarationDiscrepancy,
    this.bindingConstraint = 'none',
    required this.evidence,
    this.guidance = const {},
    this.finalRiskScore,
    required this.finalCategory,
    required this.mismatch,
    required this.usedToleranceOnly,
    this.llmExplanation,
    required this.computedAt,
    this.updatedAt,
    required this.nextReassessmentDue,
    this.needsReassessment = false,
  });

  /// Whether the 6-month reassessment interval has elapsed or profile needs reassessment.
  bool get isReassessmentDue =>
      needsReassessment || DateTime.now().toUtc().isAfter(nextReassessmentDue);

  factory RiskProfile.fromJson(Map<String, dynamic> json) {
    final responsesRaw =
        (json['tolerance_responses'] as Map?)?.cast<String, dynamic>() ?? {};
    final responses = responsesRaw.map((k, v) => MapEntry(k, v.toString()));

    final factorBreakdownRaw =
        (json['factor_breakdown'] as Map?)?.cast<String, dynamic>() ?? {};
    final evidenceRaw =
        (json['evidence'] as Map?)?.cast<String, dynamic>() ?? {};

    final factorScoresRaw =
        (json['factor_scores'] as Map?)?.cast<String, dynamic>() ?? {};
    final factorScores = factorScoresRaw.map(
      (k, v) => MapEntry(k, (v as num?)?.toDouble()),
    );

    final dataSourceRaw =
        (json['data_source'] as Map?)?.cast<String, dynamic>() ?? {};
    final dataSource = dataSourceRaw.map((k, v) => MapEntry(k, v.toString()));

    final goalsRaw = (json['goals'] as List<dynamic>?) ?? [];
    final goals = goalsRaw
        .map((g) => GoalItemData.fromJson(Map<String, dynamic>.from(g as Map)))
        .toList();

    return RiskProfile(
      userId: json['user_id']?.toString() ?? '',
      toleranceResponses: responses,
      financialDeclaration: json['financial_declaration'] != null
          ? Map<String, dynamic>.from(json['financial_declaration'] as Map)
          : null,
      goals: goals,
      questionnaireVersion: json['questionnaire_version'] as String? ??
          'grable_lytton_adapted_v2',
      toleranceScore: (json['tolerance_score'] as num?)?.toDouble() ?? 0.0,
      toleranceRawScore: (json['tolerance_raw_score'] as num?)?.toInt(),
      toleranceCategory:
          json['tolerance_category'] as String? ?? 'Not assessed',
      capacityScore: (json['capacity_score'] as num?)?.toDouble(),
      capacityCategory:
          json['capacity_category'] as String? ?? 'insufficient_data',
      factorBreakdown: FactorBreakdown.fromJson(factorBreakdownRaw),
      factorScores: factorScores,
      confidence: json['confidence'] as String? ?? 'medium',
      dataSource: dataSource,
      declarationDiscrepancy: json['declaration_discrepancy'] != null
          ? Map<String, dynamic>.from(json['declaration_discrepancy'] as Map)
          : null,
      bindingConstraint: json['binding_constraint'] as String? ?? 'none',
      evidence: evidenceRaw,
      guidance: (json['guidance'] as Map?)?.cast<String, dynamic>() ?? {},
      finalRiskScore: (json['final_risk_score'] as num?)?.toDouble(),
      finalCategory: json['final_category'] as String? ?? 'Moderate',
      mismatch: json['mismatch'] as bool? ?? false,
      usedToleranceOnly: json['used_tolerance_only'] as bool? ?? false,
      llmExplanation: json['llm_explanation'] as String?,
      computedAt: json['computed_at'] != null
          ? DateTime.parse(json['computed_at'] as String)
          : DateTime.now(),
      updatedAt: json['updated_at'] != null
          ? DateTime.parse(json['updated_at'] as String)
          : null,
      nextReassessmentDue: json['next_reassessment_due'] != null
          ? DateTime.parse(json['next_reassessment_due'] as String)
          : DateTime.now().add(const Duration(days: 182)),
      needsReassessment: json['needs_reassessment'] as bool? ?? false,
    );
  }

  Map<String, dynamic> toJson() => {
        'user_id': userId,
        'tolerance_responses': toleranceResponses,
        if (financialDeclaration != null)
          'financial_declaration': financialDeclaration,
        'goals': goals.map((g) => g.toJson()).toList(),
        'questionnaire_version': questionnaireVersion,
        'tolerance_score': toleranceScore,
        if (toleranceRawScore != null) 'tolerance_raw_score': toleranceRawScore,
        'tolerance_category': toleranceCategory,
        if (capacityScore != null) 'capacity_score': capacityScore,
        'capacity_category': capacityCategory,
        'factor_breakdown': factorBreakdown.toJson(),
        'factor_scores': factorScores,
        'confidence': confidence,
        'data_source': dataSource,
        if (declarationDiscrepancy != null)
          'declaration_discrepancy': declarationDiscrepancy,
        'binding_constraint': bindingConstraint,
        'evidence': evidence,
        if (finalRiskScore != null) 'final_risk_score': finalRiskScore,
        'final_category': finalCategory,
        'mismatch': mismatch,
        'used_tolerance_only': usedToleranceOnly,
        if (llmExplanation != null) 'llm_explanation': llmExplanation,
        'computed_at': computedAt.toIso8601String(),
        if (updatedAt != null) 'updated_at': updatedAt!.toIso8601String(),
        'next_reassessment_due': nextReassessmentDue.toIso8601String(),
        'needs_reassessment': needsReassessment,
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

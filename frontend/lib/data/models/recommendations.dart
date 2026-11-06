/// Data models for the Personalized Investment Recommendations module.
///
/// Mirrors the backend Pydantic models in app/models/recommendations.py.
/// All optional fields use Dart's nullable types (T?) — never substitute
/// null with zero, empty string, or fabricated values.

// ignore_for_file: non_constant_identifier_names

class SurplusInfo {
  final double monthlySurplus;
  final String emergencyFundStatus;
  final double? emergencyMonthsCovered;
  final bool sufficientData;
  final List<String> constraintsApplied;

  const SurplusInfo({
    required this.monthlySurplus,
    required this.emergencyFundStatus,
    this.emergencyMonthsCovered,
    required this.sufficientData,
    required this.constraintsApplied,
  });

  factory SurplusInfo.fromJson(Map<String, dynamic> json) {
    return SurplusInfo(
      monthlySurplus: (json['monthly_surplus'] as num?)?.toDouble() ?? 0.0,
      emergencyFundStatus: json['emergency_fund_status'] as String? ?? 'unknown',
      emergencyMonthsCovered:
          (json['emergency_months_covered'] as num?)?.toDouble(),
      sufficientData: json['sufficient_data'] as bool? ?? false,
      constraintsApplied: (json['constraints_applied'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
    );
  }
}

class RegimeInfo {
  final String regime;
  final String confidence;
  final String description;

  const RegimeInfo({
    required this.regime,
    required this.confidence,
    required this.description,
  });

  factory RegimeInfo.fromJson(Map<String, dynamic> json) {
    return RegimeInfo(
      regime: json['regime'] as String? ?? 'Uncertain',
      confidence: json['confidence'] as String? ?? 'none',
      description: json['description'] as String? ?? '',
    );
  }
}

class AllocationBucket {
  final String assetClass;
  final double weightPct;
  final double monthlyAmount;
  final String rationale;
  final String description;

  const AllocationBucket({
    required this.assetClass,
    required this.weightPct,
    required this.monthlyAmount,
    required this.rationale,
    this.description = '',
  });

  factory AllocationBucket.fromJson(Map<String, dynamic> json) {
    return AllocationBucket(
      assetClass: json['asset_class'] as String? ?? '',
      weightPct: (json['weight_pct'] as num?)?.toDouble() ?? 0.0,
      monthlyAmount: (json['monthly_amount'] as num?)?.toDouble() ?? 0.0,
      rationale: json['rationale'] as String? ?? '',
      description: json['description'] as String? ?? '',
    );
  }
}

class AllocationInfo {
  final List<AllocationBucket> allocations;
  final double totalMonthly;
  final String regimeUsed;
  final String riskCategoryUsed;
  final List<String> constraints;

  const AllocationInfo({
    required this.allocations,
    required this.totalMonthly,
    required this.regimeUsed,
    required this.riskCategoryUsed,
    required this.constraints,
  });

  factory AllocationInfo.fromJson(Map<String, dynamic> json) {
    return AllocationInfo(
      allocations: (json['allocations'] as List<dynamic>?)
              ?.map((e) =>
                  AllocationBucket.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      totalMonthly: (json['total_monthly'] as num?)?.toDouble() ?? 0.0,
      regimeUsed: json['regime_used'] as String? ?? 'Uncertain',
      riskCategoryUsed: json['risk_category_used'] as String? ?? 'Moderate',
      constraints: (json['constraints'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
    );
  }
}

class RecommendationCandidate {
  final int rank;
  final String symbol;
  final String name;
  final double personalizedScore;
  final double? opportunityScore;
  final String suitabilityStatus;
  final List<String> suitabilityNotes;
  final String assetClassBucket;
  final double allocationForBucketPct;
  final List<String> keySignals;
  final String riskLevel;
  final String? sector;
  final double? latestPrice;
  final double? priceChangePct;

  const RecommendationCandidate({
    required this.rank,
    required this.symbol,
    required this.name,
    required this.personalizedScore,
    this.opportunityScore,
    required this.suitabilityStatus,
    required this.suitabilityNotes,
    required this.assetClassBucket,
    required this.allocationForBucketPct,
    required this.keySignals,
    this.riskLevel = 'unavailable',
    this.sector,
    this.latestPrice,
    this.priceChangePct,
  });

  factory RecommendationCandidate.fromJson(Map<String, dynamic> json) {
    return RecommendationCandidate(
      rank: json['rank'] as int? ?? 0,
      symbol: json['symbol'] as String? ?? '',
      name: json['name'] as String? ?? '',
      personalizedScore:
          (json['personalized_score'] as num?)?.toDouble() ?? 0.0,
      opportunityScore: (json['opportunity_score'] as num?)?.toDouble(),
      suitabilityStatus:
          json['suitability_status'] as String? ?? 'unavailable',
      suitabilityNotes: (json['suitability_notes'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      assetClassBucket: json['asset_class_bucket'] as String? ?? '',
      allocationForBucketPct:
          (json['allocation_for_bucket_pct'] as num?)?.toDouble() ?? 0.0,
      keySignals: (json['key_signals'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      riskLevel: json['risk_level'] as String? ?? 'unavailable',
      sector: json['sector'] as String?,
      latestPrice: (json['latest_price'] as num?)?.toDouble(),
      priceChangePct: (json['price_change_pct'] as num?)?.toDouble(),
    );
  }
}

class NonEquityGuidance {
  final String assetClass;
  final double monthlyAmount;
  final double weightPct;
  final String description;
  final String rationale;

  const NonEquityGuidance({
    required this.assetClass,
    required this.monthlyAmount,
    required this.weightPct,
    required this.description,
    this.rationale = '',
  });

  factory NonEquityGuidance.fromJson(Map<String, dynamic> json) {
    return NonEquityGuidance(
      assetClass: json['asset_class'] as String? ?? '',
      monthlyAmount: (json['monthly_amount'] as num?)?.toDouble() ?? 0.0,
      weightPct: (json['weight_pct'] as num?)?.toDouble() ?? 0.0,
      description: json['description'] as String? ?? '',
      rationale: json['rationale'] as String? ?? '',
    );
  }
}

class FramingInfo {
  final String framingHint;
  final String riskCategoryUsed;
  final bool riskProfileAvailable;

  const FramingInfo({
    required this.framingHint,
    required this.riskCategoryUsed,
    this.riskProfileAvailable = false,
  });

  factory FramingInfo.fromJson(Map<String, dynamic> json) {
    return FramingInfo(
      framingHint: json['framing_hint'] as String? ?? '',
      riskCategoryUsed: json['risk_category_used'] as String? ?? 'Moderate',
      riskProfileAvailable: json['risk_profile_available'] as bool? ?? false,
    );
  }
}

class PersonalizedRecommendationResponse {
  final String userId;
  final SurplusInfo surplus;
  final RegimeInfo regime;
  final AllocationInfo allocation;
  final List<RecommendationCandidate> recommendations;
  final List<NonEquityGuidance> nonEquityGuidance;
  final FramingInfo framing;
  final String narrative;
  final String disclaimer;
  final List<String> warnings;
  final String? generatedAt;
  final String? scanCompletedAt;
  final bool isDemoMode;
  final bool isStale;
  final bool hasRiskProfile;
  final String riskCategoryUsed;

  const PersonalizedRecommendationResponse({
    required this.userId,
    required this.surplus,
    required this.regime,
    required this.allocation,
    required this.recommendations,
    required this.nonEquityGuidance,
    required this.framing,
    required this.narrative,
    required this.disclaimer,
    required this.warnings,
    this.generatedAt,
    this.scanCompletedAt,
    this.isDemoMode = false,
    this.isStale = false,
    required this.hasRiskProfile,
    required this.riskCategoryUsed,
  });

  factory PersonalizedRecommendationResponse.fromJson(
      Map<String, dynamic> json) {
    return PersonalizedRecommendationResponse(
      userId: json['user_id'] as String? ?? '',
      surplus: SurplusInfo.fromJson(
          json['surplus'] as Map<String, dynamic>? ?? {}),
      regime:
          RegimeInfo.fromJson(json['regime'] as Map<String, dynamic>? ?? {}),
      allocation: AllocationInfo.fromJson(
          json['allocation'] as Map<String, dynamic>? ?? {}),
      recommendations: (json['recommendations'] as List<dynamic>?)
              ?.map((e) =>
                  RecommendationCandidate.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      nonEquityGuidance: (json['non_equity_guidance'] as List<dynamic>?)
              ?.map((e) =>
                  NonEquityGuidance.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      framing: FramingInfo.fromJson(
          json['framing'] as Map<String, dynamic>? ?? {}),
      narrative: json['narrative'] as String? ?? '',
      disclaimer: json['disclaimer'] as String? ?? '',
      warnings: (json['warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      generatedAt: json['generated_at'] as String?,
      scanCompletedAt: json['scan_completed_at'] as String?,
      isDemoMode: json['is_demo_mode'] as bool? ?? false,
      isStale: json['is_stale'] as bool? ?? false,
      hasRiskProfile: json['has_risk_profile'] as bool? ?? false,
      riskCategoryUsed: json['risk_category_used'] as String? ?? 'Moderate',
    );
  }
}

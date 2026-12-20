import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../../core/utils/currency_format.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/loan_assessment.dart';

/// Provider for assessing a specific hypothetical loan.
final loanAssessmentProvider = FutureProvider.autoDispose
    .family<LoanAssessResponse?, Map<String, dynamic>>((ref, params) async {
  if (ref.watch(financialDataVersionProvider).token == null) return null;
  final data = await ref
      .watch(apiClientProvider)
      .post(ApiEndpoints.loanAssess, data: params);
  return LoanAssessResponse.fromJson(data);
});

/// Provider for fetching general borrowing capacity scenarios.
final loanCapacityProvider =
    FutureProvider.autoDispose<LoanCapacityResponse?>((ref) async {
  if (ref.watch(financialDataVersionProvider).token == null) return null;
  final data =
      await ref.watch(apiClientProvider).get(ApiEndpoints.loanCapacity);
  return LoanCapacityResponse.fromJson(data);
});

class RecommendedScheme {
  final String institution;
  final String productName;
  final double? interestRate;
  final double? minRate;
  final double? maxRate;
  final double? emi;
  final double? emiAtMinRate;
  final double? totalCost;
  final double? repaymentBeforeFees;
  final double? processingFeeAmount;
  final bool processingFeeMissing;
  final List<String> specialFeatures;
  final String? sourceUrl;
  final String reasonForRecommendation;

  RecommendedScheme({
    required this.institution,
    required this.productName,
    required this.interestRate,
    this.minRate,
    this.maxRate,
    required this.emi,
    this.emiAtMinRate,
    required this.totalCost,
    this.repaymentBeforeFees,
    this.processingFeeAmount,
    this.processingFeeMissing = false,
    required this.specialFeatures,
    this.sourceUrl,
    required this.reasonForRecommendation,
  });

  bool get hasRateRange =>
      minRate != null && maxRate != null && minRate! < maxRate!;
  bool get startingRate => minRate != null && maxRate == null;
  bool get upperBoundOnly => minRate == null && maxRate != null;
  double? get assessmentRate => maxRate ?? minRate ?? interestRate;

  String get rateLabel {
    if (hasRateRange) return '$minRate%–$maxRate% p.a.';
    if (startingRate) return 'Starting from $minRate% p.a.';
    if (upperBoundOnly) return 'Up to $maxRate% p.a.';
    return assessmentRate == null
        ? 'Rate not published'
        : '$assessmentRate% p.a.';
  }

  String get emiLabel {
    if (startingRate) return 'Starting EMI estimate';
    if (upperBoundOnly) return 'EMI at the published maximum';
    if (assessmentRate == null) return 'EMI using your illustrative rate';
    return 'Estimated EMI';
  }

  String formatEmi(double amount, double? atMinRate) {
    if (hasRateRange) {
      final upperEstimate = '${formatINR(amount)} at $maxRate%';
      return atMinRate == null
          ? upperEstimate
          : '${formatINR(atMinRate)} at $minRate% · $upperEstimate';
    }
    return formatINR(amount);
  }

  Map<String, dynamic> get assessmentDetails => {
        'institution': institution,
        'product_name': productName,
        'interest_rate': interestRate,
        'interest_rate_min': minRate,
        'interest_rate_max': maxRate,
      };

  factory RecommendedScheme.fromJson(Map<String, dynamic> json) {
    return RecommendedScheme(
      institution: json['institution'] as String? ?? 'Unknown',
      productName: json['product_name'] as String? ?? 'Unknown',
      interestRate: (json['interest_rate'] as num?)?.toDouble(),
      minRate: (json['interest_rate_min'] as num?)?.toDouble(),
      maxRate: (json['interest_rate_max'] as num?)?.toDouble(),
      emi: (json['emi'] as num?)?.toDouble(),
      emiAtMinRate: (json['emi_at_min_rate'] as num?)?.toDouble(),
      totalCost: (json['total_cost'] as num?)?.toDouble(),
      repaymentBeforeFees: (json['repayment_before_fees'] as num?)?.toDouble(),
      processingFeeAmount: (json['processing_fee_amount'] as num?)?.toDouble(),
      processingFeeMissing: json['processing_fee_missing'] == true,
      specialFeatures: (json['special_features'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      sourceUrl: json['source_url'] as String?,
      reasonForRecommendation:
          json['reason_for_recommendation'] as String? ?? '',
    );
  }
}

class SchemeRecommendationResponse {
  final List<RecommendedScheme> schemes;
  final List<RecommendedScheme>? availableSchemes;
  final String synthesis;
  final String disclaimer;
  final String verdict;

  SchemeRecommendationResponse({
    required this.schemes,
    this.availableSchemes,
    required this.synthesis,
    required this.disclaimer,
    this.verdict = 'recommended',
  });

  factory SchemeRecommendationResponse.fromJson(Map<String, dynamic> json) {
    final schemes = json['schemes'];
    if (schemes is! List) {
      throw const FormatException('Expected a list of loan schemes.');
    }
    return SchemeRecommendationResponse(
      schemes: schemes
          .map((e) => RecommendedScheme.fromJson(e as Map<String, dynamic>))
          .toList(),
      availableSchemes: (json['available_schemes'] as List<dynamic>?)
          ?.map((e) => RecommendedScheme.fromJson(e as Map<String, dynamic>))
          .toList(),
      synthesis: json['synthesis'] as String? ?? '',
      disclaimer: json['disclaimer'] as String? ?? '',
      verdict: json['verdict'] as String? ?? 'recommended',
    );
  }
}

final schemeRecommendationProvider = FutureProvider.autoDispose
    .family<SchemeRecommendationResponse?, Map<String, dynamic>>(
        (ref, params) async {
  ref.watch(financialDataVersionProvider);
  final authState = ref.watch(authProvider);
  final token = authState is AuthAuthenticated ? authState.token : null;
  if (token == null) return null;

  final url = Uri.parse('${ApiEndpoints.baseUrl}/loan-recommendation/schemes');
  final response = await http.post(
    url,
    headers: {
      'Authorization': 'Bearer $token',
      'Content-Type': 'application/json',
    },
    body: json.encode(params),
  );

  if (response.statusCode == 200) {
    return SchemeRecommendationResponse.fromJson(json.decode(response.body));
  } else if (response.statusCode == 422) {
    throw Exception('Invalid parameters for scheme recommendation.');
  } else {
    throw Exception('Failed to load recommended schemes');
  }
});

final allSchemesProvider = FutureProvider.autoDispose
    .family<SchemeRecommendationResponse?, String>((ref, query) async {
  if (ref.watch(financialDataVersionProvider).token == null) return null;
  final data = await ref
      .watch(apiClientProvider)
      .get('/loan-recommendation/all-schemes?$query');
  return SchemeRecommendationResponse.fromJson(data);
});

final schemeCatalogueProvider = FutureProvider.autoDispose
    .family<SchemeRecommendationResponse?, String>((ref, query) async {
  if (ref.watch(authSessionTokenProvider) == null) return null;
  final data = await ref
      .watch(apiClientProvider)
      .get('/loan-recommendation/catalogue?$query');
  return SchemeRecommendationResponse.fromJson(data);
});

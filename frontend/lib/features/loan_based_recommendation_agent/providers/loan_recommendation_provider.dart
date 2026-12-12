import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../../../core/constants/api_endpoints.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/loan_assessment.dart';

/// Provider for assessing a specific hypothetical loan.
final loanAssessmentProvider = FutureProvider.autoDispose
    .family<LoanAssessResponse?, Map<String, dynamic>>((ref, params) async {
  ref.watch(financialDataVersionProvider);
  final authState = ref.watch(authProvider);
  final token = authState is AuthAuthenticated ? authState.token : null;
  if (token == null) return null;

  final url = Uri.parse('${ApiEndpoints.baseUrl}${ApiEndpoints.loanAssess}');
  final response = await http.post(
    url,
    headers: {
      'Authorization': 'Bearer $token',
      'Content-Type': 'application/json',
    },
    body: json.encode(params),
  );

  if (response.statusCode == 200) {
    return LoanAssessResponse.fromJson(json.decode(response.body));
  } else if (response.statusCode == 422) {
    throw Exception('Invalid loan parameters. Please check your inputs.');
  } else {
    throw Exception('Failed to assess loan affordability');
  }
});

/// Provider for fetching general borrowing capacity scenarios.
final loanCapacityProvider =
    FutureProvider.autoDispose<LoanCapacityResponse?>((ref) async {
  ref.watch(financialDataVersionProvider);
  final authState = ref.watch(authProvider);
  final token = authState is AuthAuthenticated ? authState.token : null;
  if (token == null) return null;

  final url = Uri.parse('${ApiEndpoints.baseUrl}${ApiEndpoints.loanCapacity}');
  final response = await http.get(
    url,
    headers: {'Authorization': 'Bearer $token'},
  );

  if (response.statusCode == 200) {
    return LoanCapacityResponse.fromJson(json.decode(response.body));
  } else {
    throw Exception('Failed to load loan capacity');
  }
});

class RecommendedScheme {
  final String institution;
  final String productName;
  final double? interestRate;
  final double? emi;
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
    required this.emi,
    required this.totalCost,
    this.repaymentBeforeFees,
    this.processingFeeAmount,
    this.processingFeeMissing = false,
    required this.specialFeatures,
    this.sourceUrl,
    required this.reasonForRecommendation,
  });

  factory RecommendedScheme.fromJson(Map<String, dynamic> json) {
    return RecommendedScheme(
      institution: json['institution'] as String? ?? 'Unknown',
      productName: json['product_name'] as String? ?? 'Unknown',
      interestRate: (json['interest_rate'] as num?)?.toDouble(),
      emi: (json['emi'] as num?)?.toDouble(),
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
    return SchemeRecommendationResponse(
      schemes: (json['schemes'] as List<dynamic>?)
              ?.map(
                  (e) => RecommendedScheme.fromJson(e as Map<String, dynamic>))
              .toList() ??
          const [],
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
  ref.watch(financialDataVersionProvider);
  final authState = ref.watch(authProvider);
  final token = authState is AuthAuthenticated ? authState.token : null;
  if (token == null) return null;

  final url = Uri.parse(
      '${ApiEndpoints.baseUrl}/loan-recommendation/all-schemes?$query');

  final response = await http.get(
    url,
    headers: {
      'Authorization': 'Bearer $token',
      'Content-Type': 'application/json',
    },
  );

  if (response.statusCode == 200) {
    return SchemeRecommendationResponse.fromJson(json.decode(response.body));
  } else if (response.statusCode == 422) {
    throw Exception('Invalid parameters for all schemes.');
  } else {
    throw Exception('Failed to load all schemes');
  }
});

final schemeCatalogueProvider = FutureProvider.autoDispose
    .family<SchemeRecommendationResponse?, String>((ref, loanType) async {
  final authState = ref.watch(authProvider);
  if (authState is! AuthAuthenticated) return null;
  final url = Uri.parse('${ApiEndpoints.baseUrl}/loan-recommendation/catalogue')
      .replace(queryParameters: {'loan_type': loanType});
  final response = await http
      .get(url, headers: {'Authorization': 'Bearer ${authState.token}'});
  if (response.statusCode != 200) {
    throw Exception('Failed to load the loan catalogue');
  }
  return SchemeRecommendationResponse.fromJson(json.decode(response.body));
});

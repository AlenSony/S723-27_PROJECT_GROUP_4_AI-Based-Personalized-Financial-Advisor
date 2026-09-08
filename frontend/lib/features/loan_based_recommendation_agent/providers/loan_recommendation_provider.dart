import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../../../core/constants/api_endpoints.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/loan_assessment.dart';

/// Provider for assessing a specific hypothetical loan.
final loanAssessmentProvider = FutureProvider.autoDispose.family<LoanAssessResponse?, Map<String, dynamic>>((ref, params) async {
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
final loanCapacityProvider = FutureProvider.autoDispose<LoanCapacityResponse?>((ref) async {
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

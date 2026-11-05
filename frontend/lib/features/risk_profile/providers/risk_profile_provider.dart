import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../../../core/constants/api_endpoints.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/risk_profile.dart';
import '../models/tolerance_question.dart';

/// Fetches the versioned 3-part questionnaire structure and display copy (public endpoint).
final riskQuestionnaireProvider =
    FutureProvider.autoDispose<QuestionnaireResponse>((ref) async {
  final url =
      Uri.parse('${ApiEndpoints.baseUrl}${ApiEndpoints.riskQuestionnaire}');
  final response = await http.get(url);

  if (response.statusCode == 200) {
    return QuestionnaireResponse.fromJson(json.decode(response.body));
  } else {
    throw Exception('Failed to load risk questionnaire');
  }
});

/// State notifier for the user's stored risk profile.
class RiskProfileNotifier
    extends StateNotifier<AsyncValue<RiskProfileMeResponse?>> {
  final Ref ref;

  RiskProfileNotifier(this.ref) : super(const AsyncValue.loading()) {
    loadProfile();
  }

  Future<void> loadProfile() async {
    final authState = ref.read(authProvider);
    final token = authState is AuthAuthenticated ? authState.token : null;
    if (token == null) {
      state = const AsyncValue.data(null);
      return;
    }

    state = const AsyncValue.loading();
    try {
      final url = Uri.parse('${ApiEndpoints.baseUrl}${ApiEndpoints.riskMe}');
      final response = await http.get(
        url,
        headers: {'Authorization': 'Bearer $token'},
      );

      if (response.statusCode == 200) {
        final data = RiskProfileMeResponse.fromJson(json.decode(response.body));
        state = AsyncValue.data(data);
      } else {
        state = AsyncValue.error(
          'Failed to load risk profile (status ${response.statusCode})',
          StackTrace.current,
        );
      }
    } catch (e, st) {
      state = AsyncValue.error(e, st);
    }
  }

  Future<RiskProfile> submitAssessment({
    Map<String, dynamic>? financialDeclaration,
    List<Map<String, dynamic>>? goals,
    Map<String, String> responses = const {},
  }) async {
    final authState = ref.read(authProvider);
    final token = authState is AuthAuthenticated ? authState.token : null;
    if (token == null) {
      throw Exception('Authentication required');
    }

    final url = Uri.parse('${ApiEndpoints.baseUrl}${ApiEndpoints.riskAssess}');
    final payload = {
      'tolerance_responses': responses,
      if (financialDeclaration != null)
        'financial_declaration': financialDeclaration,
      if (goals != null) 'goals': goals,
    };

    final response = await http.post(
      url,
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
      },
      body: json.encode(payload),
    );

    if (response.statusCode == 200) {
      final profile = RiskProfile.fromJson(json.decode(response.body));
      state = AsyncValue.data(
        RiskProfileMeResponse(hasProfile: true, profile: profile),
      );
      return profile;
    } else if (response.statusCode == 400 || response.statusCode == 422) {
      final errorData = json.decode(response.body);
      final detail = errorData['detail'] ?? 'Validation failed';
      throw Exception(detail.toString());
    } else {
      throw Exception('Failed to submit risk assessment');
    }
  }
}

final riskProfileProvider = StateNotifierProvider<RiskProfileNotifier,
    AsyncValue<RiskProfileMeResponse?>>(
  (ref) => RiskProfileNotifier(ref),
);

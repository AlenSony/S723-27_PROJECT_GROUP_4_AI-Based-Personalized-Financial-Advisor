import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../../../core/constants/api_endpoints.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../auth/providers/auth_provider.dart';
import '../../investments/providers/market_analysis_provider.dart';
import '../models/risk_profile.dart';
import '../models/tolerance_question.dart';

final riskProfileHttpClientProvider = Provider<http.Client>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return client;
});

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
  int _loadRequest = 0;

  RiskProfileNotifier(this.ref) : super(const AsyncValue.loading()) {
    loadProfile();
  }

  Future<void> loadProfile() async {
    final request = ++_loadRequest;
    final authState = ref.read(authProvider);
    final token = authState is AuthAuthenticated ? authState.token : null;
    if (token == null) {
      state = const AsyncValue.data(null);
      return;
    }

    state = const AsyncValue.loading();
    try {
      final url = Uri.parse('${ApiEndpoints.baseUrl}${ApiEndpoints.riskMe}');
      final response = await ref.read(riskProfileHttpClientProvider).get(
        url,
        headers: {'Authorization': 'Bearer $token'},
      );

      if (!mounted ||
          request != _loadRequest ||
          ref.read(authSessionTokenProvider) != token) {
        return;
      }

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
      if (!mounted || request != _loadRequest) return;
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

    final response = await ref.read(riskProfileHttpClientProvider).post(
          url,
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
          },
          body: json.encode(payload),
        );

    if (response.statusCode == 200) {
      final profile = RiskProfile.fromJson(json.decode(response.body));
      if (!mounted || ref.read(authSessionTokenProvider) != token) {
        return profile;
      }
      _loadRequest++;
      state = AsyncValue.data(
        RiskProfileMeResponse(hasProfile: true, profile: profile),
      );
      ref.invalidate(recommendationsProvider);
      ref.invalidate(tickerDetailProvider);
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
  (ref) {
    ref.watch(financialDataVersionProvider);
    return RiskProfileNotifier(ref);
  },
);

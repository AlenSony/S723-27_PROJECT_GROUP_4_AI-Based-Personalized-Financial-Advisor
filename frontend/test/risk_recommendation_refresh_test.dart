import 'dart:async';
import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/repositories/market_analysis_repository.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';

class SignedInAuth extends AuthNotifier {
  SignedInAuth() : super(ApiClient.instance) {
    state =
        const AuthAuthenticated(user: {'id': 'test-user'}, token: 'test-token');
  }
}

class CountingRepository extends MarketAnalysisRepository {
  CountingRepository(this.savedCategory);
  final String savedCategory;
  int recommendationRequests = 0;
  int tickerRequests = 0;
  bool saved = false;

  @override
  Future<PersonalizedRecommendationResponse> fetchRecommendations() async {
    recommendationRequests++;
    return PersonalizedRecommendationResponse.fromJson({
      'risk_category_used': saved ? savedCategory : 'Aggressive',
    });
  }

  @override
  Future<TickerAnalysis> fetchTickerDetail(String symbol) async {
    tickerRequests++;
    return TickerAnalysis.fromJson({'symbol': symbol});
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('an older profile load cannot overwrite a saved assessment', () async {
    FlutterSecureStorage.setMockInitialValues({});
    final oldLoad = Completer<http.Response>();
    final container = ProviderContainer(overrides: [
      authProvider.overrideWith((ref) => SignedInAuth()),
      riskProfileHttpClientProvider
          .overrideWithValue(MockClient((request) async {
        if (request.method == 'GET') return oldLoad.future;
        return http.Response(
            jsonEncode({'final_category': 'Conservative'}), 200);
      })),
    ]);
    addTearDown(container.dispose);
    final notifier = container.read(riskProfileProvider.notifier);
    await notifier.submitAssessment();
    oldLoad.complete(http.Response(jsonEncode({'has_profile': false}), 200));
    await container.pump();
    expect(container.read(riskProfileProvider).value?.profile?.finalCategory,
        'Conservative');
  });

  for (final (succeeds, category) in [
    (true, 'Conservative'),
    (true, 'Moderate'),
    (true, 'Aggressive'),
    (false, 'Conservative'),
  ]) {
    test(
        '$category assessment ${succeeds ? 'refreshes investment caches' : 'failure preserves investment caches'}',
        () async {
      FlutterSecureStorage.setMockInitialValues({});
      final repository = CountingRepository(category);
      final container = ProviderContainer(overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        marketAnalysisRepositoryProvider.overrideWithValue(repository),
        riskProfileHttpClientProvider
            .overrideWithValue(MockClient((request) async {
          expect(request.headers['Authorization'], 'Bearer test-token');
          if (request.method == 'GET') {
            return http.Response(jsonEncode({'has_profile': false}), 200);
          }
          if (!succeeds) {
            return http.Response(
                jsonEncode({'detail': 'Invalid assessment'}), 422);
          }
          repository.saved = true;
          return http.Response(
              jsonEncode({'user_id': 'test-user', 'final_category': category}),
              200);
        })),
      ]);
      addTearDown(container.dispose);
      container.listen(recommendationsProvider, (_, __) {});
      container.listen(tickerDetailProvider('RELIANCE.NS'), (_, __) {});
      final before = await container.read(recommendationsProvider.future);
      await container.read(tickerDetailProvider('RELIANCE.NS').future);
      final risk = container.read(riskProfileProvider.notifier);
      await container.pump();
      expect(before.riskCategoryUsed, 'Aggressive');

      if (succeeds) {
        await risk.submitAssessment();
      } else {
        await expectLater(risk.submitAssessment(), throwsException);
      }
      final after = await container.read(recommendationsProvider.future);
      await container.read(tickerDetailProvider('RELIANCE.NS').future);
      expect(repository.recommendationRequests, succeeds ? 2 : 1);
      expect(repository.tickerRequests, succeeds ? 2 : 1);
      expect(after.riskCategoryUsed, succeeds ? category : 'Aggressive');
      if (succeeds) {
        expect(
            container.read(riskProfileProvider).value?.profile?.finalCategory,
            category);
      }
    });
  }
}

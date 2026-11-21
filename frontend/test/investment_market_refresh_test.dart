import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/repositories/market_analysis_repository.dart';
import 'package:frontend/features/investments/screens/analysis_screen.dart';
import 'package:frontend/features/investments/screens/investment_recommendations_screen.dart';

import 'risk_recommendation_refresh_test.dart' show SignedInAuth;
import 'support/investment_plan_fixtures.dart';
import 'package:frontend/features/investments/providers/investment_plan_provider.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';

class _MarketRepository extends MarketAnalysisRepository {
  final calls = <String>[];
  final scan = Completer<Map<String, dynamic>>();
  String completedAt = '2026-11-19T12:00:00Z';

  @override
  Future<Map<String, dynamic>> triggerScan() {
    calls.add('scan');
    return scan.future;
  }

  @override
  Future<MarketOverview> fetchOverview() async {
    calls.add('overview');
    return MarketOverview.fromJson({'last_scan_at': completedAt});
  }

  @override
  Future<CandidateListResponse> fetchCandidates({
    String? search,
    String? sector,
    String? riskLevel,
    String sortBy = 'opportunity_score',
    int limit = 20,
    int offset = 0,
  }) async {
    calls.add('candidates');
    return CandidateListResponse.fromJson({});
  }

  @override
  Future<WatchlistResponse> fetchWatchlist() async {
    calls.add('watchlist');
    return const WatchlistResponse();
  }

  @override
  Future<PersonalizedRecommendationResponse> fetchRecommendations() async {
    calls.add('recommendations');
    return PersonalizedRecommendationResponse.fromJson({
      'scan_completed_at': completedAt,
    });
  }
}

void main() {
  Future<void> openPage(
    WidgetTester tester,
    _MarketRepository repository,
    Widget screen,
  ) async {
    await tester.pumpWidget(ProviderScope(
      overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        marketAnalysisRepositoryProvider.overrideWithValue(repository),
        investmentPlanRepositoryProvider
            .overrideWithValue(MemoryPlanRepository()),
        riskProfileProvider.overrideWith((ref) => PlanRisk(ref)),
      ],
      child: MaterialApp(home: screen),
    ));
    await tester.pumpAndSettle();
  }

  for (final (screen, button, queries) in [
    (
      const InvestmentRecommendationsScreen(isSection: true),
      'Refresh recommendations',
      ['recommendations'],
    ),
    (
      const AnalysisScreen(),
      'Refresh analysis',
      ['overview', 'candidates', 'watchlist']
    ),
  ]) {
    testWidgets('$button waits for the scan before reloading', (tester) async {
      final repository = _MarketRepository();
      await openPage(tester, repository, screen);
      expect(find.textContaining('as of 19 Nov'), findsOneWidget);
      repository.calls.clear();

      await tester.tap(find.byTooltip(button));
      await tester.pump();
      expect(repository.calls, ['scan']);
      final refreshing = find.byWidgetPredicate(
        (widget) =>
            widget is IconButton && widget.tooltip == 'Refreshing market data',
      );
      expect(tester.widget<IconButton>(refreshing).onPressed, isNull);
      expect(find.textContaining('as of 19 Nov'), findsOneWidget);

      repository.completedAt = '2026-11-20T12:00:00Z';
      repository.scan.complete({'candidates_succeeded': 54});
      await tester.pumpAndSettle();

      expect(repository.calls.first, 'scan');
      expect(repository.calls.skip(1), unorderedEquals(queries));
      expect(find.textContaining('as of 20 Nov'), findsOneWidget);
      expect(find.textContaining('as of 19 Nov'), findsNothing);
    });
  }

  testWidgets('a stale scan explains why recommendations are unchanged',
      (tester) async {
    final repository = _MarketRepository();
    await openPage(
      tester,
      repository,
      const InvestmentRecommendationsScreen(isSection: true),
    );
    await tester.tap(find.byTooltip('Refresh recommendations'));
    repository.scan.complete({'is_stale': true, 'candidates_succeeded': 54});
    await tester.pumpAndSettle();

    expect(find.textContaining('as of 19 Nov'), findsOneWidget);
    expect(
        find.textContaining('Live market data is unavailable'), findsOneWidget);
  });
}

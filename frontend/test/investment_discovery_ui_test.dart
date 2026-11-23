import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/models/stock_price_alert.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/repositories/market_analysis_repository.dart';
import 'package:frontend/features/investments/screens/analysis_screen.dart';
import 'package:frontend/features/investments/screens/investment_recommendations_screen.dart';

import 'support/investment_discovery_fixtures.dart';

Future<ProviderContainer> openDiscovery(
  WidgetTester tester, {
  bool recommendations = false,
  double width = 1280,
  double scale = 1,
  bool empty = false,
  bool missing = false,
  bool dark = false,
  MarketAnalysisRepository? repository,
}) async {
  tester.view.physicalSize = Size(width, 1000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  final router = GoRouter(routes: [
    GoRoute(
        path: '/',
        builder: (_, __) => recommendations
            ? const InvestmentRecommendationsScreen()
            : const AnalysisScreen()),
    GoRoute(
        path: '/ticker/:symbol',
        name: 'tickerDetail',
        builder: (_, state) =>
            Scaffold(body: Text('Detail: ${state.pathParameters['symbol']}'))),
    GoRoute(
        path: '/compare',
        name: 'tickerComparison',
        builder: (_, __) => const Scaffold(body: Text('Comparison opened'))),
  ]);
  addTearDown(router.dispose);
  await tester.pumpWidget(ProviderScope(
      overrides: [
        authSessionTokenProvider
            .overrideWith((ref) => repository == null ? null : 'test-session'),
        if (repository != null)
          marketAnalysisRepositoryProvider.overrideWithValue(repository),
        marketOverviewProvider.overrideWith((ref) async => discoveryOverview),
        candidatesProvider.overrideWith((ref) async {
          final filters = ref.watch(candidateFiltersProvider);
          final stocks = empty
              ? <CandidateSummary>[]
              : missing
                  ? [
                      CandidateSummary.fromJson({
                        'symbol': 'EMPTY.NS',
                        'name': 'No pricing available'
                      })
                    ]
                  : discoveryStocks
                      .where((c) =>
                          c.name
                              .toLowerCase()
                              .contains(filters.search.toLowerCase()) &&
                          (filters.riskLevel == null ||
                              c.riskLevel == filters.riskLevel))
                      .toList();
          return CandidateListResponse(
              candidates: stocks,
              total: stocks.length,
              offset: 0,
              limit: 20,
              warnings: [],
              isDemoMode: false);
        }),
        recommendationsProvider.overrideWith((ref) async => empty
            ? PersonalizedRecommendationResponse.fromJson({})
            : discoveryRecommendations),
      ],
      child: MaterialApp.router(
          theme: dark ? AppTheme.dark : AppTheme.light,
          routerConfig: router,
          builder: (context, child) => MediaQuery(
              data: MediaQuery.of(context)
                  .copyWith(textScaler: TextScaler.linear(scale)),
              child: child!))));
  await tester.pumpAndSettle();
  return ProviderScope.containerOf(tester.element(find.byType(
      recommendations ? InvestmentRecommendationsScreen : AnalysisScreen)));
}

void main() {
  testWidgets('watchlist manages and displays a triggered price alert',
      (tester) async {
    final repository = _WatchlistRepository()..saved.add('INFY.NS');
    await openDiscovery(tester, repository: repository, width: 390, scale: 1.5);
    await tester.tap(find.text('Watchlist'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Set price alert for INFY.NS'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save alert'));
    await tester.pumpAndSettle();
    expect(find.text('Enter a positive price with up to two decimals.'),
        findsOneWidget);
    await tester.tap(find.text('Above target'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Below target').last);
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField), '1800.25');
    await tester.tap(find.text('Save alert'));
    await tester.pumpAndSettle();
    expect(repository.alert?.targetPrice, 1800.25);
    expect(repository.alert?.direction, PriceAlertDirection.below);
    expect(find.textContaining('Alert · below ₹1,800.25', findRichText: true),
        findsOneWidget);

    await tester.tap(find.byTooltip('Refresh analysis'));
    await tester.pumpAndSettle();
    expect(
        find.textContaining('Triggered · below ₹1,800.25', findRichText: true),
        findsOneWidget);
    expect(find.textContaining('₹1,720.00 on'), findsOneWidget);
    await tester.tap(find.byTooltip('Manage price alert for INFY.NS'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Remove alert'));
    await tester.pumpAndSettle();
    expect(repository.alert, isNull);
    expect(find.byTooltip('Set price alert for INFY.NS'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
      'watchlist saves, refreshes and removes stocks independently of discovery',
      (tester) async {
    final repository = _WatchlistRepository();
    await openDiscovery(tester, repository: repository, width: 390, scale: 1.5);
    await tester.tap(find.text('Watchlist'));
    await tester.pumpAndSettle();
    expect(find.text('Your watchlist is empty'), findsOneWidget);
    await tester.tap(find.text('Discover stocks'));
    await tester.pumpAndSettle();
    final bookmark = find.byTooltip('Save INFY.NS to watchlist');
    await tester.scrollUntilVisible(bookmark, 250,
        scrollable: find
            .descendant(
              of: find.byType(CustomScrollView),
              matching: find.byType(Scrollable),
            )
            .first);
    await tester.tap(bookmark);
    await tester.pumpAndSettle();
    expect(repository.saved, {'INFY.NS'});

    await tester.tap(find.text('Watchlist'));
    await tester.pumpAndSettle();
    expect(find.text('1 saved'), findsOneWidget);
    expect(find.text('₹1,842.50'), findsOneWidget);
    expect(find.text('+1.24% (1d)'), findsOneWidget);
    await tester.tap(find.byTooltip('Refresh analysis'));
    await tester.pumpAndSettle();
    expect(find.text('₹1,720.00'), findsOneWidget);
    expect(find.text('-2.50% (1d)'), findsOneWidget);

    final remove = find.byTooltip('Remove INFY.NS from watchlist');
    repository.fail = true;
    await tester.tap(remove);
    await tester.pumpAndSettle();
    expect(find.text('Could not remove INFY.NS. Try again.'), findsOneWidget);
    expect(find.text('1 saved'), findsOneWidget);
    repository.fail = false;
    await tester.tap(remove);
    await tester.pumpAndSettle();
    expect(repository.saved, isEmpty);
    expect(find.text('Your watchlist is empty'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('comparison tray fits mobile with enlarged text', (tester) async {
    final container = await openDiscovery(tester, width: 360, scale: 1.5);
    for (final stock in discoveryStocks.take(3)) {
      container.read(comparisonProvider.notifier).toggleSymbol(stock.symbol);
    }
    await tester.pumpAndSettle();
    expect(find.text('Compare (3/3)'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  for (final recommendations in [false, true]) {
    for (final (width, scale) in [(360.0, 1.0), (1280.0, 1.0), (390.0, 1.5)]) {
      testWidgets(
          '${recommendations ? 'Recommendations' : 'Stocks'} fits $width at $scale',
          (tester) async {
        await openDiscovery(tester,
            recommendations: recommendations, width: width, scale: scale);
        expect(tester.takeException(), isNull);
        for (var i = 0; i < 8; i++) {
          await tester.drag(
              find.byType(Scrollable).first, const Offset(0, -450));
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull);
        }
      });
    }
  }

  testWidgets('search, clear, risk filter, sort and reset stay in sync',
      (tester) async {
    final container = await openDiscovery(tester);
    await tester.enterText(find.byType(TextField), 'Infosys');
    await tester.pumpAndSettle();
    expect(find.text('Showing 1 of 1 stocks'), findsOneWidget);
    await tester.tap(find.byTooltip('Clear search'));
    await tester.pumpAndSettle();
    expect(container.read(candidateFiltersProvider).search, isEmpty);
    await tester.tap(find.byTooltip('Filter by risk'));
    await tester.pumpAndSettle();
    await tester
        .tap(find.widgetWithText(CheckedPopupMenuItem<String>, 'High risk'));
    await tester.pumpAndSettle();
    expect(find.text('No stocks found'), findsOneWidget);
    await tester.tap(find.byTooltip('Sort stocks'));
    await tester.pumpAndSettle();
    await tester
        .tap(find.widgetWithText(CheckedPopupMenuItem<String>, 'Price change'));
    await tester.pumpAndSettle();
    expect(container.read(candidateFiltersProvider).sortBy, 'price_change_pct');
    await tester.tap(find.text('Reset filters'));
    await tester.pumpAndSettle();
    expect(container.read(candidateFiltersProvider).riskLevel, isNull);
    expect(find.text('Showing 4 of 4 stocks'), findsOneWidget);
  });

  testWidgets(
      'comparison requires two stocks, caps at three and allows removal',
      (tester) async {
    final container = await openDiscovery(tester);
    for (final stock in discoveryStocks.take(3)) {
      final row = find
          .ancestor(of: find.text(stock.name), matching: find.byType(Material))
          .first;
      await tester.ensureVisible(row);
      await tester.pumpAndSettle();
      await tester
          .tap(find.descendant(of: row, matching: find.text('Compare')));
      await tester.pumpAndSettle();
      if (stock == discoveryStocks.first) {
        expect(
            tester
                .widget<FilledButton>(
                    find.widgetWithText(FilledButton, 'Compare (1/3)'))
                .onPressed,
            isNull);
      }
    }
    expect(container.read(comparisonProvider).selectedSymbols.length, 3);
    final fourth = find
        .ancestor(
            of: find.text(discoveryStocks.last.name),
            matching: find.byType(Material))
        .first;
    await tester.ensureVisible(fourth);
    await tester.pumpAndSettle();
    expect(
        tester
            .widget<OutlinedButton>(find.descendant(
                of: fourth, matching: find.byType(OutlinedButton)))
            .onPressed,
        isNull);
    await tester.tap(find.byTooltip('Remove INFY.NS'));
    await tester.pumpAndSettle();
    expect(container.read(comparisonProvider).selectedSymbols.length, 2);
    await tester.tap(find.text('Compare (2/3)'));
    await tester.pumpAndSettle();
    expect(find.text('Comparison opened'), findsOneWidget);
  });

  testWidgets('recommendation opens the correct security', (tester) async {
    await openDiscovery(tester, recommendations: true);
    await tester.ensureVisible(find.text('Infosys Limited'));
    await tester.tap(find.text('Infosys Limited'));
    await tester.pumpAndSettle();
    expect(find.text('Detail: INFY.NS'), findsOneWidget);
  });

  testWidgets('missing quotes and scores remain unavailable', (tester) async {
    await openDiscovery(tester, missing: true, dark: true, width: 360);
    await tester.drag(find.byType(Scrollable).first, const Offset(0, -500));
    await tester.pumpAndSettle();
    expect(find.text('Price unavailable'), findsOneWidget);
    expect(find.text('N/A'), findsWidgets);
    expect(find.text('₹0.00'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('empty recommendations explain the next step', (tester) async {
    await openDiscovery(tester, recommendations: true, empty: true, width: 360);
    expect(find.text('Take Risk Questionnaire'), findsOneWidget);
    for (var i = 0; i < 4; i++) {
      await tester.drag(find.byType(Scrollable).first, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    }
    expect(find.text('No recommendations available yet.'), findsOneWidget);
  });
}

class _WatchlistRepository extends MarketAnalysisRepository {
  final saved = <String>{};
  bool refreshed = false;
  bool fail = false;
  StockPriceAlert? alert;

  @override
  Future<List<StockPriceAlert>> fetchPriceAlerts() async => [
        if (alert != null) alert!,
      ];

  @override
  Future<void> savePriceAlert(
    String symbol, {
    required PriceAlertDirection direction,
    required double targetPrice,
    required String currency,
  }) async {
    alert = StockPriceAlert(
        id: 'test-alert',
        symbol: symbol,
        direction: direction,
        targetPrice: targetPrice,
        currency: currency);
  }

  @override
  Future<void> removePriceAlert(String symbol) async => alert = null;

  @override
  Future<WatchlistResponse> fetchWatchlist() async => WatchlistResponse(
        stocks: [
          for (final symbol in saved)
            CandidateSummary.fromJson({
              'symbol': symbol,
              'name': 'Infosys Limited',
              'latest_price': refreshed ? 1720 : 1842.5,
              'price_change_pct': refreshed ? -2.5 : 1.24,
              'price_change_period': '1d',
              'data_timestamp': '2026-11-20T12:00:00Z',
            }),
        ],
      );

  @override
  Future<void> setWatched(String symbol, {required bool watched}) async {
    if (fail) throw StateError('offline');
    if (watched) {
      saved.add(symbol);
    } else {
      saved.remove(symbol);
    }
  }

  @override
  Future<Map<String, dynamic>> triggerScan() async {
    refreshed = true;
    final current = alert;
    if (current != null) {
      alert = StockPriceAlert(
        id: current.id,
        symbol: current.symbol,
        direction: current.direction,
        targetPrice: current.targetPrice,
        currency: current.currency,
        triggeredPrice: 1720,
        triggeredAt: DateTime.utc(2026, 11, 20, 12),
      );
    }
    return {'candidates_succeeded': 1};
  }
}

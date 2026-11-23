/// Riverpod providers for the Investment Analysis / Stock Discovery feature.
///
/// State management follows the same pattern as other features in this
/// project: AsyncValue<T> from Riverpod is used for all async data.
///
/// Provider hierarchy:
///   marketAnalysisRepositoryProvider  — singleton repository
///   marketOverviewProvider             — AsyncValue<MarketOverview>
///   candidatesProvider                 — StateNotifier (with filters)
///   tickerDetailProvider(symbol)       — AsyncValue<TickerAnalysis>
///   priceHistoryProvider({sym, per})   — AsyncValue<PriceHistoryResponse>
///   comparisonProvider                 — StateNotifier (for comparison flow)

import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/api_exceptions.dart';
import '../../../data/models/market_analysis.dart';
import '../../../data/models/recommendations.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/stock_price_alert.dart';
import '../repositories/market_analysis_repository.dart';

const _kProviderCacheTtl = Duration(minutes: 3);

void _keepAliveWithTtl(Ref<Object?> ref, [Duration ttl = _kProviderCacheTtl]) {
  final link = ref.keepAlive();
  Timer? timer;
  ref.onCancel(() {
    timer = Timer(ttl, link.close);
  });
  ref.onResume(() {
    timer?.cancel();
  });
  ref.onDispose(() {
    timer?.cancel();
  });
}

// ── Repository ─────────────────────────────────────────────────────────────

final marketAnalysisRepositoryProvider =
    Provider<MarketAnalysisRepository>((ref) => MarketAnalysisRepository());

final watchlistProvider = FutureProvider.autoDispose<WatchlistResponse>((ref) {
  if (ref.watch(authSessionTokenProvider) == null) {
    return const WatchlistResponse();
  }
  return ref.watch(marketAnalysisRepositoryProvider).fetchWatchlist();
});

final priceAlertsProvider = FutureProvider.autoDispose<List<StockPriceAlert>>((ref) {
  if (ref.watch(authSessionTokenProvider) == null) return const [];
  return ref.watch(marketAnalysisRepositoryProvider).fetchPriceAlerts();
});

final marketRefreshProvider =
    StateNotifierProvider<MarketRefreshNotifier, bool>((ref) {
  return MarketRefreshNotifier(ref.watch(marketAnalysisRepositoryProvider), () {
    for (final provider in [
      marketOverviewProvider,
      candidatesProvider,
      recommendationsProvider,
      watchlistProvider,
      priceAlertsProvider,
    ]) {
      if (ref.exists(provider)) ref.invalidate(provider);
    }
    ref.invalidate(tickerDetailProvider);
    ref.invalidate(priceHistoryProvider);
  });
});

class MarketRefreshNotifier extends StateNotifier<bool> {
  MarketRefreshNotifier(this._repository, this._invalidateMarketData)
      : super(false);

  final MarketAnalysisRepository _repository;
  final void Function() _invalidateMarketData;
  Future<String?>? _pending;

  Future<String?> refresh() => _pending ??= _runRefresh().whenComplete(() {
        _pending = null;
      });

  Future<String?> _runRefresh() async {
    state = true;
    try {
      final scan = await _repository.triggerScan();
      if (mounted) _invalidateMarketData();
      if (scan['is_stale'] == true || scan['candidates_succeeded'] == 0) {
        return 'Live market data is unavailable. Showing the latest available data.';
      }
      return null;
    } on ApiException catch (error) {
      if (error.statusCode == 429 && mounted) _invalidateMarketData();
      return error.message;
    } finally {
      if (mounted) state = false;
    }
  }
}

// ── Market overview ─────────────────────────────────────────────────────────

final marketOverviewProvider =
    FutureProvider.autoDispose<MarketOverview>((ref) async {
  _keepAliveWithTtl(ref);
  final repo = ref.watch(marketAnalysisRepositoryProvider);
  return repo.fetchOverview();
});
// ── Candidate filters state ────────────────────────────────────────────────

class CandidateFilters {
  final String search;
  final String? sector;
  final String? riskLevel;
  final String sortBy;
  final int limit;
  final int offset;

  const CandidateFilters({
    this.search = '',
    this.sector,
    this.riskLevel,
    this.sortBy = 'opportunity_score',
    this.limit = 20,
    this.offset = 0,
  });

  CandidateFilters copyWith({
    String? search,
    Object? sector = _sentinel,
    Object? riskLevel = _sentinel,
    String? sortBy,
    int? limit,
    int? offset,
  }) {
    return CandidateFilters(
      search: search ?? this.search,
      sector: sector == _sentinel ? this.sector : sector as String?,
      riskLevel: riskLevel == _sentinel ? this.riskLevel : riskLevel as String?,
      sortBy: sortBy ?? this.sortBy,
      limit: limit ?? this.limit,
      offset: offset ?? this.offset,
    );
  }
}

// Sentinel for nullable copyWith
const _sentinel = Object();

final candidateFiltersProvider =
    StateProvider<CandidateFilters>((ref) => const CandidateFilters());

// ── Candidates list ────────────────────────────────────────────────────────

final candidatesProvider =
    FutureProvider.autoDispose<CandidateListResponse>((ref) async {
  _keepAliveWithTtl(ref);
  final repo = ref.watch(marketAnalysisRepositoryProvider);
  final filters = ref.watch(candidateFiltersProvider);
  return repo.fetchCandidates(
    search: filters.search.isEmpty ? null : filters.search,
    sector: filters.sector,
    riskLevel: filters.riskLevel,
    sortBy: filters.sortBy,
    limit: filters.limit,
    offset: filters.offset,
  );
});

// ── Ticker detail ──────────────────────────────────────────────────────────

final tickerDetailProvider =
    FutureProvider.autoDispose.family<TickerAnalysis, String>((ref, symbol) async {
  _keepAliveWithTtl(ref);
  final repo = ref.watch(marketAnalysisRepositoryProvider);
  return repo.fetchTickerDetail(symbol);
});

// ── Price history ──────────────────────────────────────────────────────────

typedef _HistoryParams = ({String symbol, String period});

final priceHistoryProvider =
    FutureProvider.autoDispose.family<PriceHistoryResponse, _HistoryParams>(
  (ref, params) async {
    _keepAliveWithTtl(ref);
    final repo = ref.watch(marketAnalysisRepositoryProvider);
    return repo.fetchPriceHistory(params.symbol, period: params.period);
  },
);

// ── Selected period (for ticker detail chart) ──────────────────────────────

final selectedPeriodProvider = StateProvider.family<String, String>(
  (ref, symbol) => '1y',
);

// ── Comparison state ───────────────────────────────────────────────────────

class ComparisonState {
  final List<String> selectedSymbols;
  final AsyncValue<CompareResponse?> comparison;

  const ComparisonState({
    this.selectedSymbols = const [],
    this.comparison = const AsyncValue.data(null),
  });

  bool get canAdd => selectedSymbols.length < 3;
  bool get canCompare => selectedSymbols.length >= 2;
}

// Workaround: CompareResponse? as data
extension ComparisonStateX on ComparisonState {
  bool get hasResult =>
      comparison is AsyncData && (comparison as AsyncData).value != null;
}

class ComparisonNotifier extends StateNotifier<ComparisonState> {
  final MarketAnalysisRepository _repo;

  ComparisonNotifier(this._repo) : super(const ComparisonState());

  void toggleSymbol(String symbol) {
    final current = state.selectedSymbols;
    if (current.contains(symbol)) {
      state = ComparisonState(
        selectedSymbols: current.where((s) => s != symbol).toList(),
        comparison: const AsyncValue.data(null),
      );
    } else if (current.length < 3) {
      state = ComparisonState(
        selectedSymbols: [...current, symbol],
        comparison: const AsyncValue.data(null),
      );
    }
    // If already 3 selected and symbol not in list — silently ignore
  }

  bool isSelected(String symbol) => state.selectedSymbols.contains(symbol);

  Future<void> runComparison() async {
    if (state.selectedSymbols.length < 2) return;
    state = ComparisonState(
      selectedSymbols: state.selectedSymbols,
      comparison: const AsyncValue.loading(),
    );
    try {
      final result = await _repo.fetchComparison(state.selectedSymbols);
      state = ComparisonState(
        selectedSymbols: state.selectedSymbols,
        comparison: AsyncValue.data(result),
      );
    } catch (e, st) {
      state = ComparisonState(
        selectedSymbols: state.selectedSymbols,
        comparison: AsyncValue.error(e, st),
      );
    }
  }

  void clearComparison() {
    state = const ComparisonState();
  }
}

final comparisonProvider =
    StateNotifierProvider<ComparisonNotifier, ComparisonState>((ref) {
  final repo = ref.watch(marketAnalysisRepositoryProvider);
  return ComparisonNotifier(repo);
});

// ── Recommendations ────────────────────────────────────────────────────────

final recommendationsProvider = FutureProvider.autoDispose<
    PersonalizedRecommendationResponse>((ref) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) {
    return PersonalizedRecommendationResponse.fromJson({});
  }
  _keepAliveWithTtl(ref);
  final repo = ref.watch(marketAnalysisRepositoryProvider);
  return repo.fetchRecommendations();
});

/// Repository for all market analysis API calls.
///
/// Uses the shared [ApiClient] singleton so JWT auth, logging, and error
/// mapping are applied automatically.
///
/// Returns typed model objects.  Throws [ApiException] subclasses on failure —
/// callers (providers) convert these to user-facing error states.

import '../../../../core/constants/api_endpoints.dart';
import '../../../../core/network/api_client.dart';
import '../../../data/models/market_analysis.dart';
import '../../../data/models/recommendations.dart';
import '../models/stock_price_alert.dart';

class MarketAnalysisRepository {
  MarketAnalysisRepository() : _client = ApiClient.instance;

  final ApiClient _client;

  // ── Overview ───────────────────────────────────────────────────────────────

  Future<MarketOverview> fetchOverview() async {
    final json = await _client.get(ApiEndpoints.marketOverview);
    return MarketOverview.fromJson(json);
  }

  // ── Candidates ─────────────────────────────────────────────────────────────

  Future<CandidateListResponse> fetchCandidates({
    String? search,
    String? sector,
    String? riskLevel,
    String sortBy = 'opportunity_score',
    int limit = 20,
    int offset = 0,
  }) async {
    final params = <String, String>{
      'sort_by': sortBy,
      'limit': limit.toString(),
      'offset': offset.toString(),
    };
    if (search != null && search.isNotEmpty) params['search'] = search;
    if (sector != null && sector.isNotEmpty) params['sector'] = sector;
    if (riskLevel != null && riskLevel.isNotEmpty) {
      params['risk_level'] = riskLevel;
    }

    final queryString = params.entries
        .map((e) => '${Uri.encodeQueryComponent(e.key)}=${Uri.encodeQueryComponent(e.value)}')
        .join('&');

    final path = '${ApiEndpoints.marketCandidates}?$queryString';
    final json = await _client.get(path);
    return CandidateListResponse.fromJson(json);
  }

  Future<WatchlistResponse> fetchWatchlist() async {
    final json = await _client.get(ApiEndpoints.marketWatchlist);
    return WatchlistResponse.fromJson(json);
  }

  Future<void> setWatched(String symbol, {required bool watched}) async {
    final path = ApiEndpoints.marketWatchlistStock(symbol);
    if (watched) {
      await _client.post(path);
    } else {
      await _client.delete(path);
    }
  }

  Future<List<StockPriceAlert>> fetchPriceAlerts() async {
    final json = await _client.get(ApiEndpoints.marketPriceAlerts);
    return (json['alerts'] as List<dynamic>)
        .map((item) => StockPriceAlert.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<void> savePriceAlert(
    String symbol, {
    required PriceAlertDirection direction,
    required double targetPrice,
    required String currency,
  }) async {
    await _client.post(ApiEndpoints.marketPriceAlert(symbol), data: {
      'direction': direction.name,
      'target_price': targetPrice,
      'currency': currency,
    });
  }

  Future<void> removePriceAlert(String symbol) =>
      _client.delete(ApiEndpoints.marketPriceAlert(symbol));

  Future<void> markPriceAlertSeen(StockPriceAlert alert) async {
    final path = ApiEndpoints.marketPriceAlert(alert.symbol);
    await _client.post('$path/seen/${Uri.encodeComponent(alert.id)}');
  }

  // ── Ticker Detail ──────────────────────────────────────────────────────────

  Future<TickerAnalysis> fetchTickerDetail(String symbol) async {
    final json = await _client.get(ApiEndpoints.marketTickerDetail(symbol));
    return TickerAnalysis.fromJson(json);
  }

  // ── Price History ──────────────────────────────────────────────────────────

  Future<PriceHistoryResponse> fetchPriceHistory(
    String symbol, {
    String period = '1y',
  }) async {
    final path =
        '${ApiEndpoints.marketTickerHistory(symbol)}?period=$period';
    final json = await _client.get(path);
    return PriceHistoryResponse.fromJson(json);
  }

  // ── Comparison ─────────────────────────────────────────────────────────────

  Future<CompareResponse> fetchComparison(List<String> symbols) async {
    final json = await _client.post(
      ApiEndpoints.marketCompare,
      data: {'symbols': symbols},
    );
    return CompareResponse.fromJson(json);
  }

  // ── Scan ───────────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> triggerScan() async {
    return _client.post(
      ApiEndpoints.marketScan,
      receiveTimeout: const Duration(minutes: 2),
    );
  }

  // ── Recommendations ───────────────────────────────────────────────────────

  Future<PersonalizedRecommendationResponse> fetchRecommendations() async {
    final json = await _client.get(ApiEndpoints.marketRecommendations);
    return PersonalizedRecommendationResponse.fromJson(json);
  }
}

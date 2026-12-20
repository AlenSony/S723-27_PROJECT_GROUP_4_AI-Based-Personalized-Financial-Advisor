// Defines API endpoint URLs.
class ApiEndpoints {
  ApiEndpoints._();

  /// Configure with `flutter run --dart-define=API_BASE_URL=...`.
  /// Defaults to localhost for desktop/web development. Android emulators
  /// should use http://10.0.2.2:8000; physical devices need the host LAN IP.
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );

  // ── Statement Upload ───────────────────────────────────────────────────────
  // Matches the routes in backend/app/api/routes/statements.py exactly.
  static const String statementsUpload = '/statements/upload';
  static String statementsStatus(String jobId) => '/statements/status/$jobId';
  static String statementsResult(String jobId) => '/statements/result/$jobId';

  // ── Transactions ───────────────────────────────────────────────────────────
  static const String transactionsCategorize = '/transactions/categorize';

  // ── Loan Recommendation ─────────────────────────────────────────────────
  static const String loanAssess = '/loan-recommendation/assess';
  static const String loanCapacity = '/loan-recommendation/capacity';
  static const loans = '/loans';
  static const loanMatches = '$loans/matches';
  static String loanMatch(String id) => '$loanMatches/${Uri.encodeComponent(id)}';
  static String loanSchedule(String id) => '$loans/${Uri.encodeComponent(id)}/schedule';

  // ── Chat ────────────────────────────────────────────────────────────────
  static const String chatMessages = '/chat/messages';
  static String chatConversation(String conversationId) =>
      '/chat/conversations/$conversationId';

  // ── Risk Profile ──────────────────────────────────────────────────────────
  static const String riskQuestionnaire = '/risk-profile/questionnaire';
  static const String riskAssess = '/risk-profile/assess';
  static const String riskMe = '/risk-profile/me';

  // ── Dashboard V2 ──────────────────────────────────────────────────────────
  static String dashboardSummary(String month) => '/api/v1/dashboard/summary?month=$month';
  static String dashboardCashflow(String month) => '/api/v1/dashboard/cashflow?month=$month';

  // ── Market Analysis (Investment Analysis & Stock Discovery) ───────────────
  static const String marketOverview = '/market-analysis/overview';
  static const String marketCandidates = '/market-analysis/candidates';
  static const String marketScanStatus = '/market-analysis/scan-status';
  static const String marketScan = '/market-analysis/scan';
  static const String marketCompare = '/market-analysis/compare';
  static const String marketWatchlist = '/market-analysis/watchlist';
  static const String marketPriceAlerts = '$marketWatchlist/alerts';

  static String marketWatchlistStock(String symbol) =>
      '$marketWatchlist/${Uri.encodeComponent(symbol)}';

  static String marketPriceAlert(String symbol) =>
      '$marketPriceAlerts/${Uri.encodeComponent(symbol)}';

  static String marketTickerDetail(String symbol) =>
      '/market-analysis/tickers/$symbol';
  static String marketTickerHistory(String symbol) =>
      '/market-analysis/tickers/$symbol/history';

  // ── Personalized Recommendations ─────────────────────────────────────────
  static const String marketRecommendations = '/market-analysis/recommendations';
}

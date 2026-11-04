// Defines API endpoint URLs.
class ApiEndpoints {
  ApiEndpoints._();

  /// Base URL for the FastAPI backend.
  /// Override with an environment-specific value (e.g. from --dart-define)
  /// before shipping to production.
  static const String baseUrl = 'http://localhost:8000';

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
}

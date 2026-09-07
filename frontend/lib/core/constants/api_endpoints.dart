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

  // ── Recommendations ─────────────────────────────────────────────────────
  static const String recommendations = '/recommendations';

  // ── Chat ────────────────────────────────────────────────────────────────
  static const String chatMessages = '/chat/messages';
  static String chatConversation(String conversationId) =>
      '/chat/conversations/$conversationId';
}

import '../../loan_based_recommendation_agent/models/loan_assessment.dart';

/// Data model for a single chat message in the advisor conversation.
class ChatMessage {
  const ChatMessage({
    required this.role,
    required this.content,
    required this.timestamp,
    this.followUpQuestions = const [],
    this.suggestedActions = const [],
    this.structuredResponse,
  });

  /// 'user', 'assistant', or 'system' (for the one-time intro disclosure).
  final String role;
  final String content;
  final DateTime timestamp;

  /// Optional follow-up prompt chips returned from the assistant's structured output.
  final List<String> followUpQuestions;

  /// Optional suggested actions from the assistant's structured output.
  final List<String> suggestedActions;

  /// Raw structured response map if available.
  final Map<String, dynamic>? structuredResponse;

  bool get isUser => role == 'user';
  bool get isAssistant => role == 'assistant';
  bool get isSystem => role == 'system';

  StockComparisonAttachment? get stockComparison =>
      StockComparisonAttachment.fromJson(
          structuredResponse?['stock_comparison']);

  LoanScenarioAttachment? get loanScenario =>
      LoanScenarioAttachment.fromJson(structuredResponse?['loan_scenario']);

  LoanOptionsAttachment? get loanOptions =>
      LoanOptionsAttachment.fromJson(structuredResponse?['loan_options']);

  factory ChatMessage.fromJson(Map<String, dynamic> json) {
    final rawStructured = json['structured_response'] as Map<String, dynamic>?;

    final rawFollowUps =
        rawStructured?['follow_up_questions'] as List<dynamic>?;
    final followUps = rawFollowUps != null
        ? rawFollowUps
            .map((e) => e.toString().trim())
            .where((s) => s.isNotEmpty)
            .toList()
        : const <String>[];

    final rawActions = rawStructured?['suggested_actions'] as List<dynamic>?;
    final actions = rawActions != null
        ? rawActions
            .map((e) => e.toString().trim())
            .where((s) => s.isNotEmpty)
            .toList()
        : const <String>[];

    return ChatMessage(
      role: json['role'] as String? ?? 'assistant',
      content: json['content'] as String? ?? '',
      timestamp: DateTime.tryParse(json['timestamp'] as String? ?? '') ??
          DateTime.now(),
      followUpQuestions: followUps,
      suggestedActions: actions,
      structuredResponse: rawStructured,
    );
  }
}

class LoanOptionsAttachment {
  const LoanOptionsAttachment({
    required this.availableSchemes,
    this.amount,
    this.months,
    required this.verdict,
    required this.message,
    required this.disclaimer,
  });

  final List<Map<String, dynamic>> availableSchemes;
  final double? amount;
  final int? months;
  final String verdict;
  final String message;
  final String disclaimer;

  static LoanOptionsAttachment? fromJson(Object? value) {
    if (value is! Map || value['verdict'] is! String) return null;
    final schemes = value['available_schemes'];
    final amount = value['loan_amount'];
    final months = value['tenure_months'];
    return LoanOptionsAttachment(
      availableSchemes: schemes is List
          ? schemes.whereType<Map<String, dynamic>>().toList(growable: false)
          : const [],
      amount: amount is num ? amount.toDouble() : null,
      months: months is int ? months : null,
      verdict: value['verdict'] as String,
      message: value['message']?.toString() ?? '',
      disclaimer: value['disclaimer']?.toString() ?? '',
    );
  }
}

class LoanScenarioAttachment {
  const LoanScenarioAttachment({
    required this.terms,
    required this.catalogue,
  });

  final LoanTerms terms;
  final List<Map<String, dynamic>> catalogue;

  static LoanScenarioAttachment? fromJson(Object? value) {
    if (value is! Map) return null;
    final terms = LoanTerms.fromJson(value);
    if (terms == null) return null;
    final catalogue = value['catalogue'];
    return LoanScenarioAttachment(
      terms: terms,
      catalogue: catalogue is List
          ? catalogue.whereType<Map<String, dynamic>>().toList(growable: false)
          : const [],
    );
  }
}

class StockComparisonAttachment {
  const StockComparisonAttachment(
      {required this.symbols, required this.period});

  static const periods = {
    '1mo': '1M',
    '3mo': '3M',
    '6mo': '6M',
    '1y': '1Y',
    '5y': '5Y',
  };
  static final _ticker = RegExp(r'^[A-Z0-9][A-Z0-9&-]*\.(NS|BO)$');

  final List<String> symbols;
  final String period;

  static StockComparisonAttachment? fromJson(Object? value) {
    if (value is! Map || value['symbols'] is! List) return null;
    final symbols = (value['symbols'] as List).whereType<String>().toSet();
    if (symbols.length < 2 ||
        symbols.length > 3 ||
        !symbols.every(_ticker.hasMatch)) {
      return null;
    }
    final period = value['period'];
    return StockComparisonAttachment(
      symbols: symbols.toList(growable: false),
      period: period is String && periods.containsKey(period) ? period : '3mo',
    );
  }
}

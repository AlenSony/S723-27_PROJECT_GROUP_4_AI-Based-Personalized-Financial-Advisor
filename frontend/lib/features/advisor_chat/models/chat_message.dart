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

  factory ChatMessage.fromJson(Map<String, dynamic> json) {
    final rawStructured = json['structured_response'] as Map<String, dynamic>?;

    final rawFollowUps = rawStructured?['follow_up_questions'] as List<dynamic>?;
    final followUps = rawFollowUps != null
        ? rawFollowUps.map((e) => e.toString().trim()).where((s) => s.isNotEmpty).toList()
        : const <String>[];

    final rawActions = rawStructured?['suggested_actions'] as List<dynamic>?;
    final actions = rawActions != null
        ? rawActions.map((e) => e.toString().trim()).where((s) => s.isNotEmpty).toList()
        : const <String>[];

    return ChatMessage(
      role: json['role'] as String? ?? 'assistant',
      content: json['content'] as String? ?? '',
      timestamp:
          DateTime.tryParse(json['timestamp'] as String? ?? '') ?? DateTime.now(),
      followUpQuestions: followUps,
      suggestedActions: actions,
      structuredResponse: rawStructured,
    );
  }
}

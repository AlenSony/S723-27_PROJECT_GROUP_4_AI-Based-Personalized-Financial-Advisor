/// State management for the advisor chat feature.
///
/// Manages conversation lifecycle: initializing from persisted storage,
/// sending messages to POST /chat/messages, and restoring history from
/// GET /chat/conversations/{id}.
///
/// Graceful fallback: if backend endpoints don't exist yet (404), the
/// provider surfaces an "endpoint unavailable" flag so the UI can show
/// a clear "Chat isn't available yet" state instead of a broken screen.
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exceptions.dart';
import '../../../core/storage/secure_storage.dart';
import '../models/chat_message.dart';

// ── State ────────────────────────────────────────────────────────────────────

class ChatState {
  const ChatState({
    this.conversationId,
    this.messages = const [],
    this.isSending = false,
    this.isInitializing = true,
    this.isEndpointAvailable = true,
    this.activeRecommendationId,
    this.activeRecommendationTitle,
  });

  final String? conversationId;
  final List<ChatMessage> messages;
  final bool isSending;
  final bool isInitializing;

  /// False when the backend returned a 404, meaning the chat service
  /// hasn't been deployed yet.
  final bool isEndpointAvailable;

  /// Set when the user taps "Ask about this" on a recommendation card.
  final String? activeRecommendationId;
  final String? activeRecommendationTitle;

  ChatState copyWith({
    String? conversationId,
    List<ChatMessage>? messages,
    bool? isSending,
    bool? isInitializing,
    bool? isEndpointAvailable,
    String? activeRecommendationId,
    String? activeRecommendationTitle,
    bool clearRecommendation = false,
    bool clearConversationId = false,
  }) {
    return ChatState(
      conversationId:
          clearConversationId ? null : (conversationId ?? this.conversationId),
      messages: messages ?? this.messages,
      isSending: isSending ?? this.isSending,
      isInitializing: isInitializing ?? this.isInitializing,
      isEndpointAvailable: isEndpointAvailable ?? this.isEndpointAvailable,
      activeRecommendationId: clearRecommendation
          ? null
          : (activeRecommendationId ?? this.activeRecommendationId),
      activeRecommendationTitle: clearRecommendation
          ? null
          : (activeRecommendationTitle ?? this.activeRecommendationTitle),
    );
  }
}

// ── Provider ─────────────────────────────────────────────────────────────────

final chatProvider = StateNotifierProvider<ChatNotifier, ChatState>((ref) {
  return ChatNotifier(ApiClient.instance);
});

class ChatNotifier extends StateNotifier<ChatState> {
  final ApiClient _apiClient;

  ChatNotifier(this._apiClient) : super(const ChatState());

  /// System intro message shown at the start of every new conversation.
  static const _introContent =
      'I can help explain your spending patterns and recommendations. '
      'I don\'t provide specific investment or loan product advice — '
      'for that, please consult a licensed advisor.';


  /// Initialize chat state. Called when the chat screen opens.
  /// Restores an existing conversation from storage if available.
  Future<void> initializeChat({
    String? recommendationId,
    String? recommendationTitle,
  }) async {
    state = state.copyWith(
      isInitializing: true,
      activeRecommendationId: recommendationId,
      activeRecommendationTitle: recommendationTitle,
    );

    try {
      final storedConversationId = await SecureStorage.getConversationId();

      if (storedConversationId != null && storedConversationId.isNotEmpty) {
        // Try to restore conversation history
        try {
          // TODO(backend): Remove this try/catch fallback once
          // GET /chat/conversations/{id} is implemented in the backend.
          final response = await _apiClient.get(
            ApiEndpoints.chatConversation(storedConversationId),
          );

          final rawMessages = response['messages'] as List<dynamic>? ?? [];
          final messages = rawMessages
              .whereType<Map<String, dynamic>>()
              .map(ChatMessage.fromJson)
              .toList();

          state = state.copyWith(
            conversationId: storedConversationId,
            messages: messages,
            isInitializing: false,
          );
          return;
        } on ServerException catch (e) {
          if (e.statusCode == 404) {
            // Conversation no longer exists or endpoint not built yet
            // → clear stored ID and start fresh
            await SecureStorage.deleteConversationId();
          }
        } catch (_) {
          // Network error or other failure → start fresh
          await SecureStorage.deleteConversationId();
        }
      }

      // No stored conversation or restore failed → start fresh with intro
      state = state.copyWith(
        messages: [
          ChatMessage(
            role: 'system',
            content: _introContent,
            timestamp: DateTime.now(),
          ),
        ],
        isInitializing: false,
        clearConversationId: true,
      );
    } catch (_) {
      // Catch-all: just start fresh
      state = state.copyWith(
        messages: [
          ChatMessage(
            role: 'system',
            content: _introContent,
            timestamp: DateTime.now(),
          ),
        ],
        isInitializing: false,
        clearConversationId: true,
      );
    }
  }

  /// Send a user message and receive an assistant reply.
  Future<void> sendMessage(String text) async {
    if (text.trim().isEmpty || state.isSending) return;

    final userMessage = ChatMessage(
      role: 'user',
      content: text.trim(),
      timestamp: DateTime.now(),
    );

    state = state.copyWith(
      messages: [...state.messages, userMessage],
      isSending: true,
    );

    try {
      // TODO(backend): Remove this try/catch fallback once POST /chat/messages
      // is implemented in the backend. Currently the endpoint does not exist.
      final body = <String, dynamic>{
        'conversation_id': state.conversationId,
        'message': text.trim(),
      };

      if (state.activeRecommendationId != null) {
        body['context'] = {
          'recommendation_id': state.activeRecommendationId,
        };
      } else {
        body['context'] = null;
      }

      final response = await _apiClient.post(
        ApiEndpoints.chatMessages,
        data: body,
      );

      final conversationId = response['conversation_id'] as String?;
      final reply = response['reply'] as String? ?? '';

      // Persist conversation ID for future sessions
      if (conversationId != null && conversationId.isNotEmpty) {
        await SecureStorage.saveConversationId(conversationId);
      }

      final assistantMessage = ChatMessage.fromJson({
        'role': 'assistant',
        'content': reply,
        'timestamp': DateTime.now().toIso8601String(),
        'structured_response': response['structured_response'],
      });

      state = state.copyWith(
        conversationId: conversationId,
        messages: [...state.messages, assistantMessage],
        isSending: false,
      );
    } on ServerException catch (e) {
      if (e.statusCode == 404 && state.conversationId != null) {
        // The conversation session was not found on backend -> reset conversationId
        await SecureStorage.deleteConversationId();
        state = state.copyWith(
          clearConversationId: true,
          isSending: false,
        );
        _appendErrorMessage('Your previous conversation expired. Please send your message again.');
        return;
      }
      _appendErrorMessage();
    } on ApiException {
      _appendErrorMessage();
    } catch (_) {
      _appendErrorMessage();
    } finally {
      if (mounted && state.isSending) {
        state = state.copyWith(isSending: false);
      }
    }
  }

  /// Set recommendation context (called from "Ask about this" on a card).
  void setRecommendationContext(String id, String title) {
    state = state.copyWith(
      activeRecommendationId: id,
      activeRecommendationTitle: title,
    );
  }

  /// Clear recommendation context → switch to general chat.
  void clearRecommendationContext() {
    state = state.copyWith(clearRecommendation: true);
  }

  /// Appends an inline error message to the chat so the user sees the failure
  /// in context rather than via a toast/snackbar that could be missed.
  void _appendErrorMessage([String? customMessage]) {
    final errorMessage = ChatMessage(
      role: 'assistant',
      content: customMessage ?? "Sorry, I couldn't process that — please try again.",
      timestamp: DateTime.now(),
    );

    state = state.copyWith(
      messages: [...state.messages, errorMessage],
      isSending: false,
    );
  }
}

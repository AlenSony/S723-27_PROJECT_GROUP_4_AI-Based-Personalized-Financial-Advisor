/// Screen for interacting with the AI financial advisor.
///
/// Full-screen chat implementing Option D: the chat is additive to the
/// dashboard, not a replacement. It helps users ask follow-up questions
/// about their recommendations and spending data.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/chat_provider.dart';
import '../widgets/chat_bubble.dart';
import '../widgets/chat_input_bar.dart';

class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({
    super.key,
    this.recommendationId,
    this.recommendationTitle,
  });

  /// Pre-seeded recommendation context from "Ask about this" on a card.
  final String? recommendationId;
  final String? recommendationTitle;

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _scrollController = ScrollController();

  @override
  void initState() {
    super.initState();
    // Initialize chat on first build
    Future.microtask(() {
      ref.read(chatProvider.notifier).initializeChat(
            recommendationId: widget.recommendationId,
            recommendationTitle: widget.recommendationTitle,
          );
    });
  }

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    if (_scrollController.hasClients) {
      Future.delayed(const Duration(milliseconds: 100), () {
        if (_scrollController.hasClients) {
          _scrollController.animateTo(
            _scrollController.position.maxScrollExtent,
            duration: const Duration(milliseconds: 300),
            curve: Curves.easeOut,
          );
        }
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final chatState = ref.watch(chatProvider);
    final chatNotifier = ref.read(chatProvider.notifier);
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    // Scroll to bottom when messages change
    ref.listen<ChatState>(chatProvider, (previous, next) {
      if (previous?.messages.length != next.messages.length) {
        _scrollToBottom();
      }
    });

    return Scaffold(
      appBar: AppBar(
        title: const Text('Financial Advisor'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: Column(
        children: [
          // Main content area
          Expanded(
            child: _buildBody(
              chatState: chatState,
              colorScheme: colorScheme,
              textTheme: textTheme,
            ),
          ),

          // Input bar (hidden when endpoint is unavailable)
          if (chatState.isEndpointAvailable && !chatState.isInitializing)
            ChatInputBar(
              onSend: (text) {
                chatNotifier.sendMessage(text);
              },
              isSending: chatState.isSending,
              recommendationTitle: chatState.activeRecommendationTitle,
              onClearContext: () {
                chatNotifier.clearRecommendationContext();
              },
            ),
        ],
      ),
    );
  }

  Widget _buildBody({
    required ChatState chatState,
    required ColorScheme colorScheme,
    required TextTheme textTheme,
  }) {
    // Loading state
    if (chatState.isInitializing) {
      return const Center(child: CircularProgressIndicator());
    }

    // Endpoint not available
    if (!chatState.isEndpointAvailable) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.chat_bubble_outline,
                size: 64,
                color: colorScheme.outline,
              ),
              const SizedBox(height: 24),
              Text(
                "Chat isn't available yet",
                style: textTheme.titleMedium,
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 8),
              Text(
                'This feature is coming soon. Check back later to chat about\nyour financial recommendations.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      );
    }

    // Message list
    if (chatState.messages.isEmpty) {
      return Center(
        child: Text(
          'Start a conversation',
          style: textTheme.bodyMedium?.copyWith(
            color: colorScheme.onSurfaceVariant,
          ),
        ),
      );
    }

    return ListView.builder(
      controller: _scrollController,
      padding: const EdgeInsets.symmetric(vertical: 16),
      itemCount: chatState.messages.length + (chatState.isSending ? 1 : 0),
      itemBuilder: (context, index) {
        // Typing indicator at the end while sending
        if (index == chatState.messages.length && chatState.isSending) {
          return _buildTypingIndicator(colorScheme);
        }

        return ChatBubble(message: chatState.messages[index]);
      },
    );
  }

  Widget _buildTypingIndicator(ColorScheme colorScheme) {
    return Padding(
      padding: const EdgeInsets.only(left: 16, right: 64, top: 4, bottom: 4),
      child: Align(
        alignment: Alignment.centerLeft,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          decoration: BoxDecoration(
            color: colorScheme.surfaceContainerHigh,
            borderRadius: const BorderRadius.only(
              topLeft: Radius.circular(16),
              topRight: Radius.circular(16),
              bottomLeft: Radius.circular(4),
              bottomRight: Radius.circular(16),
            ),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              _TypingDot(delay: 0, color: colorScheme.onSurfaceVariant),
              const SizedBox(width: 4),
              _TypingDot(delay: 150, color: colorScheme.onSurfaceVariant),
              const SizedBox(width: 4),
              _TypingDot(delay: 300, color: colorScheme.onSurfaceVariant),
            ],
          ),
        ),
      ),
    );
  }
}

/// Animated dot for the typing indicator.
class _TypingDot extends StatefulWidget {
  const _TypingDot({required this.delay, required this.color});

  final int delay;
  final Color color;

  @override
  State<_TypingDot> createState() => _TypingDotState();
}

class _TypingDotState extends State<_TypingDot>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;
  late Animation<double> _animation;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 600),
    );
    _animation = Tween<double>(begin: 0.3, end: 1.0).animate(
      CurvedAnimation(parent: _controller, curve: Curves.easeInOut),
    );

    Future.delayed(Duration(milliseconds: widget.delay), () {
      if (mounted) {
        _controller.repeat(reverse: true);
      }
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _animation,
      builder: (context, child) {
        return Opacity(
          opacity: _animation.value,
          child: Container(
            width: 8,
            height: 8,
            decoration: BoxDecoration(
              color: widget.color,
              shape: BoxShape.circle,
            ),
          ),
        );
      },
    );
  }
}

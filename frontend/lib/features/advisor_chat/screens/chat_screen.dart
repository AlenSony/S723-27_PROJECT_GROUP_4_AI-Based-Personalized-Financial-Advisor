import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/app_colors.dart';
import '../providers/chat_provider.dart';
import '../widgets/chat_bubble.dart';
import '../widgets/chat_input_bar.dart';

class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({
    super.key,
    this.recommendationId,
    this.recommendationTitle,
  });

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
    Future.microtask(() {
      if (!mounted) return;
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

  void _scrollToBottom({bool animated = true}) {
    if (!mounted || !_scrollController.hasClients) return;
    final position = _scrollController.position;
    if (animated && !MediaQuery.disableAnimationsOf(context)) {
      position.animateTo(
        position.minScrollExtent,
        duration: const Duration(milliseconds: 240),
        curve: Curves.easeOutCubic,
      );
    } else {
      position.jumpTo(position.minScrollExtent);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(chatProvider);
    final chat = ref.read(chatProvider.notifier);

    ref.listen<ChatState>(chatProvider, (previous, next) {
      final restored = previous?.isInitializing == true && !next.isInitializing;
      final startedSending = previous?.isSending != true && next.isSending;
      final receivedMessage = previous?.messages.length != next.messages.length;
      final wasNearBottom = !_scrollController.hasClients ||
          !_scrollController.position.hasContentDimensions ||
          _scrollController.position.extentBefore < 96;
      if (restored || startedSending || (receivedMessage && wasNearBottom)) {
        WidgetsBinding.instance.addPostFrameCallback(
          (_) => _scrollToBottom(animated: !restored),
        );
      }
    });

    return Scaffold(
      backgroundColor: AppColors.surfaceLight,
      appBar: AppBar(
        backgroundColor: AppColors.surfaceLight,
        surfaceTintColor: Colors.transparent,
        toolbarHeight: 68,
        shape: const Border(bottom: BorderSide(color: AppColors.borderLight)),
        leading: const BackButton(),
        titleSpacing: 0,
        titleTextStyle: Theme.of(context).textTheme.titleMedium,
        title: const Row(
          children: [
            ChatAdvisorMark(size: 36),
            SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Financial Advisor',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      color: AppColors.textPrimaryLight,
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  Text(
                    'AI chat',
                    style: TextStyle(
                      color: AppColors.textSecondaryLight,
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
      body: SafeArea(
        top: false,
        bottom: false,
        child: LayoutBuilder(
          builder: (context, constraints) {
            final gutter = math.max(16.0, (constraints.maxWidth - 744) / 2);
            return Column(
              children: [
                Expanded(
                  child: _buildBody(state, chat, gutter),
                ),
                if (state.isEndpointAvailable && !state.isInitializing)
                  Padding(
                    padding: EdgeInsets.symmetric(horizontal: gutter),
                    child: ChatInputBar(
                      onSend: chat.sendMessage,
                      isSending: state.isSending,
                      recommendationTitle: state.activeRecommendationTitle,
                      onClearContext: chat.clearRecommendationContext,
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _buildBody(ChatState state, ChatNotifier chat, double gutter) {
    final padding = EdgeInsets.fromLTRB(gutter, 24, gutter, 24);
    if (state.isInitializing) {
      return ListView(
        padding: padding,
        children: [
          Semantics(
            liveRegion: true,
            child: Text(
              'Loading conversation…',
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          ),
          const SizedBox(height: 12),
          const LinearProgressIndicator(
            color: AppColors.primary,
            backgroundColor: AppColors.surfaceSubtle,
            borderRadius: BorderRadius.all(Radius.circular(8)),
          ),
        ],
      );
    }

    if (!state.isEndpointAvailable) {
      return ListView(
        padding: padding.copyWith(top: 56),
        children: const [
          Align(
            alignment: Alignment.centerLeft,
            child: ChatAdvisorMark(size: 48),
          ),
          SizedBox(height: 16),
          Text(
            'Advisor chat is unavailable',
            style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700),
          ),
          SizedBox(height: 8),
          Text(
            'Check back later to continue your conversation.',
            style: TextStyle(color: AppColors.textSecondaryLight, height: 1.5),
          ),
        ],
      );
    }

    final messages = state.messages;
    final showWelcome = !state.isSending &&
        (messages.isEmpty || (messages.length == 1 && messages.first.isSystem));
    if (showWelcome) {
      return ListView(
        padding: padding.copyWith(top: gutter > 40 ? 60 : 36),
        children: [
          _ChatWelcome(
            introduction: messages.isEmpty ? null : messages.first.content,
            onSuggestionTap: chat.sendMessage,
          ),
        ],
      );
    }

    return Stack(
      alignment: Alignment.bottomCenter,
      children: [
        ListView.builder(
          controller: _scrollController,
          reverse: true,
          padding: padding,
          itemCount: messages.length + (state.isSending ? 1 : 0),
          itemBuilder: (context, index) {
            if (index == 0 && state.isSending) return const _TypingIndicator();

            final message = messages[
                messages.length - 1 - index + (state.isSending ? 1 : 0)];
            return ChatBubble(
              key: ObjectKey(message),
              message: message,
              onSuggestionTap: chat.sendMessage,
              suggestionsEnabled: !state.isSending,
            );
          },
        ),
        Positioned(
          right: gutter,
          bottom: 12,
          child: ListenableBuilder(
            listenable: _scrollController,
            builder: (context, child) {
              if (!_scrollController.hasClients ||
                  !_scrollController.position.hasContentDimensions ||
                  _scrollController.position.extentBefore < 200) {
                return const SizedBox.shrink();
              }
              return child!;
            },
            child: IconButton.filledTonal(
              tooltip: 'Jump to latest message',
              onPressed: _scrollToBottom,
              style: IconButton.styleFrom(
                backgroundColor: AppColors.surfaceAlt,
                foregroundColor: AppColors.primary,
                minimumSize: const Size.square(48),
                side: const BorderSide(color: AppColors.borderLight),
              ),
              icon: const Icon(Icons.arrow_downward_rounded, size: 20),
            ),
          ),
        ),
      ],
    );
  }
}

class _ChatWelcome extends StatelessWidget {
  const _ChatWelcome(
      {required this.introduction, required this.onSuggestionTap});

  final String? introduction;
  final ValueChanged<String> onSuggestionTap;

  static const _suggestions = [
    (Icons.pie_chart_outline_rounded, 'What was my highest expense category?'),
    (Icons.trending_down_rounded, 'How can I reduce discretionary spend?'),
    (Icons.savings_outlined, 'How do I reach a 20% savings rate?'),
    (Icons.shield_outlined, 'Analyze my emergency fund needs'),
  ];

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const ChatAdvisorMark(size: 52),
        const SizedBox(height: 22),
        Semantics(
          header: true,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 480),
            child: const Text(
              'What would you like to understand?',
              style: TextStyle(
                color: AppColors.textPrimaryLight,
                fontSize: 34,
                fontWeight: FontWeight.w700,
                height: 1.12,
                letterSpacing: -1.1,
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 460),
          child: Text(
            introduction ??
                'Ask about your spending, savings, or loan options.',
            style: const TextStyle(
              color: AppColors.textSecondaryLight,
              fontSize: 15,
              height: 1.5,
            ),
          ),
        ),
        const SizedBox(height: 32),
        const Text(
          'Suggested questions',
          style: TextStyle(
            color: AppColors.textSecondaryLight,
            fontSize: 13,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 10),
        LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth >= 600
                ? (constraints.maxWidth - 12) / 2
                : constraints.maxWidth;
            return Wrap(
              spacing: 12,
              runSpacing: 8,
              children: [
                for (final (icon, question) in _suggestions)
                  SizedBox(
                    width: width,
                    child: ChatPromptButton(
                      icon: icon,
                      label: question,
                      onPressed: () => onSuggestionTap(question),
                    ),
                  ),
              ],
            );
          },
        ),
      ],
    );
  }
}

class _TypingIndicator extends StatelessWidget {
  const _TypingIndicator();

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const ChatAdvisorMark(size: 32),
          const SizedBox(width: 12),
          Flexible(
            child: Padding(
              padding: const EdgeInsets.only(top: 7),
              child: Semantics(
                liveRegion: true,
                child: const Text(
                  'Advisor is preparing a reply…',
                  style: TextStyle(
                    color: AppColors.textSecondaryLight,
                    fontSize: 14,
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

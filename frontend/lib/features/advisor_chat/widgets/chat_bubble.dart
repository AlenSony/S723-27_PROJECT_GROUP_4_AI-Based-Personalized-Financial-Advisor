/// Widget displaying a single chat message bubble in the financial advisor chat.
///
/// Modernized: subtle entrance animation, gradient user bubble, lightweight
/// inline markdown (bold) rendering for assistant text, long-press to copy,
/// and a refined "glass" insight embed card.
library;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/constants/app_colors.dart';
import '../models/chat_message.dart';
import 'loan_scheme_card.dart';

class ChatBubble extends StatefulWidget {
  const ChatBubble({
    super.key,
    required this.message,
    this.onSuggestionTap,
  });

  final ChatMessage message;
  final void Function(String prompt)? onSuggestionTap;

  @override
  State<ChatBubble> createState() => _ChatBubbleState();
}

class _ChatBubbleState extends State<ChatBubble> {
  @override
  Widget build(BuildContext context) {
    final message = widget.message;

    Widget bubble;
    if (message.isSystem) {
      bubble = _buildSystemBubble(context);
    } else if (message.isUser) {
      bubble = _buildUserBubble(context);
    } else {
      bubble = _buildAssistantBubble(context);
    }

    // ── Entrance animation: soft fade + upward slide ──────────────────────
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 280),
      curve: Curves.easeOutCubic,
      builder: (context, value, child) {
        return Opacity(
          opacity: value,
          child: Transform.translate(
            offset: Offset(0, (1 - value) * 10),
            child: child,
          ),
        );
      },
      child: bubble,
    );
  }

  void _copyToClipboard(BuildContext context, String text) {
    Clipboard.setData(ClipboardData(text: text));
    HapticFeedback.selectionClick();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        behavior: SnackBarBehavior.floating,
        backgroundColor: Colors.grey.shade900,
        duration: const Duration(seconds: 1, milliseconds: 200),
        width: 160,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
        ),
        content: const Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.check_rounded, size: 16, color: Colors.white),
            SizedBox(width: 8),
            Text('Copied', style: TextStyle(color: Colors.white, fontSize: 13)),
          ],
        ),
      ),
    );
  }

  // ── System Disclaimer — clean, borderless soft pill ──────────────────────
  Widget _buildSystemBubble(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: AppColors.surfaceSubtle,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 2),
              child: Icon(
                Icons.verified_user_rounded,
                size: 16,
                color: AppColors.textMuted,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                widget.message.content,
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w500,
                  color: AppColors.textSecondaryLight,
                  height: 1.5,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── User Bubble — soft gradient fill + white text, 20px radius ──────────
  Widget _buildUserBubble(BuildContext context) {
    final message = widget.message;
    return Padding(
      padding: const EdgeInsets.only(left: 64, right: 20, top: 6, bottom: 6),
      child: Align(
        alignment: Alignment.centerRight,
        child: GestureDetector(
          onLongPress: () => _copyToClipboard(context, message.content),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  AppColors.primary,
                  AppColors.primary.withValues(alpha: 0.85),
                ],
              ),
              borderRadius: const BorderRadius.only(
                topLeft: Radius.circular(20),
                topRight: Radius.circular(20),
                bottomLeft: Radius.circular(20),
                bottomRight: Radius.circular(4), // Tail
              ),
              boxShadow: [
                BoxShadow(
                  color: AppColors.primary.withValues(alpha: 0.18),
                  blurRadius: 12,
                  offset: const Offset(0, 6),
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  message.content,
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w500,
                    color: Colors.white,
                    height: 1.4,
                  ),
                ),
                const SizedBox(height: 4),
                Icon(
                  Icons.done_all_rounded,
                  size: 14,
                  color: Colors.white.withValues(alpha: 0.65),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  // ── Assistant Bubble — white card, subtle shadow, modern avatar ─────────
  Widget _buildAssistantBubble(BuildContext context) {
    final message = widget.message;
    final insightEmbed = _detectInsightEmbed(message.content);

    return Padding(
      padding: const EdgeInsets.only(left: 20, right: 52, top: 8, bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildAvatar(),
          const SizedBox(width: 12),
          Expanded(
            child: GestureDetector(
              onLongPress: () => _copyToClipboard(context, message.content),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(
                        horizontal: 18, vertical: 14),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: const BorderRadius.only(
                        topLeft: Radius.circular(4), // Tail
                        topRight: Radius.circular(20),
                        bottomLeft: Radius.circular(20),
                        bottomRight: Radius.circular(20),
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withValues(alpha: 0.03),
                          blurRadius: 14,
                          offset: const Offset(0, 6),
                        ),
                      ],
                      border:
                          Border.all(color: AppColors.surfaceSubtle, width: 1.5),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _RichAssistantText(text: message.content),
                        if (insightEmbed != null) ...[
                          const SizedBox(height: 16),
                          _FinancialInsightCard(
                            title: insightEmbed.title,
                            body: insightEmbed.body,
                            actionLabel: insightEmbed.actionLabel,
                            onAction: widget.onSuggestionTap != null &&
                                    insightEmbed.followUpPrompt != null
                                ? () => widget.onSuggestionTap!(
                                    insightEmbed.followUpPrompt!)
                                : null,
                          ),
                        ],
                        if (message.structuredResponse?['schemes'] != null)
                          ...((message.structuredResponse!['schemes'] as List)
                              .take(5)
                              .map((scheme) =>
                                  LoanSchemeCard(scheme: scheme as Map<String, dynamic>))),
                      ],
                    ),
                  ),
                  if (message.followUpQuestions.isNotEmpty &&
                      widget.onSuggestionTap != null) ...[
                    const SizedBox(height: 8),
                    _buildFollowUpQuestions(message.followUpQuestions),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFollowUpQuestions(List<String> questions) {
    return Wrap(
      spacing: 6,
      runSpacing: 6,
      children: questions.map((q) {
        return InkWell(
          onTap: () => widget.onSuggestionTap!(q),
          borderRadius: BorderRadius.circular(14),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(
                color: AppColors.primary.withValues(alpha: 0.28),
                width: 1.2,
              ),
              boxShadow: [
                BoxShadow(
                  color: AppColors.primary.withValues(alpha: 0.04),
                  blurRadius: 6,
                  offset: const Offset(0, 2),
                ),
              ],
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(
                  Icons.subdirectory_arrow_right_rounded,
                  size: 14,
                  color: AppColors.primary,
                ),
                const SizedBox(width: 6),
                Flexible(
                  child: Text(
                    q,
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: AppColors.primary,
                    ),
                  ),
                ),
              ],
            ),
          ),
        );
      }).toList(),
    );
  }

  Widget _buildAvatar() {
    return Container(
      width: 32,
      height: 32,
      margin: const EdgeInsets.only(top: 2),
      decoration: BoxDecoration(
        color: AppColors.primary.withValues(alpha: 0.1),
        shape: BoxShape.circle,
      ),
      child: Center(
        child: Container(
          width: 24,
          height: 24,
          decoration: const BoxDecoration(
            color: AppColors.primary,
            shape: BoxShape.circle,
          ),
          child: const Icon(
            Icons.auto_awesome_rounded,
            size: 14,
            color: Colors.white,
          ),
        ),
      ),
    );
  }

  /// Parses text for structured recommendation / insight signals.
  _InsightData? _detectInsightEmbed(String text) {
    final lower = text.toLowerCase();

    if (lower.contains('recommendation:') ||
        lower.contains('action step:') ||
        lower.contains('actionable tip:')) {
      final lines = text.split('\n');
      for (final line in lines) {
        final trimmed = line.trim();
        if (trimmed.toLowerCase().startsWith('recommendation:') ||
            trimmed.toLowerCase().startsWith('action step:') ||
            trimmed.toLowerCase().startsWith('actionable tip:')) {
          final parts = trimmed.split(':');
          final title = parts.first.trim();
          final body = parts.sublist(1).join(':').trim();
          return _InsightData(
            title: title.toUpperCase(),
            body: body,
            actionLabel: 'Explore step',
            followUpPrompt: 'How do I implement this $title?',
          );
        }
      }
    }

    if ((lower.contains('save') ||
            lower.contains('cut back') ||
            lower.contains('budget')) &&
        text.contains('₹')) {
      final lines = text.split('\n');
      for (final line in lines) {
        if (line.contains('₹') &&
            (line.toLowerCase().contains('save') ||
                line.toLowerCase().contains('cap'))) {
          return _InsightData(
            title: 'POTENTIAL SAVINGS',
            body: line.trim().replaceAll(RegExp(r'^[-*•]\s*'), ''),
            actionLabel: 'Ask follow-up',
            followUpPrompt:
                'Can you break down how this savings is calculated?',
          );
        }
      }
    }

    return null;
  }
}

// ── Lightweight inline markdown (bold only) for assistant text ─────────────
// Keeps the dependency-free footprint of the original file while giving
// LLM output (which frequently uses **bold**) a properly styled render
// instead of showing raw asterisks.

class _RichAssistantText extends StatelessWidget {
  const _RichAssistantText({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    final spans = <TextSpan>[];
    final pattern = RegExp(r'\*\*(.+?)\*\*');
    int cursor = 0;

    for (final match in pattern.allMatches(text)) {
      if (match.start > cursor) {
        spans.add(TextSpan(text: text.substring(cursor, match.start)));
      }
      spans.add(TextSpan(
        text: match.group(1),
        style: const TextStyle(fontWeight: FontWeight.w800),
      ));
      cursor = match.end;
    }
    if (cursor < text.length) {
      spans.add(TextSpan(text: text.substring(cursor)));
    }

    return RichText(
      text: TextSpan(
        style: const TextStyle(
          fontSize: 15,
          fontWeight: FontWeight.w500,
          color: AppColors.textPrimaryLight,
          height: 1.5,
        ),
        children: spans,
      ),
    );
  }
}

// ── Financial Insight Embed Card ───────────────────────────────────────────

class _FinancialInsightCard extends StatelessWidget {
  const _FinancialInsightCard({
    required this.title,
    required this.body,
    this.actionLabel,
    this.onAction,
  });

  final String title;
  final String body;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    const accentColor = AppColors.income;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            accentColor.withValues(alpha: 0.07),
            accentColor.withValues(alpha: 0.02),
          ],
        ),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: accentColor.withValues(alpha: 0.15),
          width: 1.5,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 6,
                height: 6,
                decoration: const BoxDecoration(
                  color: accentColor,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                title,
                style: const TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.6,
                  color: accentColor,
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            body,
            style: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w500,
              color: AppColors.textPrimaryLight,
              height: 1.45,
            ),
          ),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 14),
            InkWell(
              onTap: onAction,
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding:
                    const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      actionLabel!,
                      style: const TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: AppColors.primary,
                      ),
                    ),
                    const SizedBox(width: 4),
                    const Icon(
                      Icons.arrow_forward_rounded,
                      size: 16,
                      color: AppColors.primary,
                    ),
                  ],
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

// ── Internal data holder ───────────────────────────────────────────────────

class _InsightData {
  const _InsightData({
    required this.title,
    required this.body,
    this.actionLabel,
    this.followUpPrompt,
  });

  final String title;
  final String body;
  final String? actionLabel;
  final String? followUpPrompt;
}
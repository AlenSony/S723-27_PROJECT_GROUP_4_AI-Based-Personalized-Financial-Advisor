/// Widget displaying a single chat message bubble in the financial advisor chat.
///
/// Theme mirrors the premium analytical UI:
///  - User bubble: charcoal primary fill with pure white text and 20px radiuses.
///  - Assistant bubble: pure white card with a subtle shadow and soft border.
///    Avatar uses the nested-circle brand mark style.
///  - System bubble: clean, borderless soft grey pill.
///  - Insight embeds: smoothly tinted cards with 16px radiuses and integrated actions.
import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';
import '../models/chat_message.dart';

class ChatBubble extends StatelessWidget {
  const ChatBubble({
    super.key,
    required this.message,
    this.onSuggestionTap,
  });

  final ChatMessage message;
  final void Function(String prompt)? onSuggestionTap;

  @override
  Widget build(BuildContext context) {
    if (message.isSystem) return _buildSystemBubble(context);
    if (message.isUser) return _buildUserBubble(context);
    return _buildAssistantBubble(context);
  }

  // ── System Disclaimer — Clean, borderless soft pill ──────────────────────────
  Widget _buildSystemBubble(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: Colors.grey.shade100,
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
                color: Colors.grey.shade500,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                message.content,
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w500,
                  color: Colors.grey.shade600,
                  height: 1.5,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── User Bubble — charcoal fill + white text, modern 20px radius ───────────
  Widget _buildUserBubble(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 64, right: 20, top: 6, bottom: 6),
      child: Align(
        alignment: Alignment.centerRight,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          decoration: const BoxDecoration(
            color: AppColors.primary,
            borderRadius: BorderRadius.only(
              topLeft: Radius.circular(20),
              topRight: Radius.circular(20),
              bottomLeft: Radius.circular(20),
              bottomRight: Radius.circular(4), // Tail
            ),
          ),
          child: Text(
            message.content,
            style: const TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w500,
              color: Colors.white,
              height: 1.4,
            ),
          ),
        ),
      ),
    );
  }

  // ── Assistant Bubble — white card, subtle shadow, modern avatar ────────────
  Widget _buildAssistantBubble(BuildContext context) {
    final insightEmbed = _detectInsightEmbed(message.content);

    return Padding(
      padding: const EdgeInsets.only(left: 20, right: 52, top: 8, bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Nested-circle Avatar — mirrors the premium brand-mark icon
          Container(
            width: 32,
            height: 32,
            margin: const EdgeInsets.only(top: 2),
            decoration: BoxDecoration(
              color: AppColors.primary.withOpacity(0.1),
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
          ),
          const SizedBox(width: 12),

          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // White card with subtle shadow and 1.5px border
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
                        color: Colors.black.withOpacity(0.02),
                        blurRadius: 10,
                        offset: const Offset(0, 4),
                      ),
                    ],
                    border: Border.all(color: Colors.grey.shade100, width: 1.5),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        message.content,
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w500,
                          color: AppColors.textPrimaryLight,
                          height: 1.5,
                        ),
                      ),
                      if (insightEmbed != null) ...[
                        const SizedBox(height: 16),
                        _FinancialInsightCard(
                          title: insightEmbed.title,
                          body: insightEmbed.body,
                          actionLabel: insightEmbed.actionLabel,
                          onAction: onSuggestionTap != null &&
                                  insightEmbed.followUpPrompt != null
                              ? () =>
                                  onSuggestionTap!(insightEmbed.followUpPrompt!)
                              : null,
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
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

// ── Financial Insight Embed Card ───────────────────────────────────────────
// Styled like a modern premium action card: 16px radius, soft colored border,
// and matching tinted background.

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
    // Using a subtle green (income) tint to denote positive financial insights
    const accentColor = AppColors.income; 

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: accentColor.withOpacity(0.05),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: accentColor.withOpacity(0.15),
          width: 1.5,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Label row — accent dot + uppercase category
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
            // "Explore step" link — prominent clickable style
            InkWell(
              onTap: onAction,
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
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
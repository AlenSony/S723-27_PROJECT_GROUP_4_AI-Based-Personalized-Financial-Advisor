/// Widget displaying a single chat message bubble in the financial advisor chat.
///
/// Design Standards:
/// - User messages: dark ink (#0F172A) background with pure white text.
/// - Assistant messages: flat pure white background with 1px subtle border (#E2E8F0),
///   accompanied by a left-aligned micro advisor avatar (28px circle).
/// - System messages: subtle surface layer (#F8F9FA) with 1px border.
/// - Financial Insight Embeds: high-clarity actionable cards embedded within
///   assistant responses for financial recommendations and action steps.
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
    if (message.isSystem) {
      return _buildSystemBubble(context);
    }
    if (message.isUser) {
      return _buildUserBubble(context);
    }
    return _buildAssistantBubble(context);
  }

  // ── System Disclaimer Bubble ───────────────────────────────────────────────
  Widget _buildSystemBubble(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.surfaceLayer,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: AppColors.border, width: 1),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Padding(
              padding: EdgeInsets.only(top: 1),
              child: Icon(
                Icons.verified_user_outlined,
                size: 16,
                color: AppColors.textSecondary,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                message.content,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textSecondary,
                  height: 1.45,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── User Bubble ────────────────────────────────────────────────────────────
  Widget _buildUserBubble(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 60, right: 16, top: 4, bottom: 6),
      child: Align(
        alignment: Alignment.centerRight,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: const BoxDecoration(
            color: AppColors.primary,
            borderRadius: BorderRadius.only(
              topLeft: Radius.circular(16),
              topRight: Radius.circular(16),
              bottomLeft: Radius.circular(16),
              bottomRight: Radius.circular(4),
            ),
          ),
          child: Text(
            message.content,
            style: const TextStyle(
              fontSize: 14,
              color: Colors.white,
              height: 1.45,
            ),
          ),
        ),
      ),
    );
  }

  // ── Assistant Bubble with Micro Avatar & Embeds ────────────────────────────
  Widget _buildAssistantBubble(BuildContext context) {
    // Extract any structured recommendation/insight embeds from text
    final insightEmbed = _detectInsightEmbed(message.content);

    return Padding(
      padding: const EdgeInsets.only(left: 16, right: 48, top: 6, bottom: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Left-aligned micro advisor avatar
          Container(
            width: 28,
            height: 28,
            margin: const EdgeInsets.only(top: 2),
            decoration: BoxDecoration(
              color: AppColors.surfaceLayer,
              shape: BoxShape.circle,
              border: Border.all(color: AppColors.border, width: 1),
            ),
            child: const Center(
              child: Icon(
                Icons.auto_awesome_rounded,
                size: 14,
                color: AppColors.primary,
              ),
            ),
          ),
          const SizedBox(width: 10),

          // Message bubble content
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  decoration: BoxDecoration(
                    color: AppColors.surface,
                    borderRadius: const BorderRadius.only(
                      topLeft: Radius.circular(4),
                      topRight: Radius.circular(16),
                      bottomLeft: Radius.circular(16),
                      bottomRight: Radius.circular(16),
                    ),
                    border: Border.all(color: AppColors.border, width: 1),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        message.content,
                        style: const TextStyle(
                          fontSize: 14,
                          color: AppColors.textPrimary,
                          height: 1.5,
                        ),
                      ),
                      // Actionable financial insight embed if detected
                      if (insightEmbed != null) ...[
                        const SizedBox(height: 12),
                        _FinancialInsightCard(
                          title: insightEmbed.title,
                          body: insightEmbed.body,
                          actionLabel: insightEmbed.actionLabel,
                          onAction: onSuggestionTap != null && insightEmbed.followUpPrompt != null
                              ? () => onSuggestionTap!(insightEmbed.followUpPrompt!)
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

  /// Parses text for structured recommendation signals
  _InsightData? _detectInsightEmbed(String text) {
    final lower = text.toLowerCase();
    
    // Check for explicit recommendation patterns
    if (lower.contains('recommendation:') || lower.contains('action step:') || lower.contains('actionable tip:')) {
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

    // Check for savings or budget recommendation mentions with rupee figures
    if ((lower.contains('save') || lower.contains('cut back') || lower.contains('budget')) &&
        text.contains('₹')) {
      // Find the line containing ₹
      final lines = text.split('\n');
      for (final line in lines) {
        if (line.contains('₹') && (line.toLowerCase().contains('save') || line.toLowerCase().contains('cap'))) {
          return _InsightData(
            title: 'POTENTIAL SAVINGS',
            body: line.trim().replaceAll(RegExp(r'^[-*•]\s*'), ''),
            actionLabel: 'Ask follow-up',
            followUpPrompt: 'Can you break down how this savings is calculated?',
          );
        }
      }
    }

    return null;
  }
}

// ── Financial Insight Card Embed ─────────────────────────────────────────────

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
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.surfaceLayer,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppColors.border, width: 1),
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
                  color: AppColors.income,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 6),
              Text(
                title,
                style: const TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 0.6,
                  color: AppColors.income,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            body,
            style: const TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w500,
              color: AppColors.textPrimary,
              height: 1.4,
            ),
          ),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 10),
            InkWell(
              onTap: onAction,
              borderRadius: BorderRadius.circular(6),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    actionLabel!,
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: AppColors.primary,
                    ),
                  ),
                  const SizedBox(width: 4),
                  const Icon(
                    Icons.arrow_forward_rounded,
                    size: 14,
                    color: AppColors.primary,
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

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

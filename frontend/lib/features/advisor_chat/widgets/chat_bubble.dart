import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/constants/app_colors.dart';
import '../../loan_based_recommendation_agent/widgets/loan_recommendation_footer.dart';
import '../../loan_based_recommendation_agent/widgets/loan_scenario_card.dart';
import '../../loan_based_recommendation_agent/widgets/loan_tenure_warning.dart';
import '../models/chat_message.dart';
import 'loan_scheme_card.dart';
import 'stock_comparison_card.dart';
import 'fund_chat_action.dart';

class ChatBubble extends StatelessWidget {
  const ChatBubble({
    super.key,
    required this.message,
    this.onSuggestionTap,
    this.suggestionsEnabled = true,
  });

  final ChatMessage message;
  final ValueChanged<String>? onSuggestionTap;
  final bool suggestionsEnabled;

  @override
  Widget build(BuildContext context) {
    if (message.isSystem) {
      return Padding(
        padding: const EdgeInsets.only(bottom: 16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Padding(
              padding: EdgeInsets.only(top: 2),
              child: Icon(
                Icons.info_outline_rounded,
                size: 17,
                color: AppColors.textSecondaryLight,
              ),
            ),
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                message.content,
                style: const TextStyle(
                  color: AppColors.textSecondaryLight,
                  fontSize: 13,
                  height: 1.5,
                ),
              ),
            ),
          ],
        ),
      );
    }

    final time = MaterialLocalizations.of(context).formatTimeOfDay(
      TimeOfDay.fromDateTime(message.timestamp.toLocal()),
      alwaysUse24HourFormat: MediaQuery.alwaysUse24HourFormatOf(context),
    );

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: message.isUser
          ? _buildUserMessage(context, time)
          : _buildAssistantMessage(context, time),
    );
  }

  Future<void> _copyToClipboard(BuildContext context) async {
    await Clipboard.setData(ClipboardData(text: message.content));
    if (!context.mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        const SnackBar(
          content: Text('Message copied'),
          duration: Duration(seconds: 2),
        ),
      );
  }

  Widget _buildUserMessage(BuildContext context, String time) {
    return Align(
      alignment: Alignment.centerRight,
      child: Padding(
        padding: const EdgeInsets.only(left: 32),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 520),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              _buildMessageLabel('You', time, Alignment.centerRight),
              const SizedBox(height: 6),
              GestureDetector(
                onLongPress: () => _copyToClipboard(context),
                child: DecoratedBox(
                  decoration: const BoxDecoration(
                    color: AppColors.surfaceAlt,
                    borderRadius: BorderRadius.only(
                      topLeft: Radius.circular(18),
                      topRight: Radius.circular(6),
                      bottomLeft: Radius.circular(18),
                      bottomRight: Radius.circular(18),
                    ),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                        horizontal: 16, vertical: 12),
                    child: Text(
                      message.content,
                      style: const TextStyle(
                        color: AppColors.textPrimaryLight,
                        fontSize: 15,
                        height: 1.5,
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildAssistantMessage(BuildContext context, String time) {
    final insight = _detectInsightEmbed(message.content);
    final rawSchemes = message.structuredResponse?['schemes'];
    final schemes = rawSchemes is List
        ? rawSchemes.whereType<Map<String, dynamic>>()
        : const <Map<String, dynamic>>[];
    final loan = message.loanScenario;
    final loanOptions = message.loanOptions;
    final comparison = message.stockComparison;
    final send = onSuggestionTap;
    final compact = MediaQuery.sizeOf(context).width < 440;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const ChatAdvisorMark(size: 32),
            const SizedBox(width: 12),
            Expanded(
                child:
                    _buildMessageLabel('Advisor', time, Alignment.centerLeft)),
            IconButton(
              tooltip: 'Copy reply',
              onPressed: () => _copyToClipboard(context),
              color: AppColors.textSecondaryLight,
              icon: const Icon(Icons.content_copy_rounded, size: 17),
            ),
          ],
        ),
        Padding(
          padding: EdgeInsets.only(left: compact ? 0 : 44),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              GestureDetector(
                onLongPress: () => _copyToClipboard(context),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
                  child: _RichAssistantText(text: message.content),
                ),
              ),
              if (message.structuredResponse?['fund_action']
                  case final Map action)
                FundChatAction(action: action),
              if (comparison != null) ...[
                const SizedBox(height: 16),
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
                  child: StockComparisonCard(comparison: comparison),
                ),
              ],
              if (insight != null) ...[
                const SizedBox(height: 14),
                _FinancialInsightCard(
                  title: insight.title,
                  body: insight.body,
                ),
              ],
              if (loan != null) ...[
                const SizedBox(height: 16),
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
                  child: LoanScenarioCard(
                    initialTerms: loan.terms,
                    estimationNote: 'Edits apply to the simulator only.',
                  ),
                ),
                if (loanOptions == null && loan.catalogue.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  Text('Published loan products',
                      style: Theme.of(context).textTheme.titleSmall),
                  for (final product in loan.catalogue)
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 620),
                      child: LoanSchemeCard(scheme: product, isCatalogue: true),
                    ),
                ],
              ],
              if (loanOptions != null &&
                  loanOptions.availableSchemes.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text('Published loan products',
                    style: Theme.of(context).textTheme.titleSmall),
                for (final product in loanOptions.availableSchemes)
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 620),
                    child: LoanSchemeCard(
                      scheme: product,
                      isCatalogue: product['emi'] == null,
                    ),
                  ),
              ],
              if (loanOptions == null)
                for (final scheme in schemes.take(5))
                  LoanSchemeCard(scheme: scheme),
              if (message.followUpQuestions.isNotEmpty && send != null) ...[
                const SizedBox(height: 18),
                const Text(
                  'Follow-up questions',
                  style: TextStyle(
                    color: AppColors.textSecondaryLight,
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final question in message.followUpQuestions)
                      ChatPromptButton(
                        icon: Icons.subdirectory_arrow_right_rounded,
                        label: question,
                        onPressed:
                            suggestionsEnabled ? () => send(question) : null,
                      ),
                  ],
                ),
              ],
              if (loanOptions != null) ...[
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
                  child: LoanTenureWarning.forOffers(
                    amount: loanOptions.amount ?? loan?.terms.amount,
                    months: loanOptions.months ?? loan?.terms.months,
                    offers: [
                      for (final product in loanOptions.availableSchemes)
                        if (product['interest_rate'] case final num rate
                            when product['emi'] is num)
                          (
                            label:
                                '${product['institution']} · ${product['product_name']}',
                            rate: rate.toDouble(),
                          ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
                  child: LoanRecommendationFooter(
                    verdict: loanOptions.verdict,
                    message: loanOptions.message,
                    disclaimer: loanOptions.disclaimer,
                    availableCount: loanOptions.availableSchemes.length,
                    recommendedProducts: [
                      for (final scheme in schemes)
                        '${scheme['institution']} · ${scheme['product_name']}',
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildMessageLabel(String author, String time, Alignment alignment) {
    return Align(
      alignment: alignment,
      child: Wrap(
        spacing: 8,
        runSpacing: 2,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Text(
            author,
            style: const TextStyle(
              color: AppColors.textPrimaryLight,
              fontSize: 13,
              fontWeight: FontWeight.w700,
            ),
          ),
          Text(
            time,
            style: const TextStyle(
              color: AppColors.textSecondaryLight,
              fontSize: 12,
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
  });

  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    const accentColor = Color(0xFF067454);

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.successSubtle,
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
  });

  final String title;
  final String body;
}

class ChatAdvisorMark extends StatelessWidget {
  const ChatAdvisorMark({super.key, required this.size});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: AppColors.surfaceAlt,
        border: Border.all(color: AppColors.borderLight),
        borderRadius: BorderRadius.circular(size * 0.28),
      ),
      alignment: Alignment.center,
      child: Icon(
        Icons.query_stats_rounded,
        size: size * 0.55,
        color: AppColors.primary,
      ),
    );
  }
}

class ChatPromptButton extends StatelessWidget {
  const ChatPromptButton({
    super.key,
    required this.icon,
    required this.label,
    required this.onPressed,
  });

  final IconData icon;
  final String label;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton(
      onPressed: onPressed,
      style: OutlinedButton.styleFrom(
        alignment: Alignment.centerLeft,
        foregroundColor: AppColors.textPrimaryLight,
        disabledForegroundColor: AppColors.textSecondaryLight,
        backgroundColor: AppColors.surfaceLight,
        side: const BorderSide(color: AppColors.borderLight),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        minimumSize: const Size(48, 48),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        textStyle: Theme.of(context).textTheme.labelLarge,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            icon,
            size: 18,
            color: onPressed == null
                ? AppColors.textSecondaryLight
                : AppColors.primary,
          ),
          const SizedBox(width: 9),
          Flexible(child: Text(label)),
          const SizedBox(width: 8),
          const Icon(Icons.arrow_outward_rounded, size: 15),
        ],
      ),
    );
  }
}

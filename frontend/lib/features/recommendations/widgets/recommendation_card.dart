/// A card displaying a single financial recommendation.
///
/// Visually consistent with the existing card styling (elevation 0, 16px
/// border radius via CardTheme). Uses CategoryColors.forPriority() for the
/// priority color strip, and provides an expandable "Show the numbers"
/// section for auditability.
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/category_colors.dart';
import '../models/recommendation.dart';

class RecommendationCard extends StatelessWidget {
  const RecommendationCard({
    super.key,
    required this.recommendation,
  });

  final Recommendation recommendation;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final priorityColor = CategoryColors.forPriority(recommendation.priority);

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Priority strip + title row
          Container(
            decoration: BoxDecoration(
              border: Border(
                left: BorderSide(color: priorityColor, width: 4),
              ),
            ),
            padding: const EdgeInsets.fromLTRB(12, 16, 16, 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Priority badge + title
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 8, vertical: 3),
                      decoration: BoxDecoration(
                        color: priorityColor.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Text(
                        recommendation.priority.toUpperCase(),
                        style: textTheme.labelSmall?.copyWith(
                          color: priorityColor,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 0.5,
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        recommendation.title,
                        style: textTheme.titleSmall,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),

                // Summary
                Text(
                  recommendation.summary,
                  style: textTheme.bodyMedium,
                ),
                const SizedBox(height: 8),

                // Suggested action
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      Icons.lightbulb_outline,
                      size: 16,
                      color: colorScheme.primary,
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        recommendation.suggestedAction,
                        style: textTheme.bodySmall?.copyWith(
                          fontStyle: FontStyle.italic,
                          color: colorScheme.primary,
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          // Expandable evidence section
          if (recommendation.evidence.isNotEmpty)
            Theme(
              // Remove the default divider line above/below ExpansionTile
              data: Theme.of(context).copyWith(
                dividerColor: Colors.transparent,
              ),
              child: ExpansionTile(
                tilePadding: const EdgeInsets.symmetric(horizontal: 16),
                childrenPadding:
                    const EdgeInsets.fromLTRB(16, 0, 16, 12),
                title: Text(
                  'Show the numbers',
                  style: textTheme.labelMedium?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                  ),
                ),
                leading: Icon(
                  Icons.analytics_outlined,
                  size: 18,
                  color: colorScheme.onSurfaceVariant,
                ),
                children: [
                  ...recommendation.evidence.entries.map((entry) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 3),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            flex: 2,
                            child: Text(
                              _formatKey(entry.key),
                              style: textTheme.bodySmall?.copyWith(
                                color: colorScheme.onSurfaceVariant,
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            flex: 3,
                            child: Text(
                              _formatValue(entry.value),
                              style: textTheme.bodySmall?.copyWith(
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ],
                      ),
                    );
                  }),
                ],
              ),
            ),

          // Action buttons
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
            child: Align(
              alignment: Alignment.centerRight,
              child: OutlinedButton.icon(
                onPressed: () {
                  context.pushNamed(
                    'chat',
                    extra: {
                      'recommendation_id': recommendation.id,
                      'recommendation_title': recommendation.title,
                    },
                  );
                },
                icon: const Icon(Icons.chat_bubble_outline, size: 16),
                label: const Text('Ask about this'),
                style: OutlinedButton.styleFrom(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                  minimumSize: Size.zero,
                  textStyle: textTheme.labelMedium,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  /// Converts snake_case keys to Title Case for display.
  String _formatKey(String key) {
    return key
        .replaceAll('_', ' ')
        .split(' ')
        .map((w) =>
            w.isEmpty ? '' : '${w[0].toUpperCase()}${w.substring(1)}')
        .join(' ');
  }

  /// Formats evidence values for display. Numbers get comma-separated;
  /// everything else is toString'd.
  String _formatValue(dynamic value) {
    if (value is num) {
      // Format large numbers with commas
      if (value == value.roundToDouble()) {
        return value.toInt().toString().replaceAllMapped(
              RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
              (m) => '${m[1]},',
            );
      }
      return value.toStringAsFixed(2);
    }
    if (value is List) {
      return value.join(', ');
    }
    if (value is Map) {
      return value.entries.map((e) => '${e.key}: ${e.value}').join(', ');
    }
    return value.toString();
  }
}

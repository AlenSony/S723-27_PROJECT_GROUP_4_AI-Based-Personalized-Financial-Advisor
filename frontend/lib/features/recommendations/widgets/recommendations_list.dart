/// Renders the list of recommendation cards with loading and empty states.
///
/// Two distinct empty states:
/// 1. Endpoint returned empty list → user hasn't uploaded enough data yet.
/// 2. Endpoint doesn't exist (404/TODO) → feature not available yet.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/recommendations_provider.dart';
import 'recommendation_card.dart';

class RecommendationsList extends ConsumerWidget {
  const RecommendationsList({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final asyncState = ref.watch(recommendationsProvider);
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Section header
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 24, 16, 8),
          child: Row(
            children: [
              Icon(Icons.tips_and_updates_outlined,
                  size: 20, color: colorScheme.primary),
              const SizedBox(width: 8),
              Text('Recommendations', style: textTheme.titleMedium),
            ],
          ),
        ),

        asyncState.when(
          loading: () => const Padding(
            padding: EdgeInsets.all(32),
            child: Center(child: CircularProgressIndicator()),
          ),
          error: (_, __) => _buildEmptyState(
            context,
            icon: Icons.error_outline,
            message: 'Could not load recommendations.\nPlease try again later.',
          ),
          data: (state) {
            // Endpoint not available (404 / TODO fallback)
            if (!state.isEndpointAvailable) {
              return _buildEmptyState(
                context,
                icon: Icons.build_circle_outlined,
                message: "Insights aren't available yet — check back soon.",
              );
            }

            // Endpoint available but returned empty list
            if (state.recommendations.isEmpty) {
              return _buildEmptyState(
                context,
                icon: Icons.lightbulb_outline,
                message:
                    'No recommendations yet — upload a statement to get started.',
              );
            }

            // Render cards (already sorted by priority in the provider)
            return ListView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: state.recommendations.length,
              itemBuilder: (context, index) {
                return RecommendationCard(
                  recommendation: state.recommendations[index],
                );
              },
            );
          },
        ),
      ],
    );
  }

  Widget _buildEmptyState(
    BuildContext context, {
    required IconData icon,
    required String message,
  }) {
    final colorScheme = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 48, color: colorScheme.outline),
            const SizedBox(height: 16),
            Text(
              message,
              style: Theme.of(context).textTheme.bodyMedium,
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
}

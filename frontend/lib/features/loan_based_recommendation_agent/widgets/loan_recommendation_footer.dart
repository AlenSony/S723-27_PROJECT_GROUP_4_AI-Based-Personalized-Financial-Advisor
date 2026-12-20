import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';

class LoanRecommendationFooter extends StatelessWidget {
  const LoanRecommendationFooter({
    super.key,
    required this.verdict,
    required this.message,
    required this.disclaimer,
    required this.recommendedProducts,
    required this.availableCount,
  });

  final String verdict;
  final String message;
  final String disclaimer;
  final List<String> recommendedProducts;
  final int availableCount;

  @override
  Widget build(BuildContext context) {
    final (title, icon, color) = switch (verdict) {
      'recommended' => (
          'Recommended options',
          Icons.check_circle_outline_rounded,
          AppColors.success,
        ),
      'not_recommended' => (
          'Loan not recommended',
          Icons.warning_amber_rounded,
          AppColors.warning,
        ),
      'consider_with_caution' => (
          'Affordability warning',
          Icons.warning_amber_rounded,
          AppColors.warning,
        ),
      'no_matching_schemes' => (
          'No recommendation available',
          Icons.info_outline_rounded,
          AppColors.textSecondary,
        ),
      _ => (
          'Affordability unconfirmed',
          Icons.info_outline_rounded,
          AppColors.textSecondary,
        ),
    };
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (disclaimer.isNotEmpty) ...[
          Text(disclaimer, style: theme.textTheme.bodySmall),
          const SizedBox(height: 12),
        ],
        Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.07),
            border: Border.all(color: color.withValues(alpha: 0.30)),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(icon, color: color),
                  const SizedBox(width: 8),
                  Expanded(
                      child: Text(title, style: theme.textTheme.titleSmall)),
                ],
              ),
              if (message.isNotEmpty) ...[
                const SizedBox(height: 8),
                Text(message),
              ],
              if (verdict == 'recommended') ...[
                for (final product in recommendedProducts)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(product, style: theme.textTheme.labelLarge),
                  ),
                if (availableCount > recommendedProducts.length) ...[
                  const SizedBox(height: 8),
                  const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.warning_amber_rounded,
                          size: 18, color: AppColors.warning),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                            'The other listed products are for comparison only.'),
                      ),
                    ],
                  ),
                ],
              ],
            ],
          ),
        ),
      ],
    );
  }
}

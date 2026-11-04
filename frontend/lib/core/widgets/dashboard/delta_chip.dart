import 'package:flutter/material.dart';
import '../../theme/dashboard_theme_tokens.dart';

enum DeltaSentiment { positive, negative, neutral }

class DeltaChip extends StatelessWidget {
  final String label;
  final DeltaSentiment sentiment;
  final IconData? customIcon;
  final bool showIcon;

  const DeltaChip({
    super.key,
    required this.label,
    this.sentiment = DeltaSentiment.neutral,
    this.customIcon,
    this.showIcon = true,
  });

  factory DeltaChip.fromValue({
    Key? key,
    required double delta,
    required String suffix,
    bool isPositiveGood = true,
    bool isPercentage = true,
  }) {
    if (delta.abs() < 0.001) {
      return DeltaChip(
        key: key,
        label: '0.0$suffix',
        sentiment: DeltaSentiment.neutral,
        customIcon: Icons.remove_rounded,
      );
    }

    final isPositive = delta > 0;
    final DeltaSentiment sentiment;
    if (isPositive) {
      sentiment = isPositiveGood ? DeltaSentiment.positive : DeltaSentiment.negative;
    } else {
      sentiment = isPositiveGood ? DeltaSentiment.negative : DeltaSentiment.positive;
    }

    final prefix = isPositive ? '+' : '';
    final formattedDelta = isPercentage
        ? '$prefix${delta.toStringAsFixed(1)}%'
        : '$prefix${delta.toStringAsFixed(0)}';

    return DeltaChip(
      key: key,
      label: '$formattedDelta $suffix'.trim(),
      sentiment: sentiment,
      customIcon: isPositive ? Icons.arrow_upward_rounded : Icons.arrow_downward_rounded,
    );
  }

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);

    Color bg;
    Color fg;
    IconData icon;

    switch (sentiment) {
      case DeltaSentiment.positive:
        bg = tokens.positiveSubtle;
        fg = tokens.positive;
        icon = customIcon ?? Icons.arrow_upward_rounded;
        break;
      case DeltaSentiment.negative:
        bg = tokens.negativeSubtle;
        fg = tokens.negative;
        icon = customIcon ?? Icons.arrow_downward_rounded;
        break;
      case DeltaSentiment.neutral:
        bg = tokens.surfaceElevated;
        fg = tokens.inkSecondary;
        icon = customIcon ?? Icons.remove_rounded;
        break;
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(tokens.pillRadius),
        border: Border.all(
          color: sentiment == DeltaSentiment.neutral
              ? tokens.border
              : bg.withValues(alpha: 0.8),
          width: 1,
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (showIcon) ...[
            Icon(
              icon,
              size: 13,
              color: fg,
            ),
            const SizedBox(width: 4),
          ],
          Text(
            label,
            style: tokens.labelPill.copyWith(
              color: fg,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}

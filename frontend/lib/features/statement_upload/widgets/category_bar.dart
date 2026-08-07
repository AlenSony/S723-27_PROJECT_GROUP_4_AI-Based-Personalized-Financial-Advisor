/// A single row in the category breakdown list.
///
/// Shows:
///   • A colored dot matching the category's palette entry
///   • Category name and a proportional horizontal bar
///   • Amount and percentage right-aligned
///
/// [isTopCategory] makes the first 1–2 categories visually prominent
/// (larger bold text) since the user's primary question is "where is
/// most of my money going" and the answer should be scannable instantly.
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/theme/category_colors.dart';

class CategoryBar extends StatelessWidget {
  const CategoryBar({
    super.key,
    required this.category,
    required this.total,
    required this.percentage,
    required this.maxTotal,
    this.isTopCategory = false,
  });

  /// The category name (e.g. "Food & Delivery").
  final String category;

  /// This category's total spend in currency units.
  final double total;

  /// This category's percentage of total_spend (0–100).
  final double percentage;

  /// The highest total across all categories — used as the 100% bar reference.
  final double maxTotal;

  /// When true, renders with larger bold typography to draw attention.
  final bool isTopCategory;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;
    final catColor = CategoryColors.forCategory(category);

    final barFraction = maxTotal > 0 ? (total / maxTotal).clamp(0.0, 1.0) : 0.0;
    final amountStr = NumberFormat.currency(
      symbol: '₹',
      decimalDigits: 0,
    ).format(total);

    final nameStyle = isTopCategory
        ? textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)
        : textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w500);

    final amountStyle = isTopCategory
        ? textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w700,
            color: colorScheme.onSurface,
          )
        : textTheme.bodyMedium?.copyWith(
            fontWeight: FontWeight.w600,
            color: colorScheme.onSurface,
          );

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Top row: dot + name | amount + pct
          Row(
            children: [
              // Colored category dot
              Container(
                width: isTopCategory ? 12 : 10,
                height: isTopCategory ? 12 : 10,
                decoration: BoxDecoration(
                  color: catColor,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 10),

              // Category name (expands)
              Expanded(
                child: Text(
                  category,
                  style: nameStyle,
                  overflow: TextOverflow.ellipsis,
                ),
              ),

              const SizedBox(width: 12),

              // Amount + percentage
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(amountStr, style: amountStyle),
                  Text(
                    '${percentage.toStringAsFixed(1)}%',
                    style: textTheme.bodySmall?.copyWith(
                      color: colorScheme.onSurface.withValues(alpha: 0.55),
                    ),
                  ),
                ],
              ),
            ],
          ),

          const SizedBox(height: 8),

          // Proportional bar
          LayoutBuilder(
            builder: (context, constraints) {
              final barWidth = constraints.maxWidth * barFraction;
              return Stack(
                children: [
                  // Track
                  Container(
                    height: isTopCategory ? 8 : 6,
                    decoration: BoxDecoration(
                      color: colorScheme.onSurface.withValues(alpha: 0.07),
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                  // Fill
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 600),
                    curve: Curves.easeOutCubic,
                    height: isTopCategory ? 8 : 6,
                    width: barWidth,
                    decoration: BoxDecoration(
                      color: catColor,
                      borderRadius: BorderRadius.circular(8),
                      boxShadow: isTopCategory
                          ? [
                              BoxShadow(
                                color: catColor.withValues(alpha: 0.35),
                                blurRadius: 6,
                                offset: const Offset(0, 2),
                              )
                            ]
                          : null,
                    ),
                  ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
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

  final String category;
  final double total;
  final double percentage;
  final double maxTotal;
  final bool isTopCategory;

  @override
  Widget build(BuildContext context) {
    final catColor = CategoryColors.forCategory(category);

    final barFraction = maxTotal > 0 ? (total / maxTotal).clamp(0.0, 1.0) : 0.0;
    final amountStr = NumberFormat.currency(
      symbol: '₹',
      decimalDigits: 0,
    ).format(total);

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  color: catColor,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              const SizedBox(width: 10),

              Expanded(
                child: Text(
                  category,
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: isTopCategory ? FontWeight.w600 : FontWeight.w500,
                    color: AppColors.textPrimaryLight,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),

              const SizedBox(width: 12),

              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    amountStr,
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: isTopCategory ? FontWeight.w700 : FontWeight.w600,
                      color: AppColors.textPrimaryLight,
                      fontFeatures: const [FontFeature.tabularFigures()],
                    ),
                  ),
                  Text(
                    '${percentage.toStringAsFixed(1)}%',
                    style: const TextStyle(
                      fontSize: 12,
                      color: AppColors.textMuted,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
            ],
          ),

          const SizedBox(height: 8),

          // Flat Proportional Bar (No blur shadows)
          LayoutBuilder(
            builder: (context, constraints) {
              final barWidth = constraints.maxWidth * barFraction;
              return Stack(
                children: [
                  Container(
                    height: 5,
                    decoration: BoxDecoration(
                      color: AppColors.borderLight,
                      borderRadius: BorderRadius.circular(4),
                    ),
                  ),
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 400),
                    curve: Curves.easeOut,
                    height: 5,
                    width: barWidth,
                    decoration: BoxDecoration(
                      color: catColor,
                      borderRadius: BorderRadius.circular(4),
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


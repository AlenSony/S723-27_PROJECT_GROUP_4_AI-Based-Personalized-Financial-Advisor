/// Grouped/stacked bar chart showing income and expense breakdown by month.
///
/// Each month shows:
///   - Income bar (positive direction, green family)
///   - Stacked expense bar: Essential + Discretionary + Recurring Obligation +
///     Social Transfer + Unclassified Cash
///   - Savings shown as a distinct accent bar
///
/// Partial months are rendered with reduced opacity and a PartialMonthBadge
/// overlay to make it clear their totals are incomplete.
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';
import 'partial_month_badge.dart';

class MonthlyBarChart extends StatelessWidget {
  const MonthlyBarChart({super.key, required this.months});

  final List<MonthlySummary> months;

  @override
  Widget build(BuildContext context) {
    if (months.isEmpty) {
      return const SizedBox(height: 200, child: Center(child: Text('No data')));
    }

    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    // Find the max value for scaling.
    double maxY = 0;
    for (final m in months) {
      final incomeVal = m.totalIncome;
      final expenseVal = m.netExpense + m.totalSavings;
      if (incomeVal > maxY) maxY = incomeVal;
      if (expenseVal > maxY) maxY = expenseVal;
    }
    maxY = (maxY * 1.15).ceilToDouble(); // 15% headroom
    if (maxY == 0) maxY = 1000;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Text(
            'Monthly Overview',
            style: textTheme.titleLarge,
          ),
        ),
        const SizedBox(height: 4),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Text(
            'Income vs. spending breakdown by month',
            style: textTheme.bodySmall,
          ),
        ),
        const SizedBox(height: 16),

        // Legend
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Wrap(
            spacing: 16,
            runSpacing: 6,
            children: [
              _LegendDot(color: CategoryColors.forBucket('Income'), label: 'Income'),
              _LegendDot(color: CategoryColors.forBucket('Savings'), label: 'Savings'),
              _LegendDot(color: CategoryColors.forBucket('Essential'), label: 'Essential'),
              _LegendDot(color: CategoryColors.forBucket('Discretionary'), label: 'Discretionary'),
              _LegendDot(color: CategoryColors.forBucket('Recurring Obligation (Transfer)'), label: 'Obligations'),
              _LegendDot(color: CategoryColors.forBucket('Social/Discretionary (Transfer)'), label: 'Social/P2P'),
              _LegendDot(color: CategoryColors.forBucket('Unclassified Cash'), label: 'Cash'),
            ],
          ),
        ),

        const SizedBox(height: 16),

        // Chart
        SizedBox(
          height: 260,
          child: Padding(
            padding: const EdgeInsets.only(right: 20),
            child: BarChart(
              BarChartData(
                maxY: maxY,
                barTouchData: BarTouchData(
                  enabled: true,
                  touchTooltipData: BarTouchTooltipData(
                    getTooltipColor: (_) =>
                        colorScheme.surfaceContainerHighest,
                    tooltipRoundedRadius: 8,
                    getTooltipItem: (group, groupIndex, rod, rodIndex) {
                      final m = months[group.x];
                      final label = _shortMonth(m.month);
                      final value = NumberFormat.compact().format(rod.toY - rod.fromY);
                      final bucketName = rodIndex == 0
                          ? 'Income'
                          : rodIndex == 1
                              ? 'Savings'
                              : 'Expenses';
                      return BarTooltipItem(
                        '$label\n$bucketName: ₹$value',
                        TextStyle(
                          color: colorScheme.onSurface,
                          fontSize: 12,
                          fontWeight: FontWeight.w500,
                        ),
                      );
                    },
                  ),
                ),
                titlesData: FlTitlesData(
                  show: true,
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 36,
                      getTitlesWidget: (value, meta) {
                        final idx = value.toInt();
                        if (idx < 0 || idx >= months.length) {
                          return const SizedBox.shrink();
                        }
                        final m = months[idx];
                        return Padding(
                          padding: const EdgeInsets.only(top: 6),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                _shortMonth(m.month),
                                style: TextStyle(
                                  fontSize: 10,
                                  fontWeight: FontWeight.w500,
                                  color: m.isPartialMonth
                                      ? colorScheme.onSurface.withValues(alpha: 0.4)
                                      : colorScheme.onSurface.withValues(alpha: 0.7),
                                ),
                              ),
                              if (m.isPartialMonth)
                                const PartialMonthBadge(compact: true),
                            ],
                          ),
                        );
                      },
                    ),
                  ),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 50,
                      getTitlesWidget: (value, meta) {
                        if (value == 0) return const SizedBox.shrink();
                        return Text(
                          _formatCompact(value),
                          style: TextStyle(
                            fontSize: 10,
                            color: colorScheme.onSurface.withValues(alpha: 0.5),
                          ),
                        );
                      },
                    ),
                  ),
                  topTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: false),
                  ),
                  rightTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: false),
                  ),
                ),
                gridData: FlGridData(
                  show: true,
                  drawVerticalLine: false,
                  horizontalInterval: maxY / 4,
                  getDrawingHorizontalLine: (value) => const FlLine(
                    color: AppColors.gridLine,
                    strokeWidth: 1,
                  ),
                ),
                borderData: FlBorderData(show: false),
                barGroups: _buildBarGroups(),
                groupsSpace: months.length > 6 ? 8 : 16,
              ),
              duration: const Duration(milliseconds: 300),
            ),
          ),
        ),
      ],
    );
  }

  List<BarChartGroupData> _buildBarGroups() {
    return List.generate(months.length, (i) {
      final m = months[i];
      final isPartial = m.isPartialMonth;
      final alpha = isPartial ? 0.45 : 1.0;

      // Income bar (rod 0)
      final incomeColor = CategoryColors.forBucket('Income').withValues(alpha: alpha);

      // Savings bar (rod 1)
      final savingsColor = CategoryColors.forBucket('Savings').withValues(alpha: alpha);

      // Stacked expense bar (rod 2)
      final expenseSegments = <double>[
        m.totalEssential,
        m.totalDiscretionary,
        m.totalRecurringObligation,
        m.totalSocialTransfer,
        m.totalUnclassifiedCash,
        m.totalUnclassified,
      ];
      final expenseColors = <Color>[
        CategoryColors.forBucket('Essential').withValues(alpha: alpha),
        CategoryColors.forBucket('Discretionary').withValues(alpha: alpha),
        CategoryColors.forBucket('Recurring Obligation (Transfer)').withValues(alpha: alpha),
        CategoryColors.forBucket('Social/Discretionary (Transfer)').withValues(alpha: alpha),
        CategoryColors.forBucket('Unclassified Cash').withValues(alpha: alpha),
        CategoryColors.forBucket('Unclassified').withValues(alpha: alpha),
      ];

      // Build stacked rod sections.
      double runningY = 0;
      final stackedSections = <BarChartRodStackItem>[];
      for (int s = 0; s < expenseSegments.length; s++) {
        if (expenseSegments[s] > 0) {
          stackedSections.add(BarChartRodStackItem(
            runningY,
            runningY + expenseSegments[s],
            expenseColors[s],
          ));
          runningY += expenseSegments[s];
        }
      }

      final barWidth = months.length > 6 ? 8.0 : 12.0;

      return BarChartGroupData(
        x: i,
        barRods: [
          // Income
          BarChartRodData(
            toY: m.totalIncome,
            color: incomeColor,
            width: barWidth,
            borderRadius: BorderRadius.circular(3),
          ),
          // Savings
          BarChartRodData(
            toY: m.totalSavings,
            color: savingsColor,
            width: barWidth,
            borderRadius: BorderRadius.circular(3),
          ),
          // Stacked expenses
          BarChartRodData(
            toY: runningY,
            rodStackItems: stackedSections,
            color: Colors.transparent,
            width: barWidth,
            borderRadius: BorderRadius.circular(3),
          ),
        ],
        barsSpace: 2,
      );
    });
  }

  String _shortMonth(String yyyymm) {
    try {
      final dt = DateTime.parse('$yyyymm-01');
      return DateFormat('MMM').format(dt);
    } catch (_) {
      return yyyymm;
    }
  }

  String _formatCompact(double value) {
    if (value >= 100000) return '${(value / 100000).toStringAsFixed(1)}L';
    if (value >= 1000) return '${(value / 1000).toStringAsFixed(0)}K';
    return value.toStringAsFixed(0);
  }
}

// ── Legend dot ───────────────────────────────────────────────────────────────

class _LegendDot extends StatelessWidget {
  const _LegendDot({required this.color, required this.label});

  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 4),
        Text(
          label,
          style: TextStyle(
            fontSize: 10,
            color: Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.7),
          ),
        ),
      ],
    );
  }
}

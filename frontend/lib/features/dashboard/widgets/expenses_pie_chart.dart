import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../../core/theme/category_colors.dart';
import '../../../core/utils/currency_formatter.dart';

/// A glossy donut-style pie chart showing expense categories, inspired by the
/// reference design: total header, interactive donut, and a compact legend.
class ExpensesPieChart extends StatefulWidget {
  const ExpensesPieChart({
    super.key,
    required this.categories,
    required this.total,
  });

  /// Map of category name → total amount.
  final Map<String, double> categories;

  /// Overall spending total (used in the header).
  final double total;

  @override
  State<ExpensesPieChart> createState() => _ExpensesPieChartState();
}

class _ExpensesPieChartState extends State<ExpensesPieChart> {
  int _touchedIndex = -1;

  @override
  void didUpdateWidget(ExpensesPieChart oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.categories != widget.categories) {
      _touchedIndex = -1;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final entries = widget.categories.entries
        .where((e) => e.value.isFinite && e.value > 0)
        .toList()
      ..sort((a, b) {
        final order = b.value.compareTo(a.value);
        return order == 0 ? a.key.compareTo(b.key) : order;
      });

    if (entries.isEmpty) {
      return Padding(
        padding: const EdgeInsets.symmetric(vertical: 36),
        child: Center(
          child: Text(
            'No expenses recorded for this month.',
            style: theme.textTheme.bodyMedium?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
        ),
      );
    }

    // Compute the denominator for percentage calculation.
    final categorized = entries.fold(0.0, (sum, e) => sum + e.value);
    final denominator = widget.total.isFinite && widget.total > categorized
        ? widget.total
        : categorized;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // ── Chart + Legend row ──────────────────────────────────
        LayoutBuilder(builder: (context, constraints) {
          final chartSize = constraints.maxWidth < 420
              ? constraints.maxWidth * 0.52
              : 200.0;

          // For narrow screens, stack chart on top of legend.
          if (constraints.maxWidth < 360) {
            return Column(children: [
              SizedBox(
                height: chartSize,
                child: _buildPieChart(entries, denominator, chartSize),
              ),
              const SizedBox(height: 20),
              _buildLegend(entries, denominator, theme),
            ]);
          }

          return Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              // Legend on the left
              Expanded(
                flex: 4,
                child: _buildLegend(entries, denominator, theme),
              ),
              const SizedBox(width: 8),
              // Chart on the right
              SizedBox(
                width: chartSize,
                height: chartSize,
                child: _buildPieChart(entries, denominator, chartSize),
              ),
            ],
          );
        }),
      ],
    );
  }

  Widget _buildPieChart(
    List<MapEntry<String, double>> entries,
    double denominator,
    double chartSize,
  ) {
    return PieChart(
      PieChartData(
        pieTouchData: PieTouchData(
          touchCallback: (event, response) {
            if (!mounted) return;
            if (event.isInterestedForInteractions) {
              setState(() {
                _touchedIndex =
                    response?.touchedSection?.touchedSectionIndex ?? -1;
              });
            } else {
              setState(() => _touchedIndex = -1);
            }
          },
        ),
        startDegreeOffset: -90,
        sectionsSpace: 2.5,
        centerSpaceRadius: chartSize * 0.22,
        sections: _buildSections(entries, denominator, chartSize),
      ),
    );
  }

  List<PieChartSectionData> _buildSections(
    List<MapEntry<String, double>> entries,
    double denominator,
    double chartSize,
  ) {
    return List.generate(entries.length, (i) {
      final isTouched = i == _touchedIndex;
      final entry = entries[i];
      final pct = (entry.value / denominator * 100);
      final color = CategoryColors.forCategory(entry.key);
      final radius = isTouched ? chartSize * 0.33 : chartSize * 0.28;

      return PieChartSectionData(
        color: color,
        value: entry.value,
        radius: radius,
        title: isTouched ? '${pct.toStringAsFixed(1)}%' : '',
        titleStyle: const TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w700,
          color: Colors.white,
        ),
        titlePositionPercentageOffset: 0.55,
        // Glossy gradient effect via badgeWidget overlay
        borderSide: isTouched
            ? BorderSide(color: color.withValues(alpha: 0.4), width: 3)
            : BorderSide.none,
      );
    });
  }

  Widget _buildLegend(
    List<MapEntry<String, double>> entries,
    double denominator,
    ThemeData theme,
  ) {
    // Show up to 6 categories; group the rest as "Other".
    const maxVisible = 6;
    final visible = entries.take(maxVisible).toList();
    double otherTotal = 0;
    if (entries.length > maxVisible) {
      for (var i = maxVisible; i < entries.length; i++) {
        otherTotal += entries[i].value;
      }
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        for (final entry in visible)
          _LegendRow(
            color: CategoryColors.forCategory(entry.key),
            label: entry.key,
            amount: entry.value,
            isTouched: entries.indexOf(entry) == _touchedIndex,
          ),
        if (otherTotal > 0)
          _LegendRow(
            color: const Color(0xFFB2BEC3),
            label: 'Other',
            amount: otherTotal,
            isTouched: false,
          ),
      ],
    );
  }
}

class _LegendRow extends StatelessWidget {
  const _LegendRow({
    required this.color,
    required this.label,
    required this.amount,
    required this.isTouched,
  });

  final Color color;
  final String label;
  final double amount;
  final bool isTouched;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          // Colored dot
          AnimatedContainer(
            duration: const Duration(milliseconds: 200),
            width: isTouched ? 14 : 10,
            height: isTouched ? 14 : 10,
            decoration: BoxDecoration(
              color: color,
              shape: BoxShape.circle,
              boxShadow: isTouched
                  ? [
                      BoxShadow(
                        color: color.withValues(alpha: 0.5),
                        blurRadius: 6,
                        spreadRadius: 1,
                      )
                    ]
                  : null,
            ),
          ),
          const SizedBox(width: 10),
          // Amount + label stacked
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  CurrencyFormatter.formatRupees(amount),
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    fontSize: 15,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
                Text(
                  label,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                    fontSize: 12,
                  ),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

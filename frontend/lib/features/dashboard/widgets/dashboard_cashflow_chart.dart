import 'dart:math' as math;
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../monthly_report/models/monthly_report_model.dart';

class DashboardCashflowChart extends StatelessWidget {
  const DashboardCashflowChart({super.key, required this.months});
  final List<MonthlyIncomeExpense> months;

  static String monthLabel(String month) {
    final date = DateTime.tryParse('$month-01');
    return date == null ? month : DateFormat('MMM yy').format(date);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final sorted = [...months]..sort((a, b) => a.month.compareTo(b.month));
    final visible =
        sorted.length > 6 ? sorted.sublist(sorted.length - 6) : sorted;
    double safe(double value) => value.isFinite ? math.max(0, value) : 0;
    final peak = visible.fold(
        0.0,
        (value, month) => math.max(value,
            math.max(safe(month.totalIncome), safe(month.totalExpenditure))));
    // Rounded tick steps keep the currency axis understandable at any scale.
    final magnitude = peak > 0
        ? math.pow(10, (math.log(peak / 4) / math.ln10).floor()).toDouble()
        : 1.0;
    final step = peak > 0 ? (peak / 4 / magnitude).ceil() * magnitude : 250.0;
    final maxY = step * 5;
    final incomeColor = colors.primary;
    final spendingColor = Color.alphaBlend(
        colors.primary.withValues(alpha: 0.35), colors.surface);
    final summary = visible
        .map((m) =>
            '${monthLabel(m.month)}: income ${CurrencyFormatter.formatRupees(m.totalIncome)}, spending ${CurrencyFormatter.formatRupees(m.totalExpenditure)}${m.isPartialMonth ? ', partial month' : ''}')
        .join('. ');

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 16, runSpacing: 10, children: [
        _Legend(color: incomeColor, label: 'Income'),
        _Legend(color: spendingColor, label: 'Spending'),
      ]),
      const SizedBox(height: 32),
      Semantics(
          label: 'Monthly income and spending. $summary',
          child: ExcludeSemantics(
              child: SizedBox(
            height: 232,
            child: BarChart(
                BarChartData(
                  maxY: maxY,
                  minY: 0,
                  alignment: BarChartAlignment.spaceAround,
                  borderData: FlBorderData(show: false),
                  gridData: FlGridData(
                      drawVerticalLine: false,
                      horizontalInterval: step,
                      getDrawingHorizontalLine: (_) => FlLine(
                          color: colors.outline.withValues(alpha: 0.55),
                          strokeWidth: 1,
                          dashArray: [3, 5])),
                  titlesData: FlTitlesData(
                    topTitles: const AxisTitles(
                        sideTitles: SideTitles(showTitles: false)),
                    rightTitles: const AxisTitles(
                        sideTitles: SideTitles(showTitles: false)),
                    leftTitles: AxisTitles(
                        sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 58,
                            interval: step,
                            getTitlesWidget: (value, _) => Text(
                                CurrencyFormatter.formatCompact(value),
                                style: theme.textTheme.bodySmall
                                    ?.copyWith(fontSize: 11)))),
                    bottomTitles: AxisTitles(
                        sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 40,
                            getTitlesWidget: (value, _) {
                              final index = value.toInt();
                              if (index < 0 || index >= visible.length)
                                return const SizedBox.shrink();
                              return Padding(
                                  padding: const EdgeInsets.only(top: 12),
                                  child: Text(
                                      '${monthLabel(visible[index].month)}${visible[index].isPartialMonth ? '*' : ''}',
                                      style: theme.textTheme.bodySmall
                                          ?.copyWith(fontSize: 11)));
                            })),
                  ),
                  barTouchData: BarTouchData(
                      touchTooltipData: BarTouchTooltipData(
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipColor: (_) => colors.surface,
                    getTooltipItem: (group, _, rod, rodIndex) => BarTooltipItem(
                      '${monthLabel(visible[group.x].month)}\n${rodIndex == 0 ? 'Income' : 'Spending'}\n${CurrencyFormatter.formatRupees(rod.toY)}',
                      TextStyle(
                          color: colors.onSurface, fontSize: 12, height: 1.5),
                    ),
                  )),
                  barGroups: [
                    for (var i = 0; i < visible.length; i++)
                      BarChartGroupData(x: i, barsSpace: 6, barRods: [
                        BarChartRodData(
                            toY: safe(visible[i].totalIncome),
                            color: incomeColor,
                            width: visible.length > 4 ? 10 : 24,
                            borderRadius: const BorderRadius.vertical(
                                top: Radius.circular(6))),
                        BarChartRodData(
                            toY: safe(visible[i].totalExpenditure),
                            color: spendingColor,
                            width: visible.length > 4 ? 10 : 24,
                            borderRadius: const BorderRadius.vertical(
                                top: Radius.circular(6))),
                      ])
                  ],
                ),
                duration: MediaQuery.disableAnimationsOf(context)
                    ? Duration.zero
                    : const Duration(milliseconds: 200)),
          ))),
      const SizedBox(height: 12),
      Text(
          visible.any((m) => m.isPartialMonth)
              ? '* Partial statement month. Amounts reflect available dates.'
              : 'Monthly totals from your uploaded statements.',
          style: theme.textTheme.bodySmall),
      if (sorted.length > 6) ...[
        const SizedBox(height: 4),
        Text('Showing the latest 6 statement months.',
            style: theme.textTheme.bodySmall),
      ],
    ]);
  }
}

class _Legend extends StatelessWidget {
  const _Legend({required this.color, required this.label});
  final Color color;
  final String label;
  @override
  Widget build(BuildContext context) =>
      Row(mainAxisSize: MainAxisSize.min, children: [
        Container(
            width: 8,
            height: 8,
            decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
        const SizedBox(width: 8),
        Text(label, style: Theme.of(context).textTheme.bodySmall),
      ]);
}

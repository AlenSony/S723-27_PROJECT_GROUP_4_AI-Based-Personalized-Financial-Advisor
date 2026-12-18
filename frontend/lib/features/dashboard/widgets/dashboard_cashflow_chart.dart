import 'dart:math' as math;
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../monthly_report/models/monthly_report_model.dart';

class DashboardCashflowChart extends StatefulWidget {
  const DashboardCashflowChart({
    super.key,
    required this.months,
    this.selectedMonth,
    this.onMonthSelected,
  });

  final List<MonthlyIncomeExpense> months;
  final String? selectedMonth;
  final ValueChanged<String?>? onMonthSelected;

  static String monthLabel(String month) {
    final date = DateTime.tryParse('$month-01');
    return date == null ? month : DateFormat('MMM yy').format(date);
  }

  @override
  State<DashboardCashflowChart> createState() => _DashboardCashflowChartState();
}

class _DashboardCashflowChartState extends State<DashboardCashflowChart> {
  int? _lastTappedIndex;
  String? _anchor;

  @override
  void didUpdateWidget(DashboardCashflowChart oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.selectedMonth != null &&
        widget.selectedMonth != oldWidget.selectedMonth) {
      _anchor = widget.selectedMonth;
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.months.isEmpty) return const SizedBox.shrink();
    final sorted = [...widget.months]
      ..sort((a, b) => a.month.compareTo(b.month));
    return LayoutBuilder(builder: (context, constraints) {
      final scale = MediaQuery.textScalerOf(context).scale(11) / 11;
      final axisWidth = 58.0 * scale.clamp(1.0, 1.5);
      final width = math.max(1.0, constraints.maxWidth - axisWidth);
      final pageSize = (width / (55 * scale)).floor().clamp(1, 6);
      // Count pages back from the newest month. The full year-month key
      // keeps e.g. April 2025 distinct from April 2026, even across gaps.
      final anchor = widget.selectedMonth ?? _anchor;
      final index = sorted.indexWhere((m) => m.month == anchor);
      final page = index < 0 ? 0 : (sorted.length - index - 1) ~/ pageSize;
      final end = sorted.length - page * pageSize;
      final start = math.max(0, end - pageSize);
      final visible = sorted.sublist(start, end);

      void moveTo(int i) {
        setState(() {
          _lastTappedIndex = null;
          _anchor = i == sorted.length - 1 ? null : sorted[i].month;
        });
        if (widget.selectedMonth != null) widget.onMonthSelected?.call(null);
      }

      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if (sorted.length > pageSize) ...[
          _PeriodControls(
              months: visible,
              previous: start > 0 ? () => moveTo(start - 1) : null,
              next: end < sorted.length
                  ? () => moveTo(end + pageSize - 1)
                  : null),
          const SizedBox(height: 14),
        ],
        _chart(context, visible, axisWidth, width / visible.length),
      ]);
    });
  }

  Widget _chart(BuildContext context, List<MonthlyIncomeExpense> visible,
      double axisWidth, double monthWidth) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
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
            '${DashboardCashflowChart.monthLabel(m.month)}: income ${CurrencyFormatter.formatRupees(m.totalIncome)}, spending ${CurrencyFormatter.formatRupees(m.totalExpenditure)}${m.isPartialMonth ? ', partial month' : ''}')
        .join('. ');

    final isAnySelected = visible.any((m) => m.month == widget.selectedMonth);

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(
        spacing: 16,
        runSpacing: 10,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          _Legend(color: incomeColor, label: 'Income'),
          _Legend(color: spendingColor, label: 'Spending'),
          if (isAnySelected) ...[
            const SizedBox(width: 8),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: colors.primary.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Flexible(
                      child: Text(
                    'Filtering: ${DashboardCashflowChart.monthLabel(widget.selectedMonth!)}',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: colors.primary,
                      fontWeight: FontWeight.w600,
                    ),
                  )),
                  const SizedBox(width: 4),
                  GestureDetector(
                    onTap: () => widget.onMonthSelected?.call(null),
                    child: MouseRegion(
                      cursor: SystemMouseCursors.click,
                      child: Icon(
                        Icons.close_rounded,
                        size: 16,
                        color: colors.primary,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
      const SizedBox(height: 28),
      Semantics(
          label: 'Monthly income and spending. $summary',
          child: ExcludeSemantics(
              child: SizedBox(
            height: 236,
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
                            reservedSize: axisWidth,
                            interval: step,
                            getTitlesWidget: (value, _) => Text(
                                CurrencyFormatter.formatCompact(value),
                                style: theme.textTheme.bodySmall
                                    ?.copyWith(fontSize: 11)))),
                    bottomTitles: AxisTitles(
                        sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 44,
                            getTitlesWidget: (value, _) {
                              final index = value.toInt();
                              if (index < 0 || index >= visible.length) {
                                return const SizedBox.shrink();
                              }
                              final item = visible[index];
                              final isSelected =
                                  widget.selectedMonth == item.month;
                              return GestureDetector(
                                behavior: HitTestBehavior.opaque,
                                onTap: () {
                                  widget.onMonthSelected?.call(
                                    isSelected ? null : item.month,
                                  );
                                },
                                child: MouseRegion(
                                  cursor: SystemMouseCursors.click,
                                  child: Padding(
                                    padding: const EdgeInsets.only(top: 8),
                                    child: AnimatedContainer(
                                      duration:
                                          const Duration(milliseconds: 200),
                                      padding: const EdgeInsets.symmetric(
                                          horizontal: 4, vertical: 3),
                                      decoration: BoxDecoration(
                                        color: isSelected
                                            ? colors.primary
                                                .withValues(alpha: 0.12)
                                            : Colors.transparent,
                                        borderRadius: BorderRadius.circular(12),
                                        border: Border.all(
                                          color: isSelected
                                              ? colors.primary
                                              : Colors.transparent,
                                          width: 1.5,
                                        ),
                                      ),
                                      child: Text(
                                        '${DashboardCashflowChart.monthLabel(item.month)}${item.isPartialMonth ? '*' : ''}',
                                        style:
                                            theme.textTheme.bodySmall?.copyWith(
                                          fontSize: 11,
                                          fontWeight: isSelected
                                              ? FontWeight.w700
                                              : FontWeight.normal,
                                          color: isSelected
                                              ? colors.primary
                                              : colors.onSurfaceVariant,
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                              );
                            })),
                  ),
                  barTouchData: BarTouchData(
                      enabled: true,
                      handleBuiltInTouches: true,
                      touchCallback:
                          (FlTouchEvent event, BarTouchResponse? response) {
                        if (event is FlTapDownEvent && response?.spot != null) {
                          _lastTappedIndex =
                              response!.spot!.touchedBarGroupIndex;
                        } else if (event is FlTapUpEvent) {
                          final index = response?.spot?.touchedBarGroupIndex ??
                              _lastTappedIndex;
                          if (index != null &&
                              index >= 0 &&
                              index < visible.length) {
                            final clickedMonth = visible[index].month;
                            widget.onMonthSelected?.call(
                              clickedMonth == widget.selectedMonth
                                  ? null
                                  : clickedMonth,
                            );
                          }
                          _lastTappedIndex = null;
                        }
                      },
                      touchTooltipData: BarTouchTooltipData(
                        fitInsideHorizontally: true,
                        fitInsideVertically: true,
                        getTooltipColor: (_) => colors.surface,
                        getTooltipItem: (group, _, rod, rodIndex) {
                          final item = visible[group.x];
                          final isSelected = widget.selectedMonth == item.month;
                          final action = isSelected
                              ? '\n(Tap to reset)'
                              : '\n(Tap to view expenses)';
                          return BarTooltipItem(
                            '${DashboardCashflowChart.monthLabel(item.month)}\n${rodIndex == 0 ? 'Income' : 'Spending'}\n${CurrencyFormatter.formatRupees(rod.toY)}$action',
                            TextStyle(
                                color: colors.onSurface,
                                fontSize: 12,
                                height: 1.4),
                          );
                        },
                      )),
                  barGroups: [
                    for (var i = 0; i < visible.length; i++) ...[
                      () {
                        final isSelected =
                            widget.selectedMonth == visible[i].month;
                        final dim = isAnySelected && !isSelected;

                        final curIncomeColor = dim
                            ? incomeColor.withValues(alpha: 0.55)
                            : incomeColor;
                        final curSpendingColor = dim
                            ? spendingColor.withValues(alpha: 0.55)
                            : spendingColor;

                        final barWidth = (monthWidth * 0.22).clamp(8.0, 24.0);

                        return BarChartGroupData(
                          x: i,
                          barsSpace: 6,
                          barRods: [
                            BarChartRodData(
                              toY: safe(visible[i].totalIncome),
                              color: curIncomeColor,
                              width: barWidth,
                              borderRadius: const BorderRadius.vertical(
                                  top: Radius.circular(6)),
                              borderSide: isSelected
                                  ? BorderSide(color: colors.primary, width: 2)
                                  : BorderSide.none,
                            ),
                            BarChartRodData(
                              toY: safe(visible[i].totalExpenditure),
                              color: curSpendingColor,
                              width: barWidth,
                              borderRadius: const BorderRadius.vertical(
                                  top: Radius.circular(6)),
                              borderSide: isSelected
                                  ? BorderSide(
                                      color: colors.onSurface, width: 2)
                                  : BorderSide.none,
                            ),
                          ],
                        );
                      }(),
                    ],
                  ],
                ),
                key: ValueKey(visible.first.month),
                duration: MediaQuery.disableAnimationsOf(context)
                    ? Duration.zero
                    : const Duration(milliseconds: 200)),
          ))),
      const SizedBox(height: 12),
      Row(
        children: [
          Expanded(
            child: Text(
              visible.any((m) => m.isPartialMonth)
                  ? '* Partial month. Tap a month to view expenses.'
                  : 'Tap a month to view expenses.',
              style: theme.textTheme.bodySmall,
            ),
          ),
          if (isAnySelected) ...[
            const SizedBox(width: 8),
            InkWell(
              onTap: () => widget.onMonthSelected?.call(null),
              borderRadius: BorderRadius.circular(4),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                child: Text(
                  'Show all',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: colors.primary,
                    fontWeight: FontWeight.w600,
                    decoration: TextDecoration.underline,
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    ]);
  }
}

class _PeriodControls extends StatelessWidget {
  const _PeriodControls({required this.months, this.previous, this.next});

  final List<MonthlyIncomeExpense> months;
  final VoidCallback? previous;
  final VoidCallback? next;

  @override
  Widget build(BuildContext context) {
    String label(String key) {
      final date = DateTime.tryParse('$key-01');
      return date == null ? key : DateFormat('MMM yyyy').format(date);
    }

    final range = months.length == 1
        ? label(months.first.month)
        : '${label(months.first.month)} – ${label(months.last.month)}';
    final theme = Theme.of(context);
    return Row(children: [
      IconButton.outlined(
        tooltip: 'Earlier months',
        onPressed: previous,
        icon: const Icon(Icons.chevron_left_rounded),
      ),
      Expanded(
          child: Text(range,
              textAlign: TextAlign.center, style: theme.textTheme.titleSmall)),
      IconButton.outlined(
        tooltip: 'Later months',
        onPressed: next,
        icon: const Icon(Icons.chevron_right_rounded),
      ),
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

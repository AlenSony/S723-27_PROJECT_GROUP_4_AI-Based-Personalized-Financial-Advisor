import 'dart:math' as math;
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../../core/utils/currency_format.dart';
import '../models/investment_plan.dart';

class PlanProjectionChart extends StatelessWidget {
  const PlanProjectionChart({super.key, required this.projection});
  final SipProjection projection;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final points = projection.points;
    final months = points.last.month;
    final ceiling = math.max(
        1.0,
        points.fold(
                0.0,
                (value, p) =>
                    math.max(value, math.max(p.value, p.contributed))) *
            1.15);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Wrap(spacing: 20, runSpacing: 8, children: [
        _Legend(label: 'Projected value', color: colors.primary),
        _Legend(
            label: 'Your contributions',
            color: colors.onSurfaceVariant,
            dashed: true),
      ]),
      const SizedBox(height: 20),
      Semantics(
        image: true,
        label: 'Projection over ${points.last.month} months. '
            'Contributions ${formatINR(projection.contributed)}. '
            'Projected value ${formatINR(projection.futureValue)}.',
        child: SizedBox(
            height: 210,
            child: LineChart(
              duration: Duration.zero,
              LineChartData(
                minX: 0,
                maxX: points.last.month.toDouble(),
                minY: 0,
                maxY: ceiling,
                clipData: const FlClipData.all(),
                borderData: FlBorderData(show: false),
                gridData: FlGridData(
                    show: true,
                    drawVerticalLine: false,
                    horizontalInterval: ceiling / 3,
                    getDrawingHorizontalLine: (_) => FlLine(
                        color: colors.outlineVariant.withValues(alpha: 0.5),
                        strokeWidth: 1)),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false)),
                  rightTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false)),
                  leftTitles: AxisTitles(
                      sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 52,
                    interval: ceiling / 3,
                    getTitlesWidget: (value, meta) => Text(
                        formatINRCompact(value),
                        style: Theme.of(context).textTheme.labelSmall),
                  )),
                  bottomTitles: AxisTitles(
                      sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 30,
                    interval: months >= 24
                        ? (months / 24).ceil() * 12.0
                        : math.max(1, (months / 2).floorToDouble()),
                    getTitlesWidget: (value, meta) => Padding(
                      padding: const EdgeInsets.only(top: 8),
                      child: Text(
                          value == 0
                              ? 'Now'
                              : value % 12 == 0
                                  ? '${(value / 12).round()} yr'
                                  : '${value.round()} mo',
                          style: Theme.of(context).textTheme.labelSmall),
                    ),
                  )),
                ),
                lineTouchData: LineTouchData(
                    touchTooltipData: LineTouchTooltipData(
                  fitInsideHorizontally: true,
                  fitInsideVertically: true,
                  getTooltipItems: (spots) => spots
                      .map((spot) => LineTooltipItem(
                            '${spot.barIndex == 0 ? 'Projected' : 'Contributed'}\n${formatINR(spot.y)}',
                            TextStyle(
                                color: colors.onInverseSurface, fontSize: 12),
                          ))
                      .toList(),
                )),
                lineBarsData: [
                  LineChartBarData(
                    spots: points
                        .map((p) => FlSpot(p.month.toDouble(), p.value))
                        .toList(),
                    color: colors.primary,
                    barWidth: 3,
                    dotData: const FlDotData(show: false),
                    belowBarData: BarAreaData(
                        show: true,
                        color: colors.primary.withValues(alpha: 0.07)),
                  ),
                  LineChartBarData(
                    spots: points
                        .map((p) => FlSpot(p.month.toDouble(), p.contributed))
                        .toList(),
                    color: colors.onSurfaceVariant,
                    barWidth: 2,
                    dashArray: [5, 5],
                    dotData: const FlDotData(show: false),
                  ),
                ],
              ),
            )),
      ),
    ]);
  }
}

class _Legend extends StatelessWidget {
  const _Legend(
      {required this.label, required this.color, this.dashed = false});
  final String label;
  final Color color;
  final bool dashed;
  @override
  Widget build(BuildContext context) =>
      Row(mainAxisSize: MainAxisSize.min, children: [
        SizedBox(
          width: 20,
          height: 3,
          child: dashed
              ? Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    for (var i = 0; i < 3; i++)
                      SizedBox(width: 4, child: ColoredBox(color: color)),
                  ],
                )
              : ColoredBox(color: color),
        ),
        const SizedBox(width: 8),
        Flexible(
            child: Text(label, style: Theme.of(context).textTheme.bodySmall)),
      ]);
}

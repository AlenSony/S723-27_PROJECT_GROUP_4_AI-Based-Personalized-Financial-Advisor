import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../../core/utils/currency_format.dart';
import '../models/sip_scenarios.dart';

const scenarioLabels = ['Lower', 'Baseline', 'Higher'];

class SipScenariosChart extends StatefulWidget {
  const SipScenariosChart({super.key, required this.scenarios});
  final SipScenarios scenarios;
  @override
  State<SipScenariosChart> createState() => _ScenariosChartState();
}

class _ScenariosChartState extends State<SipScenariosChart>
    with AutomaticKeepAliveClientMixin {
  @override
  bool get wantKeepAlive => true;

  bool _today = false;
  int? _cursor;

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final scenarios = widget.scenarios;
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final colors = [scheme.tertiary, scheme.primary, scheme.secondary];
    final months = scenarios.paths.first.points.last.month;
    final month = math.min(_cursor ?? months, months);
    final values = _today
        ? scenarios.todayValues
        : [
            for (final path in scenarios.paths)
              [for (final p in path.points) p.value]
          ];
    final top = math.max(1.0, values.expand((v) => v).reduce(math.max) * 1.1);
    const hidden = AxisTitles(sideTitles: SideTitles(showTitles: false));
    String label(int m) => m == 0 ? 'Now' : 'Month $m';
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('Projected growth', style: theme.textTheme.titleLarge),
      const SizedBox(height: 10),
      Wrap(spacing: 8, runSpacing: 4, children: [
        for (final today in [false, true])
          ChoiceChip(
            label: Text(today ? 'Today’s rupees' : 'Future rupees'),
            selected: _today == today,
            showCheckmark: false,
            onSelected: (_) => setState(() => _today = today),
          ),
      ]),
      const SizedBox(height: 10),
      Text(_today
          ? 'Purchasing power at ${scenarios.inflation}% annual inflation.'
          : 'Values in rupees at each point in time.'),
      const SizedBox(height: 18),
      Text(month == 0 ? 'Starting balance' : '${label(month)} of $months',
          style: theme.textTheme.titleMedium),
      for (int i = 0; i < 3; i++)
        Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Row(children: [
              SizedBox(
                  width: 24,
                  child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        for (int dash = 0; dash < const [4, 1, 2][i]; dash++)
                          Container(
                              width: const [3.0, 24.0, 9.0][i],
                              height: 3,
                              color: colors[i]),
                      ])),
              const SizedBox(width: 8),
              Expanded(child: Text(scenarioLabels[i])),
              Flexible(
                  child: FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Text(formatINR(values[i][month]),
                          style: theme.textTheme.titleSmall))),
            ])),
      const SizedBox(height: 18),
      SizedBox(
          height: 210,
          child: LineChart(
            duration: Duration.zero,
            LineChartData(
              minX: 0,
              maxX: months.toDouble(),
              minY: 0,
              maxY: top,
              borderData: FlBorderData(show: false),
              gridData: FlGridData(
                  drawVerticalLine: false,
                  horizontalInterval: top / 4,
                  getDrawingHorizontalLine: (_) =>
                      FlLine(color: scheme.outlineVariant, strokeWidth: 1)),
              titlesData: FlTitlesData(
                topTitles: hidden,
                rightTitles: hidden,
                bottomTitles: hidden,
                leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                  showTitles: true,
                  reservedSize: 64,
                  interval: top / 4,
                  maxIncluded: false,
                  getTitlesWidget: (v, _) => FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Text(
                          v == 0
                              ? '₹0'
                              : formatPriceAxis(v, includeSymbol: true),
                          style: theme.textTheme.labelSmall)),
                )),
              ),
              lineTouchData: LineTouchData(
                  handleBuiltInTouches: false,
                  touchCallback: (_, response) {
                    final spots = response?.lineBarSpots;
                    if (spots != null &&
                        spots.isNotEmpty &&
                        spots.first.spotIndex != month) {
                      setState(() => _cursor = spots.first.spotIndex);
                    }
                  }),
              extraLinesData: ExtraLinesData(verticalLines: [
                VerticalLine(
                    x: month.toDouble(),
                    color: scheme.outline,
                    strokeWidth: 1,
                    dashArray: [4, 4]),
              ]),
              lineBarsData: [
                for (final i in [0, 2, 1])
                  LineChartBarData(
                    spots: [
                      for (final (x, v) in values[i].indexed)
                        FlSpot(x.toDouble(), v)
                    ],
                    color: colors[i],
                    barWidth: i == 1 ? 3 : 2,
                    dashArray: i == 1
                        ? null
                        : i == 0
                            ? [3, 4]
                            : [9, 4],
                    dotData: FlDotData(
                        checkToShowDot: (spot, _) => spot.x == month,
                        getDotPainter: (_, __, ___, ____) => FlDotCirclePainter(
                            radius: 4,
                            color: colors[i],
                            strokeColor: scheme.surface,
                            strokeWidth: 1)),
                  ),
              ],
            ),
          )),
      Slider(
        value: month.toDouble(),
        max: months.toDouble(),
        divisions: months,
        semanticFormatterCallback: (v) => label(v.round()),
        onChanged: (v) => setState(() => _cursor = v.round()),
      ),
      Wrap(alignment: WrapAlignment.spaceBetween, children: [
        const Text('Now'),
        Text('Month $months'),
      ]),
    ]);
  }
}

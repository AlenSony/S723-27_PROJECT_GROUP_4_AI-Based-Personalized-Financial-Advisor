import 'dart:math' as math;
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_format.dart';
import '../models/fund_history.dart';
import 'investment_ui.dart';

enum HistoryMode { performance, nav, sip }

String historyDate(DateTime date) => DateFormat('d MMM yyyy').format(date);

class FundHistoryChart extends StatefulWidget {
  const FundHistoryChart(
      {super.key,
      required this.history,
      required this.mode,
      required this.labels});
  final FundHistory history;
  final HistoryMode mode;
  final List<String> labels;
  @override
  State<FundHistoryChart> createState() => _FundHistoryChartState();
}

class _FundHistoryChartState extends State<FundHistoryChart> {
  int? _cursor;

  @override
  Widget build(BuildContext context) {
    final h = widget.history;
    final mode = widget.mode;
    final sip = mode == HistoryMode.sip;
    final scheme = Theme.of(context).colorScheme;
    final palette = [
      scheme.primary,
      const Color(0xff098778),
      const Color(0xffc17710),
      const Color(0xff427bc5)
    ];
    final series = <({String name, Color color, List<double> points})>[
      if (sip && h.portfolio != null)
        (
          name: 'Portfolio value',
          color: scheme.primary,
          points: h.portfolio!.values
        )
      else
        for (final (i, f) in h.funds.indexed)
          (
            name: widget.labels[i],
            color: palette[i],
            points: switch (mode) {
              HistoryMode.performance => f.returns,
              HistoryMode.nav => f.navs,
              HistoryMode.sip => f.values,
            }
          ),
      if (sip)
        (name: 'Invested', color: scheme.onSurfaceVariant, points: h.invested),
    ];
    final last = h.dates.length - 1;
    final selected = _cursor ?? last;
    final values = series.expand((s) => s.points);
    final low = values.reduce(math.min);
    final high = values.reduce(math.max);
    final margin = math.max(0.01, (high - low) * 0.10);
    final minY = sip ? 0.0 : low - margin;
    final maxY = high + margin;
    final step = (maxY - minY) / 4;
    final text = Theme.of(context).textTheme.labelSmall;
    String display(double v) => mode == HistoryMode.performance
        ? '${v.toStringAsFixed(2)}%'
        : formatINR(v, decimalDigits: sip ? 2 : 4);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(historyDate(h.dates[selected]),
          style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 8),
      for (final line in series)
        Padding(
            padding: const EdgeInsets.only(bottom: 6),
            child: Row(children: [
              Container(width: 12, height: 4, color: line.color),
              const SizedBox(width: 8),
              Expanded(child: Text(line.name)),
              const SizedBox(width: 8),
              ConstrainedBox(
                  constraints: BoxConstraints(
                      maxWidth: MediaQuery.sizeOf(context).width * 0.41),
                  child: FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Text(display(line.points[selected]),
                          style:
                              const TextStyle(fontWeight: FontWeight.w600)))),
            ])),
      const SizedBox(height: 16),
      SizedBox(
          height: 236,
          child: LayoutBuilder(builder: (context, box) {
            final scale = MediaQuery.textScalerOf(context).scale(11) / 11;
            final compact = box.maxWidth < 450 * scale;
            final ticks =
                box.maxWidth - 68 < 160 * scale ? 1 : (compact ? 2 : 4);
            return LineChart(
                duration: Duration.zero,
                LineChartData(
                  minX: 0,
                  maxX: last.toDouble(),
                  minY: minY,
                  maxY: maxY,
                  borderData: FlBorderData(show: false),
                  gridData: FlGridData(
                      drawVerticalLine: false,
                      horizontalInterval: step,
                      getDrawingHorizontalLine: (_) =>
                          FlLine(color: scheme.outlineVariant, strokeWidth: 1)),
                  titlesData: FlTitlesData(
                    topTitles: const AxisTitles(
                        sideTitles: SideTitles(showTitles: false)),
                    rightTitles: const AxisTitles(
                        sideTitles: SideTitles(showTitles: false)),
                    leftTitles: AxisTitles(
                        sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 68,
                            interval: step,
                            minIncluded: sip,
                            maxIncluded: false,
                            getTitlesWidget: (v, _) => FittedBox(
                                fit: BoxFit.scaleDown,
                                child: Text(
                                    mode == HistoryMode.performance
                                        ? '${v.toStringAsFixed(1)}%'
                                        : mode == HistoryMode.nav
                                            ? v.toStringAsFixed(2)
                                            : v == 0
                                                ? '₹0'
                                                : formatPriceAxis(v,
                                                    includeSymbol: true),
                                    style: text)))),
                    bottomTitles: AxisTitles(
                        sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 30,
                            interval: last / ticks,
                            getTitlesWidget: (v, _) => Padding(
                                padding: const EdgeInsets.only(top: 6),
                                child: Transform.translate(
                                    offset:
                                        Offset(v == last ? -20 * scale : 0, 0),
                                    child: Text(
                                        DateFormat('MMM yy')
                                            .format(h.dates[v.round()]),
                                        style: text))))),
                  ),
                  lineTouchData: LineTouchData(
                      handleBuiltInTouches: false,
                      touchSpotThreshold: 36,
                      touchCallback: (event, response) {
                        final spots = response?.lineBarSpots;
                        if (spots != null &&
                            spots.isNotEmpty &&
                            spots.first.spotIndex != _cursor) {
                          setState(() => _cursor = spots.first.spotIndex);
                        }
                      }),
                  extraLinesData: ExtraLinesData(verticalLines: [
                    VerticalLine(
                        x: selected.toDouble(),
                        color: scheme.outline,
                        strokeWidth: 1,
                        dashArray: [3, 4]),
                  ]),
                  lineBarsData: [
                    for (final (i, line) in series.indexed)
                      LineChartBarData(
                        spots: [
                          for (final (x, y) in line.points.indexed)
                            FlSpot(x.toDouble(), y)
                        ],
                        color: line.color,
                        barWidth: 2.5,
                        dashArray:
                            sip && i == series.length - 1 ? [6, 4] : null,
                        dotData: FlDotData(
                            show: true,
                            checkToShowDot: (spot, _) => spot.x == selected,
                            getDotPainter: (_, __, ___, ____) =>
                                FlDotCirclePainter(
                                    radius: 4,
                                    color: line.color,
                                    strokeColor: scheme.surface,
                                    strokeWidth: 1.5)),
                      ),
                  ],
                ));
          })),
      Slider(
          value: selected.toDouble(),
          max: last.toDouble(),
          divisions: last,
          semanticFormatterCallback: (v) => historyDate(h.dates[v.round()]),
          onChanged: (v) => setState(() => _cursor = v.round())),
      if (sip && selected > 0) ...[
        Text('Purchase on ${historyDate(h.buys[selected - 1])}',
            style: Theme.of(context).textTheme.titleSmall),
        for (final (i, f) in h.funds.indexed)
          _purchase(widget.labels[i], f, selected - 1),
      ],
    ]);
  }

  Widget _purchase(String name, HistoricalFund fund, int index) {
    final p = fund.purchases[index];
    return Padding(
        padding: const EdgeInsets.only(top: 6),
        child: Text(
            '$name · ${investmentMoney(p.amount)} at NAV ₹${p.nav} · ${p.units.toStringAsFixed(4)} units held'));
  }
}

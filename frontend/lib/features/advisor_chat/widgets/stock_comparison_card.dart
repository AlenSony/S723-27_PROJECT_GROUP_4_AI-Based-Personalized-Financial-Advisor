import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../../../data/models/market_analysis.dart';
import '../../investments/providers/market_analysis_provider.dart';
import '../models/chat_message.dart';

final _comparisonMetricsProvider =
    FutureProvider.autoDispose.family<CompareResponse, String>((ref, tickers) {
  return ref
      .watch(marketAnalysisRepositoryProvider)
      .fetchComparison(tickers.split(','));
});

class StockComparisonCard extends ConsumerStatefulWidget {
  const StockComparisonCard({super.key, required this.comparison});

  final StockComparisonAttachment comparison;

  @override
  ConsumerState<StockComparisonCard> createState() =>
      _StockComparisonCardState();
}

class _StockComparisonCardState extends ConsumerState<StockComparisonCard> {
  late String _period = widget.comparison.period;
  final _hidden = <String>{};

  List<String> get _symbols => widget.comparison.symbols;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final histories = {
      for (final symbol in _symbols)
        symbol:
            ref.watch(priceHistoryProvider((symbol: symbol, period: _period))),
    };
    final loading = histories.values.any((history) => history.isLoading);
    final closes = <String, Map<String, double>>{};
    final warnings = <String>{};
    for (final entry in histories.entries) {
      final history = entry.value.asData?.value;
      if (history == null) continue;
      warnings.addAll(history.warnings);
      final prices = {
        for (final observation in history.observations)
          if (DateTime.tryParse(observation.date) != null &&
              observation.close.isFinite &&
              observation.close > 0)
            observation.date: observation.close,
      };
      if (prices.length >= 2) closes[entry.key] = prices;
    }
    final missing =
        _symbols.where((symbol) => !closes.containsKey(symbol)).toList();
    final dates = (closes.isEmpty
        ? <String>[]
        : closes.values
            .map((prices) => prices.keys.toSet())
            .reduce((common, dates) => common.intersection(dates))
            .toList())
      ..sort();
    final seriesColors = [
      colors.primary,
      AppColors.accent,
      const Color(0xFFBA5628)
    ];

    return Material(
      color: colors.surface,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        side: BorderSide(color: colors.outlineVariant),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Stock comparison', style: theme.textTheme.titleMedium),
            const SizedBox(height: 4),
            Text('Price change from the first shared closing price',
                style: theme.textTheme.bodySmall),
            const SizedBox(height: 12),
            Wrap(
              spacing: 6,
              children: [
                for (final period in StockComparisonAttachment.periods.entries)
                  ChoiceChip(
                    label: Text(period.value),
                    selected: _period == period.key,
                    onSelected: (_) => setState(() {
                      _period = period.key;
                      _hidden.clear();
                    }),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            if (loading)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 20),
                child: LinearProgressIndicator(
                    semanticsLabel: 'Loading price history'),
              )
            else if (dates.length >= 2) ...[
              _chart(context, closes, dates, seriesColors),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                children: [
                  for (final (index, symbol) in _symbols.indexed)
                    if (closes[symbol] case final prices?)
                      FilterChip(
                        avatar: Icon(Icons.circle,
                            size: 10, color: seriesColors[index]),
                        label: Text(
                            '$symbol ${_percent(_change(prices, dates, dates.length - 1))}'),
                        selected: !_hidden.contains(symbol),
                        onSelected: (visible) => setState(() {
                          if (visible) {
                            _hidden.remove(symbol);
                          } else if (closes.keys
                                  .where((key) => !_hidden.contains(key))
                                  .length >
                              1) {
                            _hidden.add(symbol);
                          }
                        }),
                      ),
                ],
              ),
            ] else
              Text(closes.length >= 2
                  ? 'There aren’t enough shared trading dates in this range.'
                  : 'Price history is unavailable for this range.'),
            if (!loading && missing.isNotEmpty)
              Row(
                children: [
                  Expanded(
                      child: Text(
                    'Price history unavailable for ${missing.join(', ')}.',
                    style: theme.textTheme.bodySmall,
                  )),
                  TextButton(
                    onPressed: () {
                      for (final symbol in missing) {
                        ref.invalidate(priceHistoryProvider(
                            (symbol: symbol, period: _period)));
                      }
                    },
                    child: const Text('Retry'),
                  ),
                ],
              ),
            if (!loading)
              for (final warning in warnings)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(warning, style: theme.textTheme.bodySmall),
                ),
            const SizedBox(height: 8),
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('Compare key metrics'),
              children: [_ComparisonMetrics(symbols: _symbols)],
            ),
          ],
        ),
      ),
    );
  }

  Widget _chart(BuildContext context, Map<String, Map<String, double>> closes,
      List<String> dates, List<Color> seriesColors) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final visible = _symbols
        .where((s) => closes.containsKey(s) && !_hidden.contains(s))
        .toList();
    final bars = [
      for (final symbol in visible)
        LineChartBarData(
          spots: [
            for (var i = 0; i < dates.length; i++)
              FlSpot(i.toDouble(), _change(closes[symbol]!, dates, i)),
          ],
          color: seriesColors[_symbols.indexOf(symbol)],
          barWidth: 2.5,
          dashArray: _symbols.indexOf(symbol) == 1 ? [6, 3] : null,
          dotData: const FlDotData(show: false),
        ),
    ];
    final values = bars.expand((bar) => bar.spots.map((spot) => spot.y));
    final min = values.fold(0.0, math.min);
    final max = values.fold(0.0, math.max);
    final margin = math.max(0.5, (max - min) * .12);
    final shortDate = DateFormat.MMMd();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          image: true,
          label: 'Historical price change chart for ${visible.join(', ')}',
          child: SizedBox(
            height: 200,
            child: LineChart(
              duration: Duration.zero,
              LineChartData(
                minY: min - margin,
                maxY: max + margin,
                borderData: FlBorderData(show: false),
                gridData: FlGridData(
                  drawVerticalLine: false,
                  getDrawingHorizontalLine: (_) =>
                      FlLine(color: colors.outlineVariant, strokeWidth: 1),
                ),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false)),
                  rightTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false)),
                  bottomTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false)),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 52,
                      getTitlesWidget: (value, meta) => Text(
                          '${value.toStringAsFixed(1)}%',
                          style: theme.textTheme.labelSmall),
                    ),
                  ),
                ),
                lineTouchData: LineTouchData(
                  touchTooltipData: LineTouchTooltipData(
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipColor: (_) => colors.inverseSurface,
                    getTooltipItems: (spots) => [
                      for (final spot in spots)
                        LineTooltipItem(
                          '${visible[spot.barIndex]} ${_percent(spot.y)}\n'
                          '${shortDate.format(DateTime.parse(dates[spot.x.round()]))}',
                          TextStyle(
                              color: colors.onInverseSurface, fontSize: 12),
                        ),
                    ],
                  ),
                ),
                lineBarsData: bars,
              ),
            ),
          ),
        ),
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          children: [
            Text(shortDate.format(DateTime.parse(dates.first)),
                style: theme.textTheme.labelSmall),
            Text(DateFormat.yMMMd().format(DateTime.parse(dates.last)),
                style: theme.textTheme.labelSmall),
          ],
        ),
      ],
    );
  }
}

double _change(Map<String, double> prices, List<String> dates, int index) =>
    (prices[dates[index]]! / prices[dates.first]! - 1) * 100;

String _percent(double value) =>
    '${value > 0 ? '+' : ''}${value.toStringAsFixed(2)}%';

class _ComparisonMetrics extends ConsumerWidget {
  const _ComparisonMetrics({required this.symbols});

  final List<String> symbols;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final provider = _comparisonMetricsProvider(symbols.join(','));
    return ref.watch(provider).when(
          loading: () => const LinearProgressIndicator(
              semanticsLabel: 'Loading comparison metrics'),
          error: (_, __) => Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              const Text('Comparison metrics could not be loaded.'),
              TextButton(
                  onPressed: () => ref.invalidate(provider),
                  child: const Text('Retry metrics')),
            ],
          ),
          data: (result) => Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: DataTable(
                  columnSpacing: 16,
                  columns: [
                    const DataColumn(label: Text('Metric')),
                    for (final symbol in symbols)
                      DataColumn(label: Text(symbol)),
                  ],
                  rows: [
                    for (final field in result.fields)
                      DataRow(cells: [
                        DataCell(Text(field.label)),
                        for (final symbol in symbols)
                          DataCell(
                              Text(_metric(field.values[symbol], field.unit))),
                      ]),
                  ],
                ),
              ),
              for (final warning in result.warnings)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(warning,
                      style: Theme.of(context).textTheme.bodySmall),
                ),
            ],
          ),
        );
  }

  String _metric(Object? value, String? unit) {
    if (value == null || value == 'unavailable') return 'N/A';
    if (value is! num) return value.toString();
    if (unit == 'INR') {
      return value > 100000
          ? formatINRCompact(value.toDouble())
          : formatINR(value.toDouble(), decimalDigits: 2);
    }
    return '${value.toStringAsFixed(2)}${unit ?? ''}';
  }
}

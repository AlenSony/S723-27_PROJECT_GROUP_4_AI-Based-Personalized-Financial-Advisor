/// Ticker Detail Screen — full analysis view for a single stock symbol.
///
/// Sections:
///   1. Price hero card (price, change, data source)
///   2. Period selector + price history chart (fl_chart LineChart)
///   3. Opportunity score gauge + score component breakdown
///   4. Technical indicators grid
///   5. Fundamentals grid
///   6. Supporting / counter evidence + key risks
///   7. Suitability note (personalised if risk profile exists)
///   8. Data quality warnings
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../../core/utils/currency_format.dart';
import '../../../data/models/market_analysis.dart';
import '../providers/market_analysis_provider.dart';
import '../utils/groww_stock_links.dart';
import '../widgets/analysis_widgets.dart';

class TickerDetailScreen extends ConsumerWidget {
  const TickerDetailScreen({super.key, required this.symbol});
  final String symbol;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final analysisAsync = ref.watch(tickerDetailProvider(symbol));

    return Scaffold(
      backgroundColor: Theme.of(context).colorScheme.surface,
      appBar: AppBar(
        title: Text(
          symbol.replaceAll('.NS', '').replaceAll('.BO', ''),
          style: const TextStyle(fontWeight: FontWeight.w800, letterSpacing: -0.5),
        ),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_rounded, size: 18),
          onPressed: () => context.pop(),
        ),
        actions: [
          // Add to comparison
          Consumer(builder: (ctx, ref2, _) {
            final isSelected = ref2.read(comparisonProvider.notifier).isSelected(symbol);
            final canAdd = ref2.watch(comparisonProvider).canAdd;
            return IconButton(
              icon: Icon(
                isSelected ? Icons.compare_arrows_rounded : Icons.add_chart_rounded,
                size: 22,
                color: isSelected ? AppColors.primary : Colors.grey.shade700,
              ),
              tooltip: isSelected ? 'Remove from comparison' : 'Add to comparison',
              onPressed: (canAdd || isSelected)
                  ? () => ref2.read(comparisonProvider.notifier).toggleSymbol(symbol)
                  : null,
            );
          }),
        ],
      ),
      body: analysisAsync.when(
        loading: () => const Center(
            child: CircularProgressIndicator(strokeWidth: 2, color: AppColors.primary)),
        error: (e, _) => AnalysisErrorState(
          error: e,
          onRetry: () => ref.invalidate(tickerDetailProvider(symbol)),
        ),
        data: (analysis) => _TickerDetailBody(analysis: analysis, symbol: symbol),
      ),
    );
  }
}

class _TickerDetailBody extends ConsumerWidget {
  const _TickerDetailBody({required this.analysis, required this.symbol});
  final TickerAnalysis analysis;
  final String symbol;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final textTheme = Theme.of(context).textTheme;
    final growwUrl = growwStockUrl(symbol);
    final isDemo = analysis.dataQualityWarnings
        .any((w) => w.toLowerCase().contains('demo'));

    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 80),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (isDemo) ...[
            const SizedBox(height: 8),
            const DemoModeBanner(),
          ],

          const SizedBox(height: 12),

          // ── Price hero card ───────────────────────────────────────────────
          _SectionCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(analysis.name,
                              style: textTheme.titleMedium
                                  ?.copyWith(fontWeight: FontWeight.w700)),
                          Text('${analysis.exchange} · ${analysis.currency}',
                              style: textTheme.bodySmall
                                  ?.copyWith(color: AppColors.textMuted)),
                        ],
                      ),
                    ),
                    DataQualityBadge(analysis.dataQuality),
                  ],
                ),
                const SizedBox(height: 16),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    Expanded(
                      child: analysis.latestPrice != null
                          ? Text(
                              '₹${NumberFormat('#,##,##0.00').format(analysis.latestPrice)}',
                              style: TextStyle(
                                fontSize: 32,
                                fontWeight: FontWeight.w900,
                                color: Theme.of(context).colorScheme.onSurface,
                                fontFeatures: AppColors.tabularFigures,
                              ),
                            )
                          : const DataUnavailableChip(),
                    ),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        PriceChangeWidget(
                          changePct: analysis.priceChangePct,
                          period: analysis.priceChangePeriod,
                          fontSize: 15,
                        ),
                        if (analysis.priceChangeAbs != null)
                          Text(
                            '${analysis.priceChangeAbs! >= 0 ? '+' : ''}₹${analysis.priceChangeAbs!.toStringAsFixed(2)}',
                            style: TextStyle(
                              fontSize: 12,
                              color: analysis.priceChangeAbs! >= 0
                                  ? AppColors.success
                                  : AppColors.error,
                            ),
                          ),
                      ],
                    ),
                  ],
                ),
                if (analysis.dataTimestamp != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    'As of ${formatTimestamp(analysis.dataTimestamp)}',
                    style: textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted),
                  ),
                ],
                if (analysis.dataSource != null) ...[
                  const SizedBox(height: 2),
                  Text(
                    'Source: ${analysis.dataSource}',
                    style: textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted, fontSize: 10),
                  ),
                ],
                if (growwUrl != null) ...[
                  const SizedBox(height: 8),
                  OutlinedButton.icon(
                    onPressed: () async {
                      final opened = await openGrowwStock(growwUrl);
                      if (!opened && context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(
                            content: Text('Could not open the Groww page.'),
                          ),
                        );
                      }
                    },
                    icon: const Icon(Icons.open_in_new_rounded, size: 16),
                    label: const Text('View on Groww'),
                  ),
                ],
              ],
            ),
          ),

          const SizedBox(height: 16),

          // ── Price history chart ───────────────────────────────────────────
          _PriceChartSection(symbol: symbol),

          const SizedBox(height: 16),

          // ── Opportunity score ─────────────────────────────────────────────
          _SectionCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    SectionHeader('Opportunity Score',
                        subtitle: 'Model ${analysis.score.modelVersion} · '
                            'informational only, not a recommendation'),
                    const Spacer(),
                    OpportunityScoreGauge(
                        score: analysis.score.totalScore, size: 64),
                  ],
                ),
                if (!analysis.score.sufficientData) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.orange.shade50,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: Colors.orange.shade200),
                    ),
                    child: Text(
                      'Score unavailable — insufficient data. '
                      'Missing: ${analysis.score.missingInputs.join(', ')}.',
                      style: TextStyle(
                          fontSize: 12, color: Colors.orange.shade800),
                    ),
                  ),
                ],
                if (analysis.opportunitySummary != null) ...[
                  const SizedBox(height: 12),
                  Text(analysis.opportunitySummary!,
                      style: textTheme.bodyMedium),
                ],
                const SizedBox(height: 16),
                // Component breakdown
                const Divider(),
                const SizedBox(height: 8),
                Text('Score Breakdown',
                    style: textTheme.labelLarge
                        ?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 10),
                ...analysis.score.components.map((c) => _ScoreComponentRow(c)),
              ],
            ),
          ),

          const SizedBox(height: 16),

          // ── Technical indicators ──────────────────────────────────────────
          if (analysis.technicals != null) ...[
            _SectionCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const SectionHeader('Technical Indicators',
                      subtitle:
                          'Based on available price history — indicators require minimum observations'),
                  const SizedBox(height: 16),
                  _TechnicalsGrid(technicals: analysis.technicals!),
                ],
              ),
            ),
            const SizedBox(height: 16),
          ],

          // ── Fundamentals ──────────────────────────────────────────────────
          if (analysis.fundamentals != null) ...[
            _SectionCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SectionHeader('Fundamentals',
                      subtitle: analysis.fundamentals!.dataDate != null
                          ? 'As of ${analysis.fundamentals!.dataDate} · ${analysis.fundamentals!.source ?? ''}'
                          : null),
                  const SizedBox(height: 16),
                  _FundamentalsGrid(fund: analysis.fundamentals!),
                ],
              ),
            ),
            const SizedBox(height: 16),
          ],

          // ── Analysis evidence ─────────────────────────────────────────────
          if (analysis.supportingEvidence.isNotEmpty ||
              analysis.counterEvidence.isNotEmpty) ...[
            _SectionCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const SectionHeader('Analysis Summary'),
                  const SizedBox(height: 12),
                  if (analysis.supportingEvidence.isNotEmpty) ...[
                    const Text('Positive signals',
                        style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: AppColors.success)),
                    const SizedBox(height: 6),
                    SignalsList(
                        signals: analysis.supportingEvidence,
                        color: AppColors.success),
                    const SizedBox(height: 12),
                  ],
                  if (analysis.counterEvidence.isNotEmpty) ...[
                    const Text('Cautionary signals',
                        style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: AppColors.error)),
                    const SizedBox(height: 6),
                    SignalsList(
                        signals: analysis.counterEvidence,
                        color: AppColors.error),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 16),
          ],

          // ── Key risks ─────────────────────────────────────────────────────
          _SectionCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const SectionHeader('Key Risks & Disclaimers'),
                const SizedBox(height: 12),
                SignalsList(
                    signals: analysis.keyRisks,
                    icon: Icons.warning_amber_rounded,
                    color: Colors.orange.shade700),
              ],
            ),
          ),

          const SizedBox(height: 16),

          // ── Suitability ───────────────────────────────────────────────────
          _SectionCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const SectionHeader('Personalised Suitability'),
                    const Spacer(),
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 8, vertical: 3),
                      decoration: BoxDecoration(
                        color: analysis.suitabilityStatus == 'assessed'
                            ? AppColors.success.withOpacity(0.1)
                            : AppColors.surfaceSubtle,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        analysis.suitabilityStatus == 'assessed'
                            ? 'Assessed'
                            : 'Not assessed',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w600,
                          color: analysis.suitabilityStatus == 'assessed'
                              ? AppColors.success
                              : AppColors.textMuted,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                ...analysis.suitabilityNotes.map((n) => Padding(
                      padding: const EdgeInsets.only(bottom: 6),
                      child: Text(n, style: textTheme.bodyMedium),
                    )),
              ],
            ),
          ),

          const SizedBox(height: 16),

          // ── Data quality warnings ─────────────────────────────────────────
          if (analysis.dataQualityWarnings.isNotEmpty)
            _SectionCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const SectionHeader('Data Quality Notes'),
                  const SizedBox(height: 10),
                  ...analysis.dataQualityWarnings.map((w) => Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(Icons.info_outline_rounded,
                                size: 14,
                                color: AppColors.textMuted),
                            const SizedBox(width: 6),
                            Expanded(
                              child: Text(w,
                                  style: TextStyle(
                                      fontSize: 12,
                                      color: Colors.grey.shade700)),
                            ),
                          ],
                        ),
                      )),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

// ── Price chart section ────────────────────────────────────────────────────

class _PriceChartSection extends ConsumerStatefulWidget {
  const _PriceChartSection({required this.symbol});
  final String symbol;

  @override
  ConsumerState<_PriceChartSection> createState() => _PriceChartSectionState();
}

class _PriceChartSectionState extends ConsumerState<_PriceChartSection> {
  static const _periods = [
    ('1M', '1mo'),
    ('3M', '3mo'),
    ('6M', '6mo'),
    ('1Y', '1y'),
  ];

  @override
  Widget build(BuildContext context) {
    final period = ref.watch(selectedPeriodProvider(widget.symbol));
    final historyAsync = ref.watch(priceHistoryProvider(
        (symbol: widget.symbol, period: period)));
    final textTheme = Theme.of(context).textTheme;

    return _SectionCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const SectionHeader('Price History'),
              // Period selector
              Row(
                children: _periods
                    .map((p) => Padding(
                          padding: const EdgeInsets.only(left: 4),
                          child: GestureDetector(
                            onTap: () => ref
                                .read(selectedPeriodProvider(widget.symbol).notifier)
                                .state = p.$2,
                            child: Container(
                              padding: const EdgeInsets.symmetric(
                                  horizontal: 10, vertical: 5),
                              decoration: BoxDecoration(
                                color: period == p.$2
                                    ? AppColors.primary
                                    : AppColors.surfaceSubtle,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: Text(
                                p.$1,
                                style: TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w700,
                                  color: period == p.$2
                                      ? Colors.white
                                      : AppColors.textMuted,
                                ),
                              ),
                            ),
                          ),
                        ))
                    .toList(),
              ),
            ],
          ),
          const SizedBox(height: 16),
          historyAsync.when(
            loading: () => const SizedBox(
                height: 180,
                child: Center(
                    child: CircularProgressIndicator(
                        strokeWidth: 2, color: AppColors.primary))),
            error: (e, _) => SizedBox(
              height: 100,
              child: Center(
                child: Text('Chart unavailable: $e',
                    style: textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted)),
              ),
            ),
            data: (history) {
              if (history.observations.isEmpty) {
                return const SizedBox(
                  height: 100,
                  child: Center(child: Text('No price data available')),
                );
              }
              // Warnings
              final warnings = history.warnings
                  .where((w) => !w.toLowerCase().contains('demo'))
                  .toList();
              return Column(
                children: [
                  _PriceLineChart(observations: history.observations),
                  if (history.warnings.any((w) =>
                      w.toLowerCase().contains('demo')))
                    Padding(
                      padding: const EdgeInsets.only(top: 8),
                      child: Text(
                        'Chart shows illustrative data — not real market prices',
                        style: TextStyle(
                            fontSize: 10,
                            color: Colors.amber.shade800,
                            fontStyle: FontStyle.italic),
                        textAlign: TextAlign.center,
                      ),
                    ),
                  for (final w in warnings)
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Text(w,
                          style: const TextStyle(
                              fontSize: 10, color: AppColors.textMuted),
                          textAlign: TextAlign.center),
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

class _PriceLineChart extends StatelessWidget {
  const _PriceLineChart({required this.observations});
  final List<PriceObservation> observations;

  @override
  Widget build(BuildContext context) {
    final spots = <FlSpot>[];
    double minY = double.infinity;
    double maxY = -double.infinity;

    for (int i = 0; i < observations.length; i++) {
      final close = observations[i].close;
      spots.add(FlSpot(i.toDouble(), close));
      if (close < minY) minY = close;
      if (close > maxY) maxY = close;
    }

    final padding = (maxY - minY) * 0.1;
    final yMin = (minY - padding).clamp(0, double.infinity).toDouble();
    final yMax = maxY + padding;

    final colorScheme = Theme.of(context).colorScheme;
    final isPositive = spots.last.y >= spots.first.y;
    final lineColor = isPositive ? AppColors.success : AppColors.error;

    return SizedBox(
      height: 180,
      child: LineChart(
        LineChartData(
          minY: yMin,
          maxY: yMax,
          gridData: FlGridData(
            show: true,
            drawVerticalLine: false,
            horizontalInterval: (yMax - yMin) / 4,
            getDrawingHorizontalLine: (_) => const FlLine(
              color: AppColors.gridLine,
              strokeWidth: 1,
            ),
          ),
          borderData: FlBorderData(show: false),
          titlesData: FlTitlesData(
            show: true,
            leftTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 60,
                getTitlesWidget: (val, _) => Text(
                  formatPriceAxis(val, includeSymbol: false),
                  style: TextStyle(
                      fontSize: 9,
                      color: colorScheme.onSurfaceVariant),
                ),
              ),
            ),
            bottomTitles: const AxisTitles(
                sideTitles: SideTitles(showTitles: false)),
            rightTitles: const AxisTitles(
                sideTitles: SideTitles(showTitles: false)),
            topTitles: const AxisTitles(
                sideTitles: SideTitles(showTitles: false)),
          ),
          lineTouchData: LineTouchData(
            touchTooltipData: LineTouchTooltipData(
              getTooltipColor: (_) => colorScheme.surfaceContainerHighest,
              getTooltipItems: (spots) => spots
                  .map((s) => LineTooltipItem(
                        '₹${s.y.toStringAsFixed(2)}',
                        TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: lineColor),
                      ))
                  .toList(),
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              spots: spots,
              isCurved: true,
              curveSmoothness: 0.2,
              color: lineColor,
              barWidth: 2,
              dotData: const FlDotData(show: false),
              belowBarData: BarAreaData(
                show: true,
                gradient: LinearGradient(
                  colors: [
                    lineColor.withOpacity(0.15),
                    lineColor.withOpacity(0.0),
                  ],
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                ),
              ),
            ),
          ],
        ),
        duration: const Duration(milliseconds: 250),
      ),
    );
  }
}

// ── Technicals grid ────────────────────────────────────────────────────────

class _TechnicalsGrid extends StatelessWidget {
  const _TechnicalsGrid({required this.technicals});
  final TechnicalIndicators technicals;

  @override
  Widget build(BuildContext context) {
    String pct(double? v) =>
        v != null ? '${v >= 0 ? '+' : ''}${v.toStringAsFixed(2)}%' : '';
    String price(double? v) =>
        v != null ? '₹${NumberFormat('#,##,##0.00').format(v)}' : '';

    return Wrap(
      spacing: 16,
      runSpacing: 16,
      children: [
        _MetricBox(
          label: 'RSI (14)',
          value: technicals.rsi14?.toStringAsFixed(1),
          valueColor: technicals.rsi14 != null
              ? (technicals.rsi14! < 35
                  ? AppColors.success
                  : technicals.rsi14! > 65
                      ? AppColors.error
                      : AppColors.textPrimary)
              : null,
          tooltip: 'Relative Strength Index (14-period). <35 = oversold, >65 = overbought',
        ),
        _MetricBox(
          label: 'SMA 20',
          value: price(technicals.sma20),
          tooltip: '20-day Simple Moving Average',
        ),
        _MetricBox(
          label: 'SMA 50',
          value: price(technicals.sma50),
          valueColor: technicals.aboveSma50 == true
              ? AppColors.success
              : technicals.aboveSma50 == false
                  ? AppColors.error
                  : null,
          tooltip: '50-day SMA (green = price above, red = price below)',
        ),
        _MetricBox(
          label: 'SMA 200',
          value: price(technicals.sma200),
          valueColor: technicals.aboveSma200 == true
              ? AppColors.success
              : technicals.aboveSma200 == false
                  ? AppColors.error
                  : null,
          tooltip: '200-day SMA — long-term trend indicator',
        ),
        _MetricBox(
          label: 'Volatility 30D',
          value: technicals.volatility30dAnnualised != null
              ? '${(technicals.volatility30dAnnualised! * 100).toStringAsFixed(1)}%'
              : null,
          tooltip: 'Annualised 30-day historical volatility from log returns',
        ),
        _MetricBox(
          label: '1M Return',
          value: pct(technicals.priceChange1mPct),
          valueColor: technicals.priceChange1mPct != null
              ? (technicals.priceChange1mPct! >= 0
                  ? AppColors.success
                  : AppColors.error)
              : null,
        ),
        _MetricBox(
          label: '3M Return',
          value: pct(technicals.priceChange3mPct),
          valueColor: technicals.priceChange3mPct != null
              ? (technicals.priceChange3mPct! >= 0
                  ? AppColors.success
                  : AppColors.error)
              : null,
        ),
        _MetricBox(
          label: '6M Return',
          value: pct(technicals.priceChange6mPct),
          valueColor: technicals.priceChange6mPct != null
              ? (technicals.priceChange6mPct! >= 0
                  ? AppColors.success
                  : AppColors.error)
              : null,
        ),
        _MetricBox(
          label: '1Y Return',
          value: pct(technicals.priceChange1yPct),
          valueColor: technicals.priceChange1yPct != null
              ? (technicals.priceChange1yPct! >= 0
                  ? AppColors.success
                  : AppColors.error)
              : null,
        ),
        _MetricBox(
          label: 'Observations',
          value: '${technicals.observationsUsed}',
          tooltip: 'Number of price data points used for indicator calculation',
        ),
      ],
    );
  }
}

class _MetricBox extends StatelessWidget {
  const _MetricBox({
    required this.label,
    this.value,
    this.valueColor,
    this.tooltip,
  });
  final String label;
  final String? value;
  final Color? valueColor;
  final String? tooltip;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final content = Container(
      width: (MediaQuery.of(context).size.width - 64) / 3,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: colorScheme.surfaceContainerHighest.withValues(alpha: 0.45),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: colorScheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label,
              style: textTheme.bodySmall
                  ?.copyWith(color: colorScheme.onSurfaceVariant),
              maxLines: 1,
              overflow: TextOverflow.ellipsis),
          const SizedBox(height: 6),
          value != null
              ? Text(
                  value!,
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: valueColor ?? colorScheme.onSurface,
                    fontFeatures: AppColors.tabularFigures,
                  ),
                )
              : const DataUnavailableChip(compact: true),
        ],
      ),
    );
    if (tooltip != null) return Tooltip(message: tooltip!, child: content);
    return content;
  }
}

// ── Fundamentals grid ──────────────────────────────────────────────────────

class _FundamentalsGrid extends StatelessWidget {
  const _FundamentalsGrid({required this.fund});
  final FundamentalsData fund;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 16,
      runSpacing: 16,
      children: [
        _MetricBox(
          label: 'P/E Ratio',
          value: fund.peRatio?.toStringAsFixed(1),
          tooltip: 'Price-to-Earnings ratio (trailing). Negative = loss-making.',
        ),
        _MetricBox(
          label: 'P/B Ratio',
          value: fund.pbRatio?.toStringAsFixed(2),
          tooltip: 'Price-to-Book ratio',
        ),
        _MetricBox(
          label: 'Dividend Yield',
          value: fund.dividendYield != null
              ? '${(fund.dividendYield! * 100).toStringAsFixed(2)}%'
              : null,
          tooltip: 'Annual dividend yield as a percentage',
        ),
        _MetricBox(
          label: 'Debt / Equity',
          value: fund.debtToEquity?.toStringAsFixed(2),
          tooltip: 'Debt-to-Equity ratio. N/A for banks.',
        ),
        _MetricBox(
          label: 'Market Cap',
          value: fund.marketCap != null
              ? formatINRCompact(fund.marketCap!)
              : null,
          tooltip: 'Total market capitalisation (INR)',
        ),
        _MetricBox(
          label: 'Sector',
          value: fund.sector,
        ),
      ],
    );
  }
}

// ── Score component row ────────────────────────────────────────────────────

class _ScoreComponentRow extends StatelessWidget {
  const _ScoreComponentRow(this.component);
  final ScoreComponent component;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final contribution = component.value;

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  _friendlyName(component.name),
                  style: textTheme.labelMedium
                      ?.copyWith(fontWeight: FontWeight.w600),
                ),
              ),
              if (contribution != null)
                Text(
                  '${(contribution * 100).toStringAsFixed(0)}/100',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: contribution >= 0.5
                        ? AppColors.success
                        : AppColors.error,
                    fontFeatures: AppColors.tabularFigures,
                  ),
                )
              else
                const DataUnavailableChip(compact: true),
            ],
          ),
          if (contribution != null)
            Padding(
              padding: const EdgeInsets.only(top: 4, bottom: 4),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: LinearProgressIndicator(
                  value: contribution,
                  minHeight: 5,
                  backgroundColor: AppColors.borderLight,
                  valueColor: AlwaysStoppedAnimation<Color>(
                    contribution >= 0.6
                        ? AppColors.success
                        : contribution >= 0.4
                            ? AppColors.warning
                            : AppColors.error,
                  ),
                ),
              ),
            ),
          Text(component.description,
              style:
                  textTheme.bodySmall?.copyWith(color: AppColors.textMuted)),
        ],
      ),
    );
  }

  String _friendlyName(String name) {
    return switch (name) {
      'rsi_momentum' => 'RSI Momentum',
      'above_sma_50' => 'Price vs SMA-50',
      'above_sma_200' => 'Price vs SMA-200',
      'return_3m' => '3-Month Price Return',
      'relative_strength' => 'Relative Strength vs NIFTY 50',
      'drawdown_52w' => '52-Week High Proximity',
      'pe_ratio' => 'P/E Valuation (vs Sector)',
      'dividend_yield' => 'Dividend Yield',
      'growth_composite' => 'Revenue & Earnings Growth',
      'debt_to_equity' => 'Balance Sheet Leverage (D/E)',
      _ => name.replaceAll('_', ' ').toUpperCase(),
    };
  }
}

// ── Generic section card ───────────────────────────────────────────────────

class _SectionCard extends StatelessWidget {
  const _SectionCard({required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: colorScheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: colorScheme.outlineVariant, width: 1),
      ),
      child: child,
    );
  }
}

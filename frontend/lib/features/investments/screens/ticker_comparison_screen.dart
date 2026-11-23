/// Ticker Comparison Screen — side-by-side comparison of 2–3 selected stocks.
///
/// Shows a comparison table with rows for each metric and columns per symbol.
/// Missing values shown as N/A, never zero.
/// Disclaimer prominently displayed.

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../data/models/market_analysis.dart';
import '../providers/market_analysis_provider.dart';
import '../widgets/analysis_widgets.dart';

class TickerComparisonScreen extends ConsumerWidget {
  const TickerComparisonScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(comparisonProvider);
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      backgroundColor: AppColors.backgroundLight,
      appBar: AppBar(
        title: const Text('Compare',
            style:
                TextStyle(fontWeight: FontWeight.w800, letterSpacing: -0.5)),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_rounded, size: 18),
          onPressed: () => context.pop(),
        ),
        actions: [
          TextButton(
            onPressed: () {
              ref.read(comparisonProvider.notifier).clearComparison();
              context.pop();
            },
            child: const Text('Clear',
                style: TextStyle(color: AppColors.error, fontWeight: FontWeight.w600)),
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 80),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // ── Selected symbols chips ──────────────────────────────────────
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Wrap(
                spacing: 8,
                runSpacing: 8,
                children: state.selectedSymbols
                    .map((s) => InputChip(
                          label: Text(
                              s.replaceAll('.NS', '').replaceAll('.BO', '')),
                          onDeleted: () => ref
                              .read(comparisonProvider.notifier)
                              .toggleSymbol(s),
                          backgroundColor:
                              AppColors.primary.withOpacity(0.08),
                          deleteIconColor: AppColors.primary,
                        ))
                    .toList(),
              ),
            ),

            // ── Run comparison button ───────────────────────────────────────
            if (state.canCompare &&
                state.comparison is! AsyncData<CompareResponse?>)
              ElevatedButton.icon(
                onPressed: state.comparison is AsyncLoading
                    ? null
                    : () => ref.read(comparisonProvider.notifier).runComparison(),
                icon: state.comparison is AsyncLoading
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(
                            strokeWidth: 2, color: Colors.white))
                    : const Icon(Icons.compare_arrows_rounded, size: 18),
                label: Text(state.comparison is AsyncLoading
                    ? 'Comparing…'
                    : 'Run Comparison'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppColors.primary,
                  foregroundColor: Colors.white,
                  minimumSize: const Size.fromHeight(48),
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12)),
                ),
              ),

            // ── Disclaimer ──────────────────────────────────────────────────
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                color: Colors.blue.shade50,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: Colors.blue.shade100),
              ),
              child: Text(
                'A higher score does not imply an instrument is more suitable '
                'for your portfolio. Comparison is for informational purposes only.',
                style: TextStyle(
                    fontSize: 11,
                    color: Colors.blue.shade800,
                    height: 1.4),
              ),
            ),

            const SizedBox(height: 16),

            // ── Comparison result ───────────────────────────────────────────
            state.comparison.when(
              loading: () => const Padding(
                padding: EdgeInsets.all(40),
                child: Center(
                    child: CircularProgressIndicator(
                        strokeWidth: 2, color: AppColors.primary)),
              ),
              error: (e, _) => AnalysisErrorState(
                error: e,
                onRetry: () =>
                    ref.read(comparisonProvider.notifier).runComparison(),
              ),
              data: (result) {
                if (result == null) {
                  return Column(
                    children: [
                      const SizedBox(height: 24),
                      Icon(Icons.compare_arrows_rounded,
                          size: 48, color: Colors.grey.shade300),
                      const SizedBox(height: 16),
                      Text(
                        state.canCompare
                            ? 'Tap "Run Comparison" to compare these ${state.selectedSymbols.length} stocks side by side.'
                            : 'Select at least 2 stocks from the discovery list to compare.',
                        style: textTheme.bodyMedium,
                        textAlign: TextAlign.center,
                      ),
                    ],
                  );
                }
                return _ComparisonTable(result: result);
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _ComparisonTable extends StatelessWidget {
  const _ComparisonTable({required this.result});
  final CompareResponse result;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final symbols = result.symbols;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Warnings
        for (final w in result.warnings.take(2))
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Row(
              children: [
                Icon(Icons.info_outline_rounded,
                    size: 14, color: AppColors.textMuted),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(w,
                      style: TextStyle(
                          fontSize: 11, color: Colors.grey.shade700)),
                ),
              ],
            ),
          ),

        // Header row
        Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: AppColors.primary.withOpacity(0.06),
            borderRadius: const BorderRadius.vertical(top: Radius.circular(16)),
          ),
          child: Row(
            children: [
              const Expanded(flex: 2, child: SizedBox.shrink()),
              ...symbols.map(
                (s) => Expanded(
                  child: Text(
                    s.replaceAll('.NS', '').replaceAll('.BO', ''),
                    style: textTheme.labelLarge?.copyWith(
                        fontWeight: FontWeight.w800, color: AppColors.primary),
                    textAlign: TextAlign.center,
                  ),
                ),
              ),
            ],
          ),
        ),

        // Data rows
        Container(
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius:
                const BorderRadius.vertical(bottom: Radius.circular(16)),
            border: Border.all(color: AppColors.borderLight),
          ),
          child: Column(
            children: result.fields.asMap().entries.map((entry) {
              final i = entry.key;
              final field = entry.value;
              final isEven = i % 2 == 0;

              return Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                color: isEven ? AppColors.backgroundLight : Colors.white,
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      flex: 2,
                      child: Text(
                        field.label,
                        style: textTheme.bodySmall?.copyWith(
                            color: AppColors.textMuted,
                            fontWeight: FontWeight.w600),
                      ),
                    ),
                    ...symbols.map((s) {
                      final rawValue = field.values[s];
                      return Expanded(
                        child: _ComparisonCell(
                          fieldName: field.fieldName,
                          value: rawValue,
                          unit: field.unit,
                          symbols: symbols,
                          thisSymbol: s,
                          allValues: field.values,
                        ),
                      );
                    }),
                  ],
                ),
              );
            }).toList(),
          ),
        ),

        const SizedBox(height: 16),
        if (result.generatedAt != null)
          Text(
            'Generated: ${formatTimestamp(result.generatedAt)}',
            style: textTheme.bodySmall?.copyWith(color: AppColors.textMuted),
          ),
      ],
    );
  }
}

class _ComparisonCell extends StatelessWidget {
  const _ComparisonCell({
    required this.fieldName,
    required this.value,
    required this.unit,
    required this.symbols,
    required this.thisSymbol,
    required this.allValues,
  });

  final String fieldName;
  final dynamic value;
  final String? unit;
  final List<String> symbols;
  final String thisSymbol;
  final Map<String, dynamic> allValues;

  @override
  Widget build(BuildContext context) {
    if (value == null) return const Center(child: DataUnavailableChip(compact: true));

    final textTheme = Theme.of(context).textTheme;

    // Special field rendering
    if (fieldName == 'risk_level') {
      return Center(child: RiskLevelChip(value as String));
    }
    if (fieldName == 'opportunity_score') {
      final score = (value as num?)?.toDouble();
      return Center(child: OpportunityScoreGauge(score: score, size: 40));
    }

    final displayStr = _formatValue(value, unit);

    // Highlight best/worst for numeric fields
    Color? textColor;
    if (_isNumericComparable(fieldName) && value is num) {
      final higherIsBetter = _higherIsBetter(fieldName);
      final best = _bestValue(higherIsBetter);
      final worst = _worstValue(higherIsBetter);
      final num thisVal = value as num;
      if (best != null && thisVal == best) textColor = AppColors.success;
      if (worst != null && thisVal == worst) textColor = AppColors.error;
    }

    return Text(
      displayStr,
      style: textTheme.bodyMedium?.copyWith(
        fontWeight: FontWeight.w600,
        color: textColor ?? AppColors.textPrimary,
        fontFeatures: AppColors.tabularFigures,
      ),
      textAlign: TextAlign.center,
    );
  }

  String _formatValue(dynamic v, String? unit) {
    if (v is double) {
      if (unit == '%') return '${v.toStringAsFixed(2)}%';
      if (unit == 'INR' && v > 10000) {
        return '₹${NumberFormat.compactCurrency(locale: 'en_IN', symbol: '').format(v)}';
      }
      return v.toStringAsFixed(2);
    }
    if (v is int) return v.toString();
    return v.toString();
  }

  bool _isNumericComparable(String field) {
    return const {
      'opportunity_score',
      'volatility_30d',
      'price_change_3m',
      'pe_ratio',
      'pb_ratio',
      'dividend_yield',
      'market_cap',
    }.contains(field);
  }

  bool _higherIsBetter(String field) {
    return const {
      'opportunity_score',
      'price_change_3m',
      'dividend_yield',
      'market_cap',
    }.contains(field);
  }

  num? _bestValue(bool higherIsBetter) {
    final nums = allValues.values
        .whereType<num>()
        .toList();
    if (nums.isEmpty) return null;
    return higherIsBetter
        ? nums.reduce((a, b) => a > b ? a : b)
        : nums.reduce((a, b) => a < b ? a : b);
  }

  num? _worstValue(bool higherIsBetter) {
    final nums = allValues.values
        .whereType<num>()
        .toList();
    if (nums.isEmpty) return null;
    return higherIsBetter
        ? nums.reduce((a, b) => a < b ? a : b)
        : nums.reduce((a, b) => a > b ? a : b);
  }
}

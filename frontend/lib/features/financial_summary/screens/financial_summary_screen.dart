/// Main screen for the Monthly Financial Summary view.
///
/// Header: Average monthly income and average savings rate (across complete
/// months only).
/// Body: MonthlyBarChart, SavingsRateTrend, and scrollable MonthDetailCards.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../providers/financial_summary_provider.dart';
import '../widgets/month_detail_card.dart';
import '../widgets/monthly_bar_chart.dart';
import '../widgets/savings_rate_trend.dart';

class FinancialSummaryScreen extends ConsumerWidget {
  const FinancialSummaryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final summary = ref.watch(financialSummaryProvider);
    final allMonths = ref.watch(monthlySummariesProvider);
    final completeMonths = ref.watch(completeMonthsProvider);

    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (summary == null || allMonths.isEmpty) {
      return Scaffold(
        appBar: AppBar(title: const Text('Monthly Trends')),
        body: const Center(
          child: Text('No financial summary data available.'),
        ),
      );
    }

    // Averages (complete months only to avoid misleading stats)
    double avgIncome = 0;
    double avgSavingsRate = 0;
    int monthsWithRate = 0;

    for (final m in completeMonths) {
      avgIncome += m.totalIncome;
      if (m.savingsRate != null) {
        avgSavingsRate += m.savingsRate!;
        monthsWithRate++;
      }
    }

    if (completeMonths.isNotEmpty) {
      avgIncome /= completeMonths.length;
    }
    if (monthsWithRate > 0) {
      avgSavingsRate /= monthsWithRate;
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Monthly Trends'),
      ),
      body: CustomScrollView(
        slivers: [
          // ── Headline Averages ─────────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Row(
                children: [
                  Expanded(
                    child: _HeadlineStat(
                      label: 'Avg. Monthly Income',
                      value: NumberFormat.currency(
                        symbol: '₹',
                        decimalDigits: 0,
                      ).format(avgIncome),
                      color: AppColors.income,
                    ),
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: _HeadlineStat(
                      label: 'Avg. Savings Rate',
                      value: monthsWithRate > 0
                          ? '${avgSavingsRate.toStringAsFixed(1)}%'
                          : 'N/A',
                      color: AppColors.primary,
                    ),
                  ),
                ],
              ),
            ),
          ),

          // ── Data limitations callout ──────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
              child: Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: colorScheme.surfaceContainerHighest,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      Icons.lightbulb_outline_rounded,
                      size: 18,
                      color: colorScheme.onSurfaceVariant,
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Note: The "Social & P2P Transfers" bucket currently includes both genuine peer-to-peer payments and unidentified merchant spending. This number may appear larger than expected.',
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                          height: 1.4,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),

          // ── Charts ────────────────────────────────────────────────────────
          SliverToBoxAdapter(
            child: MonthlyBarChart(months: allMonths),
          ),
          const SliverToBoxAdapter(child: SizedBox(height: 32)),
          SliverToBoxAdapter(
            child: SavingsRateTrend(months: allMonths),
          ),
          const SliverToBoxAdapter(child: SizedBox(height: 32)),

          // ── Month Detail List ─────────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
              child: Text(
                'Month-by-Month Breakdown',
                style: textTheme.titleLarge,
              ),
            ),
          ),
          SliverList(
            delegate: SliverChildBuilderDelegate(
              (context, index) {
                // The backend returns them chronologically (oldest first).
                // Let's render them chronologically to match CategoryBreakdownView.
                return MonthDetailCard(summary: allMonths[index]);
              },
              childCount: allMonths.length,
            ),
          ),
          const SliverToBoxAdapter(child: SizedBox(height: 40)),
        ],
      ),
    );
  }
}

class _HeadlineStat extends StatelessWidget {
  const _HeadlineStat({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: textTheme.bodySmall,
        ),
        const SizedBox(height: 4),
        Text(
          value,
          style: textTheme.headlineMedium?.copyWith(
            color: color,
            fontWeight: FontWeight.w700,
          ),
        ),
      ],
    );
  }
}

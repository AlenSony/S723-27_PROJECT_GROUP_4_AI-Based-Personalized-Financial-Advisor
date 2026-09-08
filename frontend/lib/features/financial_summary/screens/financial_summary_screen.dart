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
              padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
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
                      badgeText: 'Net Income',
                      badgeColor: AppColors.incomeBadge,
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _HeadlineStat(
                      label: 'Avg. Savings Rate',
                      value: monthsWithRate > 0
                          ? '${avgSavingsRate.toStringAsFixed(1)}%'
                          : 'N/A',
                      color: AppColors.primary,
                      badgeText: 'Target 20%',
                      badgeColor: AppColors.surfaceLayer,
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
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: AppColors.surfaceLayer,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: AppColors.border, width: 1),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(
                      Icons.lightbulb_outline_rounded,
                      size: 18,
                      color: AppColors.textSecondary,
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Note: "Social & P2P Transfers" includes genuine peer-to-peer payments and unidentified merchant spending. This amount may appear larger than expected.',
                        style: textTheme.bodySmall?.copyWith(
                          color: AppColors.textSecondary,
                          height: 1.45,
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
                style: textTheme.titleLarge?.copyWith(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
          ),
          SliverList(
            delegate: SliverChildBuilderDelegate(
              (context, index) {
                // The backend returns them chronologically (oldest first).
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
    required this.badgeText,
    required this.badgeColor,
  });

  final String label;
  final String value;
  final Color color;
  final String badgeText;
  final Color badgeColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.border, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                    color: AppColors.textSecondary,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(
                  color: badgeColor,
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(
                  badgeText,
                  style: TextStyle(
                    fontSize: 9,
                    fontWeight: FontWeight.w600,
                    color: color == AppColors.income
                        ? AppColors.income
                        : AppColors.textSecondary,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            value,
            style: const TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
              fontFeatures: AppColors.tabularFigures,
            ),
          ),
        ],
      ),
    );
  }
}

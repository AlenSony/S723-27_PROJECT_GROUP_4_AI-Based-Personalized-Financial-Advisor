/// Main screen for the Monthly Financial Summary view.
///
/// Header: Average monthly income and average savings rate (across complete
/// months only).
/// Body: MonthlyBarChart, SavingsRateTrend, and scrollable MonthDetailCards.
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../../statement_upload/providers/statement_upload_provider.dart'
    show MonthlySummary;
import '../providers/financial_summary_provider.dart';
import '../widgets/month_detail_card.dart';
import '../widgets/monthly_bar_chart.dart';
import '../widgets/cash_flow_overview.dart';
import '../widgets/savings_rate_trend.dart';

class FinancialSummaryScreen extends ConsumerWidget {
  const FinancialSummaryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return ref.watch(monthlySummariesProvider).when(
          loading: () => const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          ),
          error: (_, __) => Scaffold(
            appBar: AppBar(title: const Text('Monthly Trends')),
            body: Center(
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                const Text('Could not load monthly totals.'),
                TextButton(
                  onPressed: () => ref.invalidate(monthlySummariesProvider),
                  child: const Text('Retry'),
                ),
              ]),
            ),
          ),
          data: (months) => _buildSummary(context, months),
        );
  }

  Widget _buildSummary(BuildContext context, List<MonthlySummary> allMonths) {
    final completeMonths = allMonths.where((month) => !month.isPartialMonth);

    final textTheme = Theme.of(context).textTheme;

    if (allMonths.isEmpty) {
      return Scaffold(
        backgroundColor:
            AppColors.backgroundLight, // Or AppColors.backgroundLight
        appBar: AppBar(
          title: const Text('Monthly Trends'),
          elevation: 0,
          backgroundColor: Colors.transparent,
        ),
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
      backgroundColor: AppColors.backgroundLight, // Clean light background
      appBar: AppBar(
        title: Text(
          'Monthly Trends',
          style: textTheme.headlineSmall?.copyWith(
            fontWeight: FontWeight.w800,
            letterSpacing: -0.5,
          ),
        ),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent, // Prevents scroll tinting in M3
      ),
      body: CustomScrollView(
        slivers: [
          // ── Headline Averages ─────────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
              child: CashFlowOverview(
                caption: '${completeMonths.length} complete months',
                label: 'Average monthly income',
                value: completeMonths.isEmpty
                    ? 'Unavailable'
                    : formatINR(avgIncome),
                metrics: [
                  (
                    label: 'Average savings rate',
                    value: monthsWithRate > 0
                        ? '${avgSavingsRate.toStringAsFixed(1)}%'
                        : 'Unavailable',
                  ),
                ],
              ),
            ),
          ),

          // ── Data limitations callout ──────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 32),
              child: Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.blue.shade50, // Modern informational tint
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: Colors.blue.shade100, width: 1),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      Icons.info_outline_rounded,
                      size: 20,
                      color: Colors.blue.shade700,
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Note: "Social & P2P Transfers" includes genuine peer-to-peer payments and unidentified merchant spending. This amount may appear larger than expected.',
                        style: textTheme.bodySmall?.copyWith(
                          color: Colors.blue.shade900,
                          height: 1.5,
                          fontSize: 13,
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
          const SliverToBoxAdapter(child: SizedBox(height: 40)),

          // ── Month Detail List ─────────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
              child: Text(
                'Monthly breakdown',
                style: textTheme.titleLarge?.copyWith(
                  fontSize: 20,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.5,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
          ),
          SliverPadding(
            padding: const EdgeInsets.only(bottom: 40), // Extra bottom padding
            sliver: SliverList(
              delegate: SliverChildBuilderDelegate(
                (context, index) {
                  // Show recent months first.
                  return MonthDetailCard(
                      summary: allMonths[allMonths.length - 1 - index]);
                },
                childCount: allMonths.length,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

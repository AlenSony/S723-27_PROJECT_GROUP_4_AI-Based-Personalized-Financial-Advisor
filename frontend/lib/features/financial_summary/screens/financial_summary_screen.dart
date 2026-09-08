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
        backgroundColor: Colors.grey.shade50, // Or AppColors.backgroundLight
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
      backgroundColor: Colors.grey.shade50, // Clean light background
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
              child: Row(
                children: [
                  Expanded(
                    child: _HeadlineStat(
                      label: 'Avg. Income',
                      value: NumberFormat.currency(
                        symbol: '₹',
                        decimalDigits: 0,
                      ).format(avgIncome),
                      color: AppColors.income,
                      badgeText: 'Net',
                      // Passing the raw color so we can create a tinted background inside
                      baseColor: AppColors.income, 
                    ),
                  ),
                  const SizedBox(width: 16), // Slightly wider gap
                  Expanded(
                    child: _HeadlineStat(
                      label: 'Avg. Savings',
                      value: monthsWithRate > 0
                          ? '${avgSavingsRate.toStringAsFixed(1)}%'
                          : 'N/A',
                      color: AppColors.primary,
                      badgeText: 'Target 20%',
                      baseColor: AppColors.primary,
                    ),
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
                'Month-by-Month Breakdown',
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
                  // The backend returns them chronologically (oldest first).
                  return MonthDetailCard(summary: allMonths[index]);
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

class _HeadlineStat extends StatelessWidget {
  const _HeadlineStat({
    required this.label,
    required this.value,
    required this.color,
    required this.badgeText,
    required this.baseColor,
  });

  final String label;
  final String value;
  final Color color;
  final String badgeText;
  final Color baseColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white, // Clean white surface
        borderRadius: BorderRadius.circular(24),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.03), // Subtle shadow
            blurRadius: 20,
            offset: const Offset(0, 8),
          ),
        ],
        border: Border.all(color: Colors.grey.shade100, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    color: Colors.grey.shade600, // Modern secondary text
                  ),
                ),
              ),
              const SizedBox(width: 8),
              // Modern pill-shaped badge
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: baseColor.withOpacity(0.1), // Soft tinted background
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  badgeText,
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    color: baseColor, // Strong text color matching the tint
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16), // Increased spacing for breathing room
          Text(
            value,
            style: const TextStyle(
              fontSize: 24, // Slightly larger
              fontWeight: FontWeight.w800,
              letterSpacing: -0.5,
              color: AppColors.textPrimary,
              fontFeatures: AppColors.tabularFigures,
            ),
          ),
        ],
      ),
    );
  }
}
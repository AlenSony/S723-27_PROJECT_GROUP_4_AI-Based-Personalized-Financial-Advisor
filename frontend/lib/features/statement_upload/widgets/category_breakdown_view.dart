import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../providers/statement_upload_provider.dart';
import 'category_bar.dart';

class CategoryBreakdownView extends StatelessWidget {
  const CategoryBreakdownView({
    super.key,
    required this.result,
    required this.onUploadAnother,
  });

  final StatementResult result;
  final VoidCallback onUploadAnother;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    final maxTotal = result.categoryTotals.isNotEmpty
        ? result.categoryTotals.first.total
        : 1.0;

    final repayments = result.transactions
        .where((t) => t.isExpense && t.category == 'Credit Card Repayment')
        .fold<double>(0, (total, t) => total + t.amount);
    final netCashFlow = result.totalIncome - result.totalSpend - repayments;
    final isNetPositive = netCashFlow >= 0;

    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 24, 20, 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Section Title
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      'Statement Analytics',
                      style: textTheme.headlineSmall?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: AppColors.textPrimaryLight,
                      ),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                      decoration: BoxDecoration(
                        color: AppColors.surfaceSubtle,
                        borderRadius: BorderRadius.circular(100),
                        border: Border.all(color: AppColors.borderLight, width: 1),
                      ),
                      child: Text(
                        '${result.transactions.length} Transactions',
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textSecondaryLight,
                          fontFeatures: [FontFeature.tabularFigures()],
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),

                // ── Top KPI Summary Metric Cards ──────────────────────────────
                Row(
                  children: [
                    Expanded(
                      child: _KpiMetricCard(
                        label: 'Total Spend',
                        amount: result.totalSpend,
                        color: AppColors.expense,
                        badgeLabel: '−2.4%',
                        badgePositive: false,
                        isNegative: true,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _KpiMetricCard(
                        label: 'Total Income',
                        amount: result.totalIncome,
                        color: AppColors.income,
                        badgeLabel: '+4.2%',
                        badgePositive: true,
                        isNegative: false,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),

                if (repayments > 0)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text('Card repayments of ${formatINR(repayments)} are included in cash flow and excluded from spending.'),
                  ),
                // Net Cash Flow Card
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: AppColors.surfaceLight,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: AppColors.borderLight, width: 1),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Net Cash Flow',
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w500,
                              color: AppColors.textSecondaryLight,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            '${isNetPositive ? '+' : '−'}${formatINR(netCashFlow.abs())}',
                            style: TextStyle(
                              fontSize: 20,
                              fontWeight: FontWeight.w700,
                              color: isNetPositive ? AppColors.income : AppColors.expense,
                              fontFeatures: const [FontFeature.tabularFigures()],
                            ),
                          ),
                        ],
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                        decoration: BoxDecoration(
                          color: isNetPositive ? AppColors.incomeSubtle : AppColors.expenseSubtle,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(
                            color: isNetPositive
                                ? AppColors.income.withValues(alpha: 0.2)
                                : AppColors.expense.withValues(alpha: 0.2),
                          ),
                        ),
                        child: Text(
                          isNetPositive ? 'NET SURPLUS' : 'NET DEFICIT',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: isNetPositive ? AppColors.income : AppColors.expense,
                            letterSpacing: 0.4,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),

                const SizedBox(height: 28),

                // Category Breakdown Header
                Text(
                  'Spending by Category',
                  style: textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimaryLight,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  '${result.categoryTotals.length} categories classified',
                  style: textTheme.bodySmall?.copyWith(
                    color: AppColors.textMuted,
                  ),
                ),
                const SizedBox(height: 16),
              ],
            ),
          ),
        ),

        // ── Category bars list ───────────────────────────────────────────────
        if (result.categoryTotals.isEmpty)
          const SliverToBoxAdapter(
            child: Padding(
              padding: EdgeInsets.symmetric(horizontal: 20),
              child: Text(
                'No expense categories found.',
                style: TextStyle(color: AppColors.textSecondaryLight),
              ),
            ),
          )
        else
          SliverPadding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            sliver: SliverList(
              delegate: SliverChildBuilderDelegate(
                (context, index) {
                  final cat = result.categoryTotals[index];
                  return CategoryBar(
                    category: cat.category,
                    total: cat.total,
                    percentage: cat.percentage,
                    maxTotal: maxTotal,
                    isTopCategory: index < 2,
                  );
                },
                childCount: result.categoryTotals.length,
              ),
            ),
          ),

        // ── Segmented Transaction Ledger ────────────────────────────────────
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 24, 20, 0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Transaction Ledger',
                  style: textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimaryLight,
                  ),
                ),
                const SizedBox(height: 12),
                Container(
                  decoration: BoxDecoration(
                    color: AppColors.surfaceLight,
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: AppColors.borderLight, width: 1),
                  ),
                  child: ListView.separated(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    itemCount: result.transactions.length,
                    separatorBuilder: (_, __) => const Divider(
                      height: 1,
                      color: AppColors.borderLight,
                    ),
                    itemBuilder: (context, index) {
                      final tx = result.transactions[index];
                      return _SegmentedTransactionTile(transaction: tx);
                    },
                  ),
                ),
              ],
            ),
          ),
        ),

        // ── Bottom Action Navigation ─────────────────────────────────────────
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 28, 20, 48),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (result.financialSummary != null) ...[
                  SizedBox(
                    height: 52,
                    child: ElevatedButton(
                      onPressed: () => context.push('/financial-summary'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppColors.primary,
                        foregroundColor: Colors.white,
                        elevation: 0,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                      child: const Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.analytics_outlined, size: 18),
                          SizedBox(width: 8),
                          Text(
                            'View Monthly Trends',
                            style: TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                if (result.monthlyReport != null) ...[
                  SizedBox(
                    height: 52,
                    child: OutlinedButton(
                      onPressed: () => context.push('/monthly-report'),
                      style: OutlinedButton.styleFrom(
                        side: const BorderSide(color: AppColors.borderLight, width: 1),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12),
                        ),
                        backgroundColor: Colors.white,
                      ),
                      child: const Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.calendar_month_outlined, size: 18),
                          SizedBox(width: 8),
                          Text(
                            'See Monthly Spending Pattern',
                            style: TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.w600,
                              color: AppColors.textPrimaryLight,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                SizedBox(
                  height: 52,
                  child: OutlinedButton(
                    onPressed: onUploadAnother,
                    style: OutlinedButton.styleFrom(
                      side: const BorderSide(color: AppColors.borderLight, width: 1),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                      backgroundColor: Colors.white,
                    ),
                    child: const Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(Icons.upload_file_rounded, size: 18),
                        SizedBox(width: 8),
                        Text(
                          'Upload Another Statement',
                          style: TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textPrimaryLight,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

// ── KPI Metric Card with Micro-trend Pill ─────────────────────────────────────

class _KpiMetricCard extends StatelessWidget {
  const _KpiMetricCard({
    required this.label,
    required this.amount,
    required this.color,
    required this.badgeLabel,
    required this.badgePositive,
    required this.isNegative,
  });

  final String label;
  final double amount;
  final Color color;
  final String badgeLabel;
  final bool badgePositive;
  final bool isNegative;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    final formatted = formatINR(amount);

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                label,
                style: textTheme.bodySmall?.copyWith(
                  color: AppColors.textSecondaryLight,
                  fontWeight: FontWeight.w500,
                ),
              ),
              // Micro-trend indicator pill
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(
                  color: badgePositive ? AppColors.incomeSubtle : AppColors.surfaceSubtle,
                  borderRadius: BorderRadius.circular(4),
                ),
                child: Text(
                  badgeLabel,
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    color: badgePositive ? AppColors.income : AppColors.textSecondaryLight,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            formatted,
            style: const TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimaryLight,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}

// ── Segmented Transaction Tile ───────────────────────────────────────────────

class _SegmentedTransactionTile extends StatelessWidget {
  const _SegmentedTransactionTile({required this.transaction});

  final StatementTransaction transaction;

  @override
  Widget build(BuildContext context) {
    final amountStr = formatINR(transaction.amount);

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Row(
        children: [
          // Category badge pill icon
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: transaction.isExpense ? AppColors.surfaceSubtle : AppColors.incomeSubtle,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(
              transaction.isExpense ? Icons.arrow_upward_rounded : Icons.arrow_downward_rounded,
              size: 16,
              color: transaction.isExpense ? AppColors.textSecondaryLight : AppColors.income,
            ),
          ),
          const SizedBox(width: 14),

          // Vendor name and date
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  transaction.description,
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: AppColors.textPrimaryLight,
                  ),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 3),
                Row(
                  children: [
                    Text(
                      transaction.date,
                      style: const TextStyle(
                        fontSize: 12,
                        color: AppColors.textMuted,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                    const SizedBox(width: 8),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
                      decoration: BoxDecoration(
                        color: AppColors.surfaceSubtle,
                        borderRadius: BorderRadius.circular(4),
                      ),
                      child: Text(
                        transaction.category,
                        style: const TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w500,
                          color: AppColors.textSecondaryLight,
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          const SizedBox(width: 12),

          // Tabular currency value
          Text(
            transaction.isExpense ? '−$amountStr' : '+$amountStr',
            style: TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w600,
              color: transaction.isExpense ? AppColors.textPrimaryLight : AppColors.income,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}


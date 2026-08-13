/// Full results view shown when the backend completes categorization.
///
/// Layout:
///   1. Two summary stat cards — Total Spend and Total Income
///   2. Category breakdown list (sorted descending, top 2 visually prominent)
///   3. Collapsible "View all transactions" ExpansionTile (collapsed by default)
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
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
    final colorScheme = Theme.of(context).colorScheme;

    // The widest bar is the one with the highest total
    final maxTotal = result.categoryTotals.isNotEmpty
        ? result.categoryTotals.first.total
        : 1.0;

    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 24, 20, 8),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // ── Summary cards ──────────────────────────────────────────
                Row(
                  children: [
                    Expanded(
                      child: _StatCard(
                        label: 'Total Spend',
                        amount: result.totalSpend,
                        color: AppColors.expense,
                        icon: Icons.arrow_upward_rounded,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _StatCard(
                        label: 'Total Income',
                        amount: result.totalIncome,
                        color: AppColors.income,
                        icon: Icons.arrow_downward_rounded,
                      ),
                    ),
                  ],
                ),

                const SizedBox(height: 28),

                // ── Section header ─────────────────────────────────────────
                Text(
                  'Where your money went',
                  style: textTheme.titleLarge,
                ),
                const SizedBox(height: 4),
                Text(
                  '${result.categoryTotals.length} categories · ${result.transactions.length} transactions',
                  style: textTheme.bodySmall,
                ),

                const SizedBox(height: 20),
              ],
            ),
          ),
        ),

        // ── Category bars ─────────────────────────────────────────────────
        if (result.categoryTotals.isEmpty)
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Text(
                'No expense categories found.',
                style: textTheme.bodyMedium,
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

        // ── Collapsible transactions ──────────────────────────────────────
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 16, 12, 0),
            child: ExpansionTile(
              title: Text(
                'View all transactions',
                style: textTheme.labelLarge,
              ),
              leading: Icon(Icons.list_rounded, color: colorScheme.primary),
              initiallyExpanded: false,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
                side: BorderSide(color: colorScheme.outlineVariant),
              ),
              collapsedShape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
                side: BorderSide(color: colorScheme.outlineVariant),
              ),
              children: result.transactions
                  .map((tx) => _TransactionTile(transaction: tx))
                  .toList(),
            ),
          ),
        ),

        // ── Upload another & Trends ───────────────────────────────────────
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 24, 20, 40),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (result.financialSummary != null) ...[
                  ElevatedButton.icon(
                    onPressed: () => context.push('/financial-summary'),
                    icon: const Icon(Icons.analytics_outlined),
                    label: const Text('View monthly trends'),
                  ),
                  const SizedBox(height: 16),
                ],
                if (result.monthlyReport != null) ...[
                  ElevatedButton.icon(
                    onPressed: () => context.push('/monthly-report'),
                    icon: const Icon(Icons.calendar_month_outlined),
                    label: const Text('See monthly pattern'),
                  ),
                  const SizedBox(height: 16),
                ],
                OutlinedButton.icon(
                  onPressed: onUploadAnother,
                  icon: const Icon(Icons.upload_file_rounded),
                  label: const Text('Upload another statement'),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

// ── Stat card ─────────────────────────────────────────────────────────────────

class _StatCard extends StatelessWidget {
  const _StatCard({
    required this.label,
    required this.amount,
    required this.color,
    required this.icon,
  });

  final String label;
  final double amount;
  final Color color;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    final formatted = NumberFormat.currency(
      symbol: '₹',
      decimalDigits: 0,
    ).format(amount);

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: color.withValues(alpha: 0.2)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, size: 16, color: color),
              const SizedBox(width: 6),
              Text(
                label,
                style: textTheme.bodySmall?.copyWith(color: color),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            formatted,
            style: textTheme.titleLarge?.copyWith(
              color: colorScheme.onSurface,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

// ── Transaction tile ──────────────────────────────────────────────────────────

class _TransactionTile extends StatelessWidget {
  const _TransactionTile({required this.transaction});

  final StatementTransaction transaction;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    final amountStr = NumberFormat.currency(
      symbol: '₹',
      decimalDigits: 0,
    ).format(transaction.amount);

    return ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 2),
      title: Text(
        transaction.description,
        style: textTheme.bodyMedium,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
      ),
      subtitle: Text(
        '${transaction.date}  ·  ${transaction.category}',
        style: textTheme.bodySmall,
      ),
      trailing: Text(
        transaction.isExpense ? '−$amountStr' : '+$amountStr',
        style: textTheme.labelLarge?.copyWith(
          color: transaction.isExpense
              ? AppColors.expense
              : AppColors.income,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

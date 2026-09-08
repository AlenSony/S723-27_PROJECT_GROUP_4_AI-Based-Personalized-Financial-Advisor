/// Expandable per-month breakdown card.
///
/// Collapsed: month label, total income, total expense (net_expense),
/// savings amount, savings rate.
/// Expanded: full bucket breakdown table with amounts and % of net_expense.
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';
import 'partial_month_badge.dart';

class MonthDetailCard extends StatelessWidget {
  const MonthDetailCard({super.key, required this.summary});

  final MonthlySummary summary;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final currencyFormat = NumberFormat.currency(symbol: '₹', decimalDigits: 0);

    // Parse YYYY-MM into a readable label.
    final monthLabel = _formatMonthLabel(summary.month);

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: ExpansionTile(
          tilePadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
          childrenPadding:
              const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          shape: const Border(),
          collapsedShape: const Border(),
          title: Row(
            children: [
              Expanded(
                child: Text(
                  monthLabel,
                  style: textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
              if (summary.isPartialMonth) ...[
                const SizedBox(width: 8),
                const PartialMonthBadge(compact: true),
              ],
            ],
          ),
          subtitle: Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Row(
              children: [
                _MiniStat(
                  label: 'Income',
                  value: currencyFormat.format(summary.totalIncome),
                  color: AppColors.income,
                ),
                const SizedBox(width: 16),
                _MiniStat(
                  label: 'Expense',
                  value: currencyFormat.format(summary.netExpense),
                  color: AppColors.expense,
                ),
                const SizedBox(width: 16),
                _MiniStat(
                  label: 'Savings',
                  value: currencyFormat.format(summary.totalSavings),
                  color: CategoryColors.forBucket('Savings'),
                ),
                const Spacer(),
                _SavingsRateChip(rate: summary.savingsRate),
              ],
            ),
          ),
          children: [
            // Partial month notice.
            if (summary.isPartialMonth)
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                margin: const EdgeInsets.only(bottom: 12),
                decoration: BoxDecoration(
                  color: colorScheme.tertiary.withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(
                    color: colorScheme.tertiary.withValues(alpha: 0.2),
                  ),
                ),
                child: Row(
                  children: [
                    Icon(
                      Icons.info_outline_rounded,
                      size: 16,
                      color: colorScheme.tertiary,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'This is a partial month — the statement starts/ends '
                        'mid-month, so these totals are incomplete.',
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.tertiary,
                        ),
                      ),
                    ),
                  ],
                ),
              ),

            // Bucket breakdown table.
            ..._buildBucketRows(context, currencyFormat),
          ],
        ),
      ),
    );
  }

  List<Widget> _buildBucketRows(
      BuildContext context, NumberFormat currencyFormat) {
    final textTheme = Theme.of(context).textTheme;
    final netExpense = summary.netExpense;

    final buckets = <_BucketEntry>[
      _BucketEntry('Essential', summary.totalEssential),
      _BucketEntry('Discretionary', summary.totalDiscretionary),
      _BucketEntry(
          'Recurring Obligation (Transfer)', summary.totalRecurringObligation),
      _BucketEntry(
          'Social/Discretionary (Transfer)', summary.totalSocialTransfer),
      _BucketEntry('Unclassified Cash', summary.totalUnclassifiedCash),
      _BucketEntry('Unclassified', summary.totalUnclassified),
    ];

    return buckets.where((b) => b.amount > 0).map((b) {
      final pct =
          netExpense > 0 ? (b.amount / netExpense * 100).toStringAsFixed(1) : '—';
      final color = CategoryColors.forBucket(b.name);

      return Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(
          children: [
            Container(
              width: 10,
              height: 10,
              decoration: BoxDecoration(
                color: color,
                borderRadius: BorderRadius.circular(3),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                _friendlyBucketName(b.name),
                style: textTheme.bodyMedium,
              ),
            ),
            Text(
              currencyFormat.format(b.amount),
              style: textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w600,
                fontFeatures: AppColors.tabularFigures,
              ),
            ),
            const SizedBox(width: 12),
            SizedBox(
              width: 48,
              child: Text(
                '$pct%',
                style: textTheme.bodySmall?.copyWith(
                  fontFeatures: AppColors.tabularFigures,
                ),
                textAlign: TextAlign.end,
              ),
            ),
          ],
        ),
      );
    }).toList();
  }

  String _formatMonthLabel(String yyyymm) {
    try {
      final dt = DateTime.parse('$yyyymm-01');
      return DateFormat('MMMM yyyy').format(dt);
    } catch (_) {
      return yyyymm;
    }
  }

  String _friendlyBucketName(String bucket) {
    switch (bucket) {
      case 'Recurring Obligation (Transfer)':
        return 'Recurring Obligations';
      case 'Social/Discretionary (Transfer)':
        return 'Social & P2P Transfers';
      case 'Unclassified Cash':
        return 'Cash Withdrawals';
      default:
        return bucket;
    }
  }
}

// ── Mini stat in the collapsed header ────────────────────────────────────────

class _MiniStat extends StatelessWidget {
  const _MiniStat({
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
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label,
          style: textTheme.labelSmall?.copyWith(
            color: color,
            fontSize: 10,
          ),
        ),
        Text(
          value,
          style: textTheme.labelMedium?.copyWith(
            fontWeight: FontWeight.w600,
            fontFeatures: AppColors.tabularFigures,
          ),
        ),
      ],
    );
  }
}

// ── Savings rate chip ────────────────────────────────────────────────────────

class _SavingsRateChip extends StatelessWidget {
  const _SavingsRateChip({required this.rate});

  final double? rate;

  @override
  Widget build(BuildContext context) {
    if (rate == null) {
      return Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(
          color: AppColors.surfaceLayer,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: AppColors.border),
        ),
        child: const Text(
          'N/A',
          style: TextStyle(
            fontSize: 11,
            fontWeight: FontWeight.w600,
            color: AppColors.textMuted,
          ),
        ),
      );
    }

    final isHealthy = rate! >= 10;
    final chipColor =
        isHealthy ? AppColors.income : AppColors.warning;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: chipColor.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: chipColor.withValues(alpha: 0.3)),
      ),
      child: Text(
        '${rate!.toStringAsFixed(1)}%',
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w700,
          color: chipColor,
          fontFeatures: AppColors.tabularFigures,
        ),
      ),
    );
  }
}

// ── Internal model ───────────────────────────────────────────────────────────

class _BucketEntry {
  const _BucketEntry(this.name, this.amount);
  final String name;
  final double amount;
}

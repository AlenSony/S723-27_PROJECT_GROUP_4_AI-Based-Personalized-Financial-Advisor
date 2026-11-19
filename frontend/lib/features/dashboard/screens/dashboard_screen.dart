import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_formatter.dart';
import '../../monthly_report/models/monthly_report_model.dart';
import '../providers/dashboard_provider.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final report = ref.watch(cumulativeReportProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Dashboard')),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(cumulativeReportProvider);
          await ref.read(cumulativeReportProvider.future);
        },
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(24, 20, 24, 100),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 840),
                child: report.when(
                  loading: () => const LinearProgressIndicator(),
                  error: (_, __) => Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Could not load your cumulative totals.'),
                        const SizedBox(height: 12),
                        OutlinedButton(
                            onPressed: () =>
                                ref.invalidate(cumulativeReportProvider),
                            child: const Text('Retry')),
                      ]),
                  data: (data) => _CumulativeOverview(report: data),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _CumulativeOverview extends StatelessWidget {
  const _CumulativeOverview({required this.report});
  final MonthlyReport report;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final months = [...report.monthly]
      ..sort((a, b) => a.month.compareTo(b.month));
    if (months.isEmpty) {
      return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Your financial overview starts here',
            style: theme.textTheme.headlineSmall),
        const SizedBox(height: 12),
        const Text(
            'Upload a bank statement to see income and spending across all your statements.'),
        const SizedBox(height: 24),
        FilledButton.icon(
            onPressed: () => context.go('/profile'),
            icon: const Icon(Icons.upload_file_outlined),
            label: const Text('Upload a statement')),
      ]);
    }
    final income = months.fold(0.0, (sum, m) => sum + m.totalIncome);
    final spending = months.fold(0.0, (sum, m) => sum + m.totalExpenditure);
    String label(String month) {
      final date = DateTime.tryParse('$month-01');
      return date == null ? month : DateFormat('MMM yyyy').format(date);
    }

    final period = months.length == 1
        ? label(months.first.month)
        : '${label(months.first.month)} to ${label(months.last.month)}';
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('Cumulative overview',
          style: theme.textTheme.headlineSmall
              ?.copyWith(fontWeight: FontWeight.w700)),
      const SizedBox(height: 8),
      Text(
          '$period · ${months.length} ${months.length == 1 ? 'month' : 'months'} of statement data',
          style: theme.textTheme.bodyMedium
              ?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
      const SizedBox(height: 32),
      _TotalRow(label: 'Total income', amount: income),
      const Divider(height: 32),
      _TotalRow(label: 'Total spending', amount: spending),
      const Divider(height: 32),
      _TotalRow(
          label: 'Net cash flow', amount: income - spending, emphasize: true),
      const SizedBox(height: 12),
      Text('Income minus spending across all your uploaded statements.',
          style: theme.textTheme.bodySmall
              ?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
      if (months.any((m) => m.isPartialMonth)) ...[
        const SizedBox(height: 20),
        const Text(
            'Includes partial months. Totals reflect the dates covered by your statements.'),
      ],
      const SizedBox(height: 32),
      Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
            onPressed: () => context.go('/profile'),
            icon: const Icon(Icons.receipt_long_outlined),
            label: const Text('View transaction categories in Profile'),
          )),
    ]);
  }
}

class _TotalRow extends StatelessWidget {
  const _TotalRow(
      {required this.label, required this.amount, this.emphasize = false});
  final String label;
  final double amount;
  final bool emphasize;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Wrap(
        alignment: WrapAlignment.spaceBetween,
        runSpacing: 8,
        spacing: 24,
        children: [
          Text(label, style: theme.textTheme.titleMedium),
          Text(CurrencyFormatter.formatRupees(amount),
              style: theme.textTheme.headlineSmall?.copyWith(
                  fontWeight: emphasize ? FontWeight.w700 : FontWeight.w500)),
        ]);
  }
}

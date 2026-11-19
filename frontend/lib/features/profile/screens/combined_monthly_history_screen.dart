import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../../core/utils/currency_format.dart';
import '../../../core/widgets/section_frame.dart';
import '../../financial_summary/widgets/cash_flow_overview.dart';
import '../../monthly_report/models/monthly_report_model.dart';
import '../../monthly_report/widgets/statement_months.dart' show monthLabel;
import '../providers/category_transactions_provider.dart';
import 'category_transactions_screen.dart';

final combinedHistoryProvider = FutureProvider.autoDispose<MonthlyReport?>(
  (ref) async {
    if (ref.watch(financialDataVersionProvider).token == null) return null;
    return MonthlyReport.fromJson(
        await ref.watch(apiClientProvider).get('/statements/summary'));
  },
);

class CombinedMonthlyHistoryScreen extends ConsumerStatefulWidget {
  const CombinedMonthlyHistoryScreen({super.key});

  @override
  ConsumerState<CombinedMonthlyHistoryScreen> createState() =>
      _CombinedMonthlyHistoryScreenState();
}

class _CombinedMonthlyHistoryScreenState
    extends ConsumerState<CombinedMonthlyHistoryScreen> {
  String? _selectedMonth;

  @override
  Widget build(BuildContext context) {
    final report = ref.watch(combinedHistoryProvider);
    return SectionFrame(
      title: 'Monthly history',
      description:
          'Income, expenses, and transactions across all uploaded statements.',
      showBack: true,
      child: report.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, __) => Center(
          child: _Retry(
            message: 'Could not load monthly history.',
            onRetry: () => ref.invalidate(combinedHistoryProvider),
          ),
        ),
        data: (report) {
          final months = [...?report?.monthly]
            ..sort((a, b) => b.month.compareTo(a.month));
          if (months.isEmpty) {
            return const Center(child: Text('No monthly activity yet.'));
          }
          final selected = months.firstWhere(
            (month) => month.month == _selectedMonth,
            orElse: () => months.first,
          );
          final provider = monthlyCategoriesProvider(selected.month);
          final categories = ref.watch(provider);
          return ListView(
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 96),
            children: [
              DropdownButtonFormField<String>(
                key: ValueKey(selected.month),
                initialValue: selected.month,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Month'),
                items: [
                  for (final month in months)
                    DropdownMenuItem(
                        value: month.month,
                        child: Text(monthLabel(month.month))),
                ],
                onChanged: (month) => setState(() => _selectedMonth = month),
              ),
              const SizedBox(height: 20),
              CashFlowOverview(
                caption: selected.isPartialMonth
                    ? 'Partial month'
                    : 'All statements',
                label: 'Net cash flow',
                value: formatINR(selected.net),
                metrics: [
                  (label: 'Income', value: formatINR(selected.totalIncome)),
                  (
                    label: 'Expenses',
                    value: formatINR(selected.totalExpenditure)
                  ),
                ],
              ),
              const SizedBox(height: 24),
              Text('Transactions by category',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              categories.when(
                loading: () => const LinearProgressIndicator(),
                error: (_, __) => _Retry(
                  message: 'Could not load categories for this month.',
                  onRetry: () => ref.invalidate(provider),
                ),
                data: (data) {
                  final rows = (data['categories'] as List? ?? [])
                      .whereType<Map<String, dynamic>>();
                  if (rows.isEmpty) {
                    return const Text('No transactions this month.');
                  }
                  return Column(
                    children: [
                      for (final row in rows)
                        ListTile(
                          contentPadding: EdgeInsets.zero,
                          title: Text(row['category'] as String),
                          subtitle: Text('${row['count']} transactions'),
                          trailing: const Icon(Icons.chevron_right_rounded),
                          onTap: () => Navigator.of(context).push(
                            MaterialPageRoute<void>(
                              builder: (_) => CategoryTransactionsScreen(
                                category: row['category'] as String,
                                month: selected.month,
                              ),
                            ),
                          ),
                        ),
                    ],
                  );
                },
              ),
            ],
          );
        },
      ),
    );
  }
}

class _Retry extends StatelessWidget {
  const _Retry({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(message),
          TextButton(onPressed: onRetry, child: const Text('Retry')),
        ],
      );
}

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_format.dart';
import '../../../core/widgets/section_frame.dart';
import '../../dashboard/widgets/dashboard_panel.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';

class StatementMonths extends StatefulWidget {
  const StatementMonths({super.key, required this.result});

  final StatementResult? result;

  @override
  State<StatementMonths> createState() => _StatementMonthsState();
}

class _StatementMonthsState extends State<StatementMonths> {
  String? _selected;

  @override
  Widget build(BuildContext context) {
    final result = widget.result;
    final months = {
      for (final month in result?.monthlyReport?.monthly ?? [])
        month.month: month
    };
    final transactions = <String, Map<String, List<StatementTransaction>>>{};
    for (final row in result?.transactions ?? const <StatementTransaction>[]) {
      if (row.date.length < 10) continue;
      final month = row.date.substring(0, 7);
      final categories = transactions.putIfAbsent(month, () => {});
      categories.putIfAbsent(row.category, () => []).add(row);
    }
    final keys = {...months.keys.cast<String>(), ...transactions.keys}.toList()
      ..sort((a, b) => b.compareTo(a));
    final selected = keys.contains(_selected) ? _selected : keys.firstOrNull;
    if (selected == null) {
      return const SectionFrame(
        title: 'Statement activity',
        showBack: true,
        child: Center(child: Text('No monthly activity for this statement.')),
      );
    }
    final month = months[selected];
    final categories = transactions[selected] ?? {};
    final names = categories.keys.toList()..sort();
    final theme = Theme.of(context);
    return SectionFrame(
      title: 'Statement activity',
      showBack: true,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(24, 12, 24, 96),
        children: [
          DropdownButtonFormField<String>(
            key: ValueKey(selected),
            initialValue: selected,
            isExpanded: true,
            decoration: const InputDecoration(labelText: 'Statement month'),
            items: [
              for (final key in keys)
                DropdownMenuItem(value: key, child: Text(monthLabel(key))),
            ],
            onChanged: (value) => setState(() => _selected = value),
          ),
          const SizedBox(height: 20),
          DashboardPanel(
            tint: true,
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text('Cash flow', style: theme.textTheme.titleLarge),
                if (month == null)
                  const Text('Cash flow totals are unavailable for this month.')
                else ...[
                  if (month.isPartialMonth) const Text('Partial month'),
                  _AmountLine(label: 'Income', amount: month.totalIncome),
                  _AmountLine(
                      label: 'Expenses', amount: month.totalExpenditure),
                  const Divider(),
                  _AmountLine(label: 'Net cash flow', amount: month.net),
                ],
              ],
            ),
          ),
          const SizedBox(height: 28),
          Text('Transactions by category', style: theme.textTheme.titleLarge),
          const SizedBox(height: 8),
          if (names.isEmpty)
            const Text('No categorized transactions for this month.'),
          for (final name in names)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(name),
              subtitle: Text('${categories[name]!.length} transactions'),
              trailing: const Icon(Icons.chevron_right_rounded),
              onTap: () {
                final rows = [...categories[name]!]
                  ..sort((a, b) => b.date.compareTo(a.date));
                Navigator.of(context).push(MaterialPageRoute<void>(
                  builder: (_) => SectionFrame(
                    title: name,
                    description: monthLabel(selected),
                    showBack: true,
                    child: ListView.separated(
                      padding: const EdgeInsets.fromLTRB(24, 8, 24, 96),
                      itemCount: rows.length,
                      separatorBuilder: (_, __) => const Divider(height: 1),
                      itemBuilder: (context, index) {
                        final row = rows[index];
                        return ListTile(
                          contentPadding: EdgeInsets.zero,
                          title: Text(row.description),
                          subtitle: Text(
                              '${row.date} · ${row.isExpense ? 'Debit' : 'Credit'}'),
                          trailing: Text(
                              '${row.isExpense ? '−' : '+'}${formatINR(row.amount.abs())}'),
                        );
                      },
                    ),
                  ),
                ));
              },
            ),
        ],
      ),
    );
  }
}

String monthLabel(String month) {
  final date = DateTime.tryParse('$month-01');
  return date == null ? month : DateFormat.yMMMM().format(date);
}

class _AmountLine extends StatelessWidget {
  const _AmountLine({required this.label, required this.amount});
  final String label;
  final double amount;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 12),
        child: Wrap(
          alignment: WrapAlignment.spaceBetween,
          spacing: 16,
          children: [
            Text(label),
            Text(formatINR(amount),
                style: Theme.of(context).textTheme.titleMedium),
          ],
        ),
      );
}

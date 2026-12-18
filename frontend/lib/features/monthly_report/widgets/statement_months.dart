import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_format.dart';
import '../../../core/theme/category_colors.dart';
import '../../../core/widgets/section_frame.dart';
import '../../dashboard/widgets/dashboard_panel.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';
import 'monthly_expense_chart.dart';

class StatementMonths extends StatefulWidget {
  const StatementMonths({super.key, required this.result});

  final StatementResult? result;

  @override
  State<StatementMonths> createState() => _StatementMonthsState();
}

class _StatementMonthsState extends State<StatementMonths> {
  String? _selected;
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _selectMonth(String? month) {
    setState(() {
      _selected = month;
      _search.clear();
    });
  }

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
    final expenses = month?.expenditureByCategory ?? <String, double>{};
    final names = categories.keys
        .where(
            (name) => name.toLowerCase().contains(_search.text.toLowerCase()))
        .toList()
      ..sort((a, b) {
        final amount = (expenses[b] ?? 0).compareTo(expenses[a] ?? 0);
        return amount == 0 ? a.compareTo(b) : amount;
      });
    final index = keys.indexOf(selected);
    final count = categories.values.fold(0, (sum, rows) => sum + rows.length);
    final theme = Theme.of(context);
    return SectionFrame(
      title: 'Statement activity',
      showBack: true,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(24, 12, 24, 96),
        children: [
          Row(children: [
            IconButton.outlined(
              tooltip: 'Previous statement month',
              onPressed: index + 1 < keys.length
                  ? () => _selectMonth(keys[index + 1])
                  : null,
              icon: const Icon(Icons.chevron_left_rounded),
            ),
            const SizedBox(width: 12),
            Expanded(
                child: DropdownButtonFormField<String>(
              key: ValueKey(selected),
              initialValue: selected,
              isExpanded: true,
              decoration: const InputDecoration(labelText: 'Statement month'),
              items: [
                for (final key in keys)
                  DropdownMenuItem(value: key, child: Text(monthLabel(key))),
              ],
              onChanged: _selectMonth,
            )),
            const SizedBox(width: 12),
            IconButton.outlined(
              tooltip: 'Next statement month',
              onPressed: index > 0 ? () => _selectMonth(keys[index - 1]) : null,
              icon: const Icon(Icons.chevron_right_rounded),
            ),
          ]),
          const SizedBox(height: 12),
          Wrap(spacing: 12, runSpacing: 8, children: [
            Text('$count ${count == 1 ? 'transaction' : 'transactions'}',
                style: theme.textTheme.bodySmall),
            if (month?.isPartialMonth ?? false)
              Text('Partial month',
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.colorScheme.primary)),
          ]),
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
                  _AmountLine(label: 'Income', amount: month.totalIncome),
                  _AmountLine(
                      label: 'Expenses', amount: month.totalExpenditure),
                  if (month.cardRepayments > 0)
                    _AmountLine(
                        label: 'Card repayments', amount: month.cardRepayments),
                  const Divider(),
                  _AmountLine(label: 'Net cash flow', amount: month.net),
                ],
              ],
            ),
          ),
          const SizedBox(height: 20),
          MonthlyExpenseChart(
            expenses: expenses,
            total: month?.totalExpenditure,
            onCategorySelected: (name) {
              final rows = categories[name];
              if (rows != null && rows.isNotEmpty) {
                _openCategory(context, name, selected, rows);
              } else {
                ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
                  content: Text(
                      'Transaction details are unavailable for this category.'),
                ));
              }
            },
          ),
          const SizedBox(height: 28),
          Text('Transactions by category', style: theme.textTheme.titleLarge),
          const SizedBox(height: 4),
          Text(
              'Highest expenses first. Choose a category to view its transactions.',
              style: theme.textTheme.bodySmall),
          const SizedBox(height: 16),
          TextField(
            controller: _search,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(
              labelText: 'Search categories',
              prefixIcon: const Icon(Icons.search_rounded),
              suffixIcon: _search.text.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Clear search',
                      onPressed: () => setState(_search.clear),
                      icon: const Icon(Icons.close_rounded),
                    ),
              border:
                  OutlineInputBorder(borderRadius: BorderRadius.circular(16)),
            ),
          ),
          const SizedBox(height: 12),
          if (categories.isEmpty)
            const Text('No categorized transactions for this month.'),
          if (categories.isNotEmpty && names.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 24),
              child: Text('No matching categories. Try another search.'),
            ),
          for (final name in names)
            Column(children: [
              ListTile(
                contentPadding:
                    const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                leading: CircleAvatar(
                  radius: 18,
                  backgroundColor:
                      CategoryColors.forCategory(name).withValues(alpha: 0.16),
                  child: Icon(Icons.receipt_long_outlined,
                      size: 18, color: theme.colorScheme.onSurfaceVariant),
                ),
                title: Text(name),
                subtitle: Text('${categories[name]!.length} '
                    '${categories[name]!.length == 1 ? 'transaction' : 'transactions'}'
                    '${expenses[name] == null ? '' : ' · ${formatINR(expenses[name]!)} expenses'}'),
                trailing: const Icon(Icons.chevron_right_rounded),
                onTap: () =>
                    _openCategory(context, name, selected, categories[name]!),
              ),
              const Divider(height: 1),
            ]),
        ],
      ),
    );
  }

  void _openCategory(BuildContext context, String name, String selected,
      List<StatementTransaction> transactions) {
    final rows = [...transactions]..sort((a, b) => b.date.compareTo(a.date));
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
              title: Text(row.title),
              subtitle: Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Wrap(
                  spacing: 16,
                  runSpacing: 4,
                  alignment: WrapAlignment.spaceBetween,
                  children: [
                    if (row.merchantType.isNotEmpty &&
                        row.merchantType != row.title)
                      Text(row.merchantType),
                    if (row.description != row.title) Text(row.description),
                    Text('${row.date} · ${row.isExpense ? 'Debit' : 'Credit'}'),
                    Text(
                        '${row.isExpense ? '−' : '+'}${formatINR(row.amount.abs())}',
                        style: const TextStyle(fontWeight: FontWeight.w700)),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    ));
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

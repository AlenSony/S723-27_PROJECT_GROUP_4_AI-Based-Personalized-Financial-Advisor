import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../monthly_report/widgets/statement_months.dart' show monthLabel;
import '../providers/category_transactions_provider.dart';

class CategoryTransactionsScreen extends ConsumerStatefulWidget {
  const CategoryTransactionsScreen({super.key, this.category, this.month});
  final String? category;
  final String? month;

  @override
  ConsumerState<CategoryTransactionsScreen> createState() =>
      _CategoryTransactionsScreenState();
}

class _CategoryTransactionsScreenState
    extends ConsumerState<CategoryTransactionsScreen> {
  int _offset = 0;
  bool _saving = false;

  Future<void> _correct(
      Map<String, dynamic> row, List<String> categories) async {
    final suggested = [
      row['is_expense'] == true ? 'Loan/EMI' : 'Salary/Income',
      if (row['is_expense'] != true) 'Recurring Income',
      'Own Account Transfer',
    ].where(categories.contains);
    final choice = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Confirm or correct category'),
        children: [
          const Padding(
              padding: EdgeInsets.symmetric(horizontal: 24, vertical: 8),
              child: Text(
                  'Your selection updates the calculation and keeps the imported entry.')),
          for (final category in {...suggested, ...categories})
            SimpleDialogOption(
              onPressed: () => Navigator.pop(context, category),
              child: Text(category),
            ),
        ],
      ),
    );
    if (choice == null || !mounted) return;
    final revision = ref.read(financialDataRevisionProvider.notifier);
    setState(() => _saving = true);
    try {
      await ref
          .read(apiClientProvider)
          .post('/transactions/categorize/correct', data: {
        'transaction_id': row['transaction_id'],
        'corrected_category': choice,
      });
      if (revision.mounted) revision.state++;
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
            content: Text('Correction saved. Loan figures recalculated.')));
    } catch (_) {
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
            content: Text('Could not save the correction. Please retry.')));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final month = widget.month;
    final page = (category: widget.category, offset: _offset, month: month);
    final provider = categoryTransactionsProvider(page);
    final transactions = ref.watch(provider);
    return Scaffold(
      appBar: AppBar(
          title: Text(widget.category ?? 'Statement transactions'),
          actions: [
            IconButton(
                tooltip: 'Refresh transactions',
                icon: const Icon(Icons.refresh),
                onPressed: () => ref.invalidate(provider)),
          ]),
      body: transactions.when(
        loading: () => const Align(
            alignment: Alignment.topCenter, child: LinearProgressIndicator()),
        error: (_, __) => Center(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
          const Text('Could not load these transactions.'),
          TextButton(
              onPressed: () => ref.invalidate(provider),
              child: const Text('Retry')),
        ])),
        data: (data) {
          final rows = (data['transactions'] as List? ?? [])
              .cast<Map<String, dynamic>>();
          final total = (data['total'] as num? ?? 0).toInt();
          return Column(children: [
            Padding(
                padding: const EdgeInsets.all(16),
                child: Text(month == null
                    ? '$total transactions across all your statements'
                    : '$total transactions · ${monthLabel(month)}')),
            Expanded(
                child: RefreshIndicator(
              onRefresh: () async {
                ref.invalidate(provider);
                await ref.read(provider.future);
              },
              child: ListView.separated(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.symmetric(horizontal: 16),
                itemCount: rows.isEmpty ? 1 : rows.length,
                separatorBuilder: (_, __) => const Divider(height: 1),
                itemBuilder: (context, index) {
                  if (rows.isEmpty) {
                    return ListTile(title: Text(widget.category == null
                        ? 'No transaction details available for this month'
                        : 'No transactions in this category'));
                  }
                  final row = rows[index];
                  final debit = row['is_expense'] != false;
                  final name = row['merchant_name'] as String? ??
                      row['payee_name'] as String? ??
                      '';
                  final address = row['payee_address'] as String? ?? '';
                  final payee = name.isNotEmpty
                      ? name
                      : (address.isNotEmpty &&
                              row['payee_address_partial'] == true
                          ? '$address…'
                          : address);
                  final amount = CurrencyFormatter.formatRupees(
                      (row['amount'] as num? ?? 0).toDouble());
                  return ListTile(
                    contentPadding:
                        const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                    title: Text(payee.isNotEmpty
                        ? payee
                        : row['description'] as String? ?? 'Transaction'),
                    subtitle: Text(
                        "${(row['merchant_type'] ?? '') != '' ? '${row['merchant_type']}\n' : ''}"
                        "${payee.isNotEmpty ? '${row['description']}\n' : ''}"
                        '${row['date'] ?? ''} · ${debit ? 'Debit' : 'Credit'}'
                        '${(row['account_id'] as String? ?? '').isEmpty ? '' : ' · ${row['account_id']}'}'
                        '${widget.category == null ? '\n${row['category']} · ${row['loan_role']}' : ''}'
                        '${row['manual_category'] != null ? '\nImported as ${row['imported_category']}' : ''}'),
                    trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                      Text('${debit ? '−' : '+'}$amount',
                          style: Theme.of(context).textTheme.titleSmall),
                      if (widget.category == null)
                        IconButton(
                            icon: const Icon(Icons.edit_outlined),
                            tooltip: 'Correct category',
                            onPressed: _saving
                                ? null
                                : () => _correct(
                                    row,
                                    (data['categories'] as List)
                                        .cast<String>())),
                    ]),
                  );
                },
              ),
            )),
            SafeArea(
                top: false,
                child: Padding(
                    padding: const EdgeInsets.fromLTRB(12, 12, 12, 88),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        TextButton(
                            onPressed: _offset == 0
                                ? null
                                : () => setState(() => _offset -= 50),
                            child: const Text('Previous')),
                        Text(total == 0
                            ? '0 of 0'
                            : '${_offset + 1}–${math.min(_offset + rows.length, total)} of $total'),
                        TextButton(
                            onPressed: _offset + rows.length >= total
                                ? null
                                : () => setState(() => _offset += 50),
                            child: const Text('Next')),
                      ],
                    ))),
          ]);
        },
      ),
    );
  }
}

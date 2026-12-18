import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../monthly_report/widgets/statement_months.dart' show monthLabel;
import '../providers/category_transactions_provider.dart';

class CategoryTransactionsScreen extends ConsumerStatefulWidget {
  const CategoryTransactionsScreen(
      {super.key, required this.category, this.month});
  final String category;
  final String? month;

  @override
  ConsumerState<CategoryTransactionsScreen> createState() =>
      _CategoryTransactionsScreenState();
}

class _CategoryTransactionsScreenState
    extends ConsumerState<CategoryTransactionsScreen> {
  int _offset = 0;

  @override
  Widget build(BuildContext context) {
    final month = widget.month;
    final page = (category: widget.category, offset: _offset, month: month);
    final provider = categoryTransactionsProvider(page);
    final transactions = ref.watch(provider);
    return Scaffold(
      appBar: AppBar(title: Text(widget.category), actions: [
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
                    return const ListTile(
                        title: Text('No transactions in this category'));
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
                        '${(row['account_id'] as String? ?? '').isEmpty ? '' : ' · ${row['account_id']}'}'),
                    trailing: Text('${debit ? '−' : '+'}$amount',
                        style: Theme.of(context).textTheme.titleSmall),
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

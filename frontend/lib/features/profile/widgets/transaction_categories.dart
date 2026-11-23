import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/utils/currency_formatter.dart';
import '../providers/category_transactions_provider.dart';

class ProfileTransactionCategories extends ConsumerStatefulWidget {
  const ProfileTransactionCategories({super.key});

  @override
  ConsumerState<ProfileTransactionCategories> createState() =>
      _ProfileTransactionCategoriesState();
}

class _ProfileTransactionCategoriesState
    extends ConsumerState<ProfileTransactionCategories> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final categories =
        _expanded ? ref.watch(transactionCategoriesProvider) : null;
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      title: const Text('Transaction categories'),
      subtitle: const Text('Browse transactions across all your statements'),
      onExpansionChanged: (value) => setState(() => _expanded = value),
      children: [
        if (categories != null)
          categories.when(
            loading: () => const Padding(
                padding: EdgeInsets.all(16), child: LinearProgressIndicator()),
            error: (_, __) => ListTile(
              title: const Text('Could not load categories'),
              trailing: TextButton(
                  onPressed: () =>
                      ref.invalidate(transactionCategoriesProvider),
                  child: const Text('Retry')),
            ),
            data: (data) {
              final rows = (data['categories'] as List? ?? [])
                  .cast<Map<String, dynamic>>();
              if (rows.isEmpty) {
                return const ListTile(
                    title: Text('No transactions yet'),
                    subtitle:
                        Text('Upload a statement to browse its categories.'));
              }
              return Column(children: [
                for (final row in rows)
                  ListTile(
                    contentPadding: const EdgeInsets.symmetric(vertical: 4),
                    title: Text(row['category'] as String),
                    subtitle: Text(
                        '${row['count']} transactions · Debits ${CurrencyFormatter.formatRupees((row['debits'] as num).toDouble())} · Credits ${CurrencyFormatter.formatRupees((row['credits'] as num).toDouble())}'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.pushNamed('categoryTransactions',
                        pathParameters: {
                          'category': row['category'] as String
                        }),
                  ),
              ]);
            },
          ),
      ],
    );
  }
}

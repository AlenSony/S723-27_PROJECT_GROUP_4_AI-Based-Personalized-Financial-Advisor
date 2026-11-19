import 'package:flutter/material.dart';
import '../../../core/network/api_client.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../../core/widgets/section_frame.dart';
import '../../dashboard/widgets/dashboard_panel.dart';

class TransactionReviewScreen extends StatefulWidget {
  const TransactionReviewScreen({super.key, this.load, this.save});
  final Future<Map<String, dynamic>> Function(int offset)? load;
  final Future<void> Function(String id, String category)? save;
  @override
  State<TransactionReviewScreen> createState() =>
      _TransactionReviewScreenState();
}

class _TransactionReviewScreenState extends State<TransactionReviewScreen> {
  Map<String, dynamic>? _data;
  String? _error, _savingId;
  bool _loading = false;
  int _offset = 0;
  final _drafts = <String, String>{};
  final _savedIds = <String>{};
  final _rowErrors = <String, String>{};
  String _search = '';
  bool get _busy => _loading || _savingId != null;
  List<Map<String, dynamic>> get _rows =>
      (_data?['transactions'] as List? ?? [])
          .map((row) => Map<String, dynamic>.from(row))
          .where((row) =>
              !_savedIds.contains(row['transaction_id']) &&
              row['manual_category'] == null)
          .toList();

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      var result = await (widget.load?.call(_offset) ??
          ApiClient.instance
              .get('/transactions/review?offset=$_offset&limit=50'));
      // A shrinking queue can remove the last page. Return to its new last page.
      final total = (result['total'] as num? ?? 0).toInt();
      if (_offset > 0 && _offset >= total) {
        _offset = total > 0 ? ((total - 1) ~/ 50) * 50 : 0;
        result = await (widget.load?.call(_offset) ??
            ApiClient.instance
                .get('/transactions/review?offset=$_offset&limit=50'));
      }
      if (mounted) setState(() => _data = result);
    } catch (_) {
      if (mounted)
        setState(() => _error = _savedIds.isEmpty
            ? 'Could not load transactions. Please retry.'
            : 'Could not refresh the review list. Your saved changes are kept.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _save(Map<String, dynamic> row) async {
    final id = row['transaction_id'] as String?;
    final category = _drafts[id];
    if (id == null || category == null || _busy) return;
    setState(() {
      _savingId = id;
      _rowErrors.remove(id);
    });
    try {
      if (widget.save != null) {
        await widget.save!(id, category);
      } else {
        await ApiClient.instance.post('/transactions/categorize/correct',
            data: {'transaction_id': id, 'corrected_category': category});
      }
      if (!mounted) return;
      setState(() {
        _savedIds.add(id);
        _drafts.remove(id);
        _data = {
          ...?_data,
          'total':
              ((_data?['total'] as num? ?? 1).toInt() - 1).clamp(0, 1 << 31)
        };
      });
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text('Saved as $category. Removed from review.'),
          duration: const Duration(seconds: 3)));
      await _load();
    } catch (_) {
      if (mounted)
        setState(() => _rowErrors[id] =
            'Could not save this category. Your selection is kept. Please try again.');
    } finally {
      if (mounted) setState(() => _savingId = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final rows = _rows;
    final visible = rows
        .where((row) =>
            '${row['description']} ${row['amount']} ${row['account_id']}'
                .toLowerCase()
                .contains(_search.toLowerCase()))
        .toList();
    final total = (_data?['total'] as num? ?? 0).toInt();
    final categories = (_data?['categories'] as List? ?? [])
        .whereType<String>()
        .toSet()
        .toList()
      ..sort();
    return SectionFrame(
      title: 'Review transactions',
      eyebrow: 'Make every transaction clear',
      description: 'Choose a category, save it, and move on.',
      showBack: true,
      child: Column(children: [
        if (_loading) const LinearProgressIndicator(),
        Expanded(
            child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 4, 24, 32),
                children: [
              DashboardPanel(
                  tint: true,
                  padding: const EdgeInsets.all(20),
                  child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                            '$total pending ${total == 1 ? 'transaction' : 'transactions'}',
                            style: theme.textTheme.titleLarge),
                        const SizedBox(height: 8),
                        Text(
                            'Saved transactions leave this list and remain in your transaction categories.',
                            style: theme.textTheme.bodyMedium),
                        const SizedBox(height: 8),
                        Text(
                            'Choose Own Account Transfer only for money moved between accounts you own.',
                            style: theme.textTheme.bodySmall),
                      ])),
              if (_error != null) ...[
                const SizedBox(height: 16),
                Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
                Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton(
                        onPressed: _busy ? null : _load,
                        child: const Text('Retry'))),
              ],
              if (rows.isNotEmpty) ...[
                const SizedBox(height: 20),
                TextField(
                    onChanged: (value) => setState(() => _search = value),
                    decoration: const InputDecoration(
                        labelText: 'Search this page',
                        hintText: 'Description, amount, or account',
                        prefixIcon: Icon(Icons.search_rounded))),
                const SizedBox(height: 20),
              ],
              if (_data != null && rows.isEmpty && !_loading)
                DashboardPanel(
                    child: Column(children: [
                  Icon(Icons.check_circle_outline_rounded,
                      size: 40, color: theme.colorScheme.primary),
                  const SizedBox(height: 16),
                  Text('No transactions to review',
                      style: theme.textTheme.titleLarge),
                  const SizedBox(height: 8),
                  const Text('You’re all caught up on this page.')
                ])),
              if (rows.isNotEmpty && visible.isEmpty)
                const Padding(
                    padding: EdgeInsets.all(24),
                    child: Text(
                        'No matches on this page. Try a different search.')),
              for (final row in visible)
                Padding(
                    padding: const EdgeInsets.only(bottom: 16),
                    child: _transactionCard(row, categories)),
            ])),
        SafeArea(
            top: false,
            child: Padding(
                padding:
                    const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
                child: Wrap(
                    alignment: WrapAlignment.center,
                    spacing: 12,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      TextButton(
                          onPressed: _busy || _offset == 0
                              ? null
                              : () {
                                  _offset -= 50;
                                  _load();
                                },
                          child: const Text('Previous')),
                      Text(
                          total == 0
                              ? '0 remaining'
                              : '${_offset + 1}–${(_offset + rows.length).clamp(0, total)} of $total',
                          style: theme.textTheme.bodySmall),
                      TextButton(
                          onPressed: _busy || _offset + 50 >= total
                              ? null
                              : () {
                                  _offset += 50;
                                  _load();
                                },
                          child: const Text('Next')),
                    ]))),
      ]),
    );
  }

  Widget _transactionCard(Map<String, dynamic> row, List<String> categories) {
    final theme = Theme.of(context);
    final id = row['transaction_id'] as String? ?? '';
    final amount = (row['amount'] as num?)?.toDouble();
    final saving = _savingId == id;
    return DashboardPanel(
        padding: const EdgeInsets.all(20),
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Wrap(
              alignment: WrapAlignment.spaceBetween,
              spacing: 16,
              runSpacing: 8,
              children: [
                Text(row['description'] as String? ?? 'Transaction',
                    style: theme.textTheme.titleMedium),
                Text(
                    amount == null || !amount.isFinite
                        ? 'Amount unavailable'
                        : '${row['is_expense'] == false ? '+' : '−'}${CurrencyFormatter.formatRupees(amount.abs())}',
                    style: theme.textTheme.titleLarge),
              ]),
          const SizedBox(height: 8),
          Text(
              '${row['date'] ?? 'Date unavailable'} · ${row['account_id'] ?? 'Default account'}',
              style: theme.textTheme.bodySmall),
          const SizedBox(height: 8),
          Text(
              'Current category: ${row['is_internal_transfer'] == true ? 'Own Account Transfer' : row['category'] ?? 'Uncategorized'}',
              style: theme.textTheme.bodyMedium),
          const SizedBox(height: 20),
          LayoutBuilder(builder: (context, constraints) {
            final picker = DropdownButtonFormField<String>(
              key: ValueKey('category-$id'),
              initialValue: _drafts[id],
              isExpanded: true,
              decoration: const InputDecoration(labelText: 'Assign category'),
              items: categories
                  .map((category) => DropdownMenuItem(
                      value: category,
                      child: Text(category, overflow: TextOverflow.ellipsis)))
                  .toList(),
              onChanged: _busy
                  ? null
                  : (value) {
                      if (value != null) setState(() => _drafts[id] = value);
                    },
            );
            final save = FilledButton.icon(
                onPressed: _busy || _drafts[id] == null || id.isEmpty
                    ? null
                    : () => _save(row),
                icon: Icon(
                    saving ? Icons.hourglass_top_rounded : Icons.check_rounded,
                    size: 18),
                label: Text(saving ? 'Saving…' : 'Save category'));
            if (constraints.maxWidth < 550 ||
                MediaQuery.textScalerOf(context).scale(14) > 22)
              return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [picker, const SizedBox(height: 12), save]);
            return Row(children: [
              Expanded(child: picker),
              const SizedBox(width: 16),
              save
            ]);
          }),
          if (_rowErrors[id] != null) ...[
            const SizedBox(height: 12),
            Text(_rowErrors[id]!,
                style: TextStyle(color: theme.colorScheme.error))
          ],
        ]));
  }
}

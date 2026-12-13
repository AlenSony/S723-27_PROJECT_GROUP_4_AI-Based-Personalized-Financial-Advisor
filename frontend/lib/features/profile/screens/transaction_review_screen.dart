import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../../core/widgets/section_frame.dart';
import '../../dashboard/widgets/dashboard_panel.dart';

class TransactionReviewScreen extends ConsumerStatefulWidget {
  const TransactionReviewScreen({super.key, this.load, this.save});
  final Future<Map<String, dynamic>> Function(int offset, String search)? load;
  final Future<void> Function(String id, String category)? save;
  @override
  ConsumerState<TransactionReviewScreen> createState() =>
      _TransactionReviewScreenState();
}

class _TransactionReviewScreenState
    extends ConsumerState<TransactionReviewScreen> {
  Map<String, dynamic>? _data;
  String? _error, _saveMessage;
  bool _saving = false;
  bool _loading = false;
  int _offset = 0;
  int _requestedOffset = 0;
  int _requestId = 0;
  final _drafts = <String, String>{};
  final _selected = <String, String?>{};
  final _savedIds = <String>{};
  final _rowErrors = <String, String>{};
  String _search = '';
  Timer? _searchDebounce;
  final _searchController = TextEditingController();
  String? _editingId;
  final _groupLimits = <String, int>{};
  bool get _busy => _loading || _saving;
  static const _pageSize = 12;
  static const _groupPreviewSize = 5;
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

  @override
  void dispose() {
    _searchDebounce?.cancel();
    _searchController.dispose();
    super.dispose();
  }

  void _changePage(int step) {
    _editingId = null;
    _groupLimits.clear();
    _load(offset: _offset + step);
  }

  void _changeSearch(String value) {
    final search = value.trim();
    if (search == _search) {
      setState(() {});
      return;
    }
    _searchDebounce?.cancel();
    _requestId++;
    setState(() {
      _search = search;
      _offset = _requestedOffset = 0;
      _data = null;
      _error = null;
      _loading = true;
      _editingId = null;
      _groupLimits.clear();
      _selected.clear();
    });
    _searchDebounce = Timer(const Duration(milliseconds: 300), _load);
  }

  Future<void> _load({int? offset}) async {
    final requestId = ++_requestId;
    final search = _search;
    var pageOffset = offset ?? _requestedOffset;
    _requestedOffset = pageOffset;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      var result = await _fetchPage(pageOffset, search);
      if (!mounted || requestId != _requestId) return;
      // A shrinking queue can remove the last page. Return to its new last page.
      final total = _pageUnits(result);
      if (pageOffset > 0 && pageOffset >= total) {
        pageOffset = total > 0 ? ((total - 1) ~/ _pageSize) * _pageSize : 0;
        result = await _fetchPage(pageOffset, search);
      }
      if (mounted && requestId == _requestId) {
        setState(() {
          _data = result;
          _offset = _requestedOffset = pageOffset;
        });
      }
    } catch (_) {
      if (mounted && requestId == _requestId) {
        setState(() => _error = _savedIds.isEmpty
            ? 'Could not load transactions. Please retry.'
            : 'Could not refresh the review list. Your saved changes are kept.');
      }
    } finally {
      if (mounted && requestId == _requestId) setState(() => _loading = false);
    }
  }

  Future<Map<String, dynamic>> _fetchPage(int offset, String search) {
    final load = widget.load;
    if (load != null) return load(offset, search);
    final api = ref.read(apiClientProvider);
    if (search.isEmpty) {
      return api.get(
          '/transactions/review?group_upi=true&offset=$offset&limit=$_pageSize');
    }
    return api.post('/transactions/review/search',
        data: {'search': search, 'offset': offset, 'limit': _pageSize});
  }

  int _pageUnits(Map<String, dynamic>? data) =>
      ((data?['unit_total'] ?? data?['total']) as num? ?? 0).toInt();

  String? _currentCategory(Map<String, dynamic> row) =>
      row['is_internal_transfer'] == true
          ? 'Own Account Transfer'
          : row['category'] as String?;

  String? _suggestedCategory(
      Map<String, dynamic> row, List<String> categories) {
    final suggestion = row['suggested_category'] as String?;
    return suggestion != null &&
            suggestion != _currentCategory(row) &&
            categories.contains(suggestion)
        ? suggestion
        : null;
  }

  Future<void> _stageSelected(List<String> categories) async {
    final category = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text('Category for ${_selected.length} selected'),
        children: [
          for (final category in categories)
            SimpleDialogOption(
              onPressed: () => Navigator.of(context).pop(category),
              child: category == 'Own Account Transfer'
                  ? Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                          Text(category),
                          Text('Between two accounts you own',
                              style: Theme.of(context).textTheme.bodySmall),
                        ])
                  : Text(category),
            ),
        ],
      ),
    );
    if (!mounted || category == null) return;
    setState(() {
      for (final entry in _selected.entries) {
        _stageCategory(entry.key, entry.value, category);
      }
      _selected.clear();
    });
  }

  void _stageCategory(String id, String? current, String category) {
    if (category == current) {
      _drafts.remove(id);
    } else {
      _drafts[id] = category;
    }
    _rowErrors.remove(id);
  }

  Future<void> _saveChanges() async {
    if (_drafts.isEmpty || _busy) return;
    final api = ref.read(apiClientProvider);
    final revision = ref.read(financialDataRevisionProvider.notifier);
    final changes = _drafts.entries.toList();
    setState(() {
      _saving = true;
      _saveMessage = null;
      for (final change in changes) {
        _rowErrors.remove(change.key);
      }
    });
    var savedCount = 0;
    try {
      final batchSize = widget.save == null ? 200 : 1;
      for (var start = 0; start < changes.length; start += batchSize) {
        final batch = changes.skip(start).take(batchSize).toList();
        try {
          if (widget.save != null) {
            await widget.save!(batch.single.key, batch.single.value);
          } else {
            await api.post('/transactions/categorize/correct-batch', data: {
              'changes': [
                for (final change in batch)
                  {
                    'transaction_id': change.key,
                    'corrected_category': change.value
                  },
              ]
            });
          }
          savedCount += batch.length;
          if (!mounted) return;
          setState(() {
            for (final change in batch) {
              _savedIds.add(change.key);
              _drafts.remove(change.key);
              _selected.remove(change.key);
            }
            _data = {
              ...?_data,
              if (_search.isEmpty)
                'total': ((_data?['total'] as num? ?? 1).toInt() - batch.length)
                    .clamp(0, 1 << 31)
            };
          });
        } catch (_) {
          if (mounted) {
            setState(() {
              for (final change in batch) {
                _rowErrors[change.key] =
                    'Could not save this category. Your selection is kept. Please try again.';
              }
            });
          }
        }
        if (!mounted) return;
      }
      final failedCount = changes.length - savedCount;
      setState(() => _saveMessage = failedCount == 0
          ? 'Saved $savedCount ${savedCount == 1 ? 'transaction' : 'transactions'}. Removed from review.'
          : 'Saved $savedCount. $failedCount could not be saved. Retry with Save changes.');
    } finally {
      // Refresh dependent financial views after a persisted change, even if
      // the user has left this route or refreshing the review queue fails.
      if (savedCount > 0 && revision.mounted) revision.state++;
      if (mounted) setState(() => _saving = false);
    }
    if (mounted && savedCount > 0) await _load();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final rows = _rows;
    final total = (_data?['total'] as num? ?? 0).toInt();
    final searching = _search.isNotEmpty;
    final units = _pageUnits(_data);
    final grouped = _data?.containsKey('unit_total') == true;
    final categories = (_data?['categories'] as List? ?? [])
        .whereType<String>()
        .toSet()
        .toList()
      ..sort();
    return SectionFrame(
      title: 'Review transactions',
      description: _data == null
          ? ''
          : searching
              ? '$total matching ${total == 1 ? 'transaction' : 'transactions'}'
              : '$total pending ${total == 1 ? 'transaction' : 'transactions'}',
      showBack: true,
      child: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(24, 4, 24, 12),
          child: TextField(
            controller: _searchController,
            enabled: !_saving,
            maxLength: 200,
            onChanged: _changeSearch,
            decoration: InputDecoration(
              labelText: 'Search all pending transactions',
              hintText: 'Payee, description, amount, or account',
              prefixIcon: const Icon(Icons.search_rounded),
              counterText: '',
              suffixIcon: _searchController.text.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Clear search',
                      onPressed: _saving
                          ? null
                          : () {
                              _searchController.clear();
                              _changeSearch('');
                            },
                      icon: const Icon(Icons.clear),
                    ),
            ),
          ),
        ),
        if (_loading) const LinearProgressIndicator(),
        Expanded(
            child: ListView(
                key: ValueKey((_search, _offset)),
                padding: const EdgeInsets.fromLTRB(24, 4, 24, 32),
                children: [
              if (_error != null) ...[
                const SizedBox(height: 16),
                Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
                Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton(
                        onPressed: _busy ? null : _load,
                        child: const Text('Retry'))),
              ],
              if (_data != null && rows.isEmpty && !_loading && _error == null)
                DashboardPanel(
                    child: Column(children: [
                  Icon(
                      searching
                          ? Icons.search_rounded
                          : Icons.check_circle_outline_rounded,
                      size: 40,
                      color: theme.colorScheme.primary),
                  const SizedBox(height: 16),
                  Text(
                      searching
                          ? 'No matching transactions'
                          : 'No transactions to review',
                      style: theme.textTheme.titleLarge),
                  const SizedBox(height: 8),
                  Text(searching
                      ? 'Try a different search or clear it.'
                      : 'You’re all caught up.')
                ])),
              for (final debit in [true, false])
                ..._upiGroups(rows, categories, debit: debit),
              for (final row in rows.where((row) => row['is_upi'] != true))
                _transactionRow(row, categories),
            ])),
        if (_saveMessage != null)
          Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
              child: Text(_saveMessage!)),
        if (_selected.isNotEmpty ||
            _drafts.isNotEmpty ||
            units > _pageSize ||
            _offset > 0)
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
                        if (_selected.isNotEmpty) ...[
                          TextButton(
                            onPressed: _busy || categories.isEmpty
                                ? null
                                : () => _stageSelected(categories),
                            child: Text('Set category (${_selected.length})'),
                          ),
                          TextButton(
                            onPressed:
                                _busy ? null : () => setState(_selected.clear),
                            child: const Text('Clear selection'),
                          ),
                        ],
                        if (_drafts.isNotEmpty)
                          FilledButton.icon(
                              onPressed: _busy || _drafts.isEmpty
                                  ? null
                                  : _saveChanges,
                              icon: Icon(
                                  _saving
                                      ? Icons.hourglass_top_rounded
                                      : Icons.check_rounded,
                                  size: 18),
                              label: Text(_saving
                                  ? 'Saving…'
                                  : 'Save changes (${_drafts.length})')),
                        if (units > _pageSize || _offset > 0) ...[
                          TextButton(
                              onPressed: _busy || _offset == 0
                                  ? null
                                  : () {
                                      _changePage(-_pageSize);
                                    },
                              child: const Text('Previous')),
                          Text(
                              total == 0
                                  ? '0 remaining'
                                  : grouped
                                      ? 'Page ${_offset ~/ _pageSize + 1} of ${(units + _pageSize - 1) ~/ _pageSize}'
                                      : '${_offset + 1}–${(_offset + rows.length).clamp(0, total)} of $total',
                              style: theme.textTheme.bodySmall),
                          TextButton(
                              onPressed: _busy || _offset + _pageSize >= units
                                  ? null
                                  : () {
                                      _changePage(_pageSize);
                                    },
                              child: const Text('Next')),
                        ],
                      ]))),
      ]),
    );
  }

  List<Widget> _upiGroups(
      List<Map<String, dynamic>> rows, List<String> categories,
      {required bool debit}) {
    final groups = <String, List<Map<String, dynamic>>>{};
    for (final row in rows) {
      if (row['is_upi'] == true && (row['is_expense'] != false) == debit) {
        final key = row['review_payee_key'] as String?;
        final group =
            key == null ? 'row:${row['transaction_id']}' : 'payee:$key';
        groups.putIfAbsent(group, () => []).add(row);
      }
    }
    if (groups.isEmpty) return [];
    return [
      Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Text(debit ? 'UPI debits' : 'UPI credits',
            style: Theme.of(context).textTheme.titleLarge),
      ),
      for (final entry in groups.entries)
        _upiGroup(entry.key, entry.value, categories, debit),
    ];
  }

  Widget _upiGroup(String key, List<Map<String, dynamic>> rows,
      List<String> categories, bool debit) {
    final label =
        rows.first['review_payee_label'] as String? ?? 'Payee unavailable';
    final payeeKey = rows.first['review_payee_key'] as String? ?? '';
    final showHandle = payeeKey.contains('@') &&
        !payeeKey.contains('/') &&
        payeeKey != label.toLowerCase();
    final selectedCount = rows
        .where((row) => _selected.containsKey(row['transaction_id']))
        .length;
    final stagedCount =
        rows.where((row) => _drafts.containsKey(row['transaction_id'])).length;
    final suggestions = <({String id, String? current, String category})>[];
    for (final row in rows) {
      final id = row['transaction_id'] as String?;
      if (id == null || id.isEmpty || _drafts.containsKey(id)) continue;
      final suggestion = _suggestedCategory(row, categories);
      if (suggestion != null) {
        suggestions.add(
            (id: id, current: _currentCategory(row), category: suggestion));
      }
    }
    final suggestionCount = suggestions.length;
    final groupKey = 'upi-$debit-$key';
    final limit = _groupLimits[groupKey] ?? _groupPreviewSize;
    return ExpansionTile(
      key: PageStorageKey(groupKey),
      title: Text(label),
      subtitle: Text('${showHandle ? '$payeeKey\n' : ''}'
          '${rows.length} ${rows.length == 1 ? 'transaction' : 'transactions'}'
          '${selectedCount > 0 ? ' · $selectedCount selected' : ''}'
          '${stagedCount > 0 ? ' · $stagedCount staged' : ''}'
          '${suggestionCount > 0 ? ' · Suggestions available' : ''}'),
      children: [
        if (rows.length > 1 && suggestionCount > 0)
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: TextButton(
              onPressed: _busy
                  ? null
                  : () => setState(() {
                        for (final suggestion in suggestions) {
                          _stageCategory(suggestion.id, suggestion.current,
                              suggestion.category);
                        }
                      }),
              child: Text(
                  'Apply suggestion to $suggestionCount ${suggestionCount == 1 ? 'matching transaction' : 'matching transactions'}'),
            ),
          ),
        if (rows.length > 1)
          CheckboxListTile(
            title: Text(
                'Select all ${rows.length} ${_search.isEmpty ? 'transactions' : 'matches'}'),
            tristate: true,
            value: selectedCount == rows.length
                ? true
                : selectedCount == 0
                    ? false
                    : null,
            onChanged: _busy
                ? null
                : (_) => setState(() {
                      for (final row in rows) {
                        _selectRow(row, selectedCount != rows.length);
                      }
                    }),
          ),
        for (final row in rows.take(limit)) _transactionRow(row, categories),
        if (rows.length > limit)
          TextButton(
            onPressed: () => setState(
                () => _groupLimits[groupKey] = limit + _groupPreviewSize),
            child: Text('Show more (${rows.length - limit} remaining)'),
          ),
      ],
    );
  }

  void _selectRow(Map<String, dynamic> row, bool selected) {
    final id = row['transaction_id'] as String?;
    if (id == null || id.isEmpty) return;
    if (selected) {
      _selected[id] = _currentCategory(row);
    } else {
      _selected.remove(id);
    }
  }

  Widget _transactionRow(Map<String, dynamic> row, List<String> categories) {
    final theme = Theme.of(context);
    final id = row['transaction_id'] as String? ?? '';
    final amount = (row['amount'] as num?)?.toDouble();
    final currentCategory = _currentCategory(row);
    final payee = row['review_payee_label'] as String?;
    final description = row['description'] as String? ?? 'Transaction';
    final date = row['date'] as String? ?? 'Date unavailable';
    final draft = _drafts[id];
    final suggestedCategory = _suggestedCategory(row, categories);
    final inGroup = row['is_upi'] == true;
    final editing = _editingId == id;
    final amountLabel = amount == null || !amount.isFinite
        ? 'Amount unavailable'
        : '${row['is_expense'] == false ? '+' : '−'}${CurrencyFormatter.formatRupees(amount.abs())}';
    return Column(
        key: ValueKey(id),
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ListTile(
            key: ValueKey('review-$id'),
            contentPadding: const EdgeInsets.symmetric(horizontal: 8),
            leading: inGroup
                ? Checkbox(
                    value: _selected.containsKey(id),
                    semanticLabel:
                        'Select transaction on $date for $amountLabel',
                    onChanged: _busy
                        ? null
                        : (value) =>
                            setState(() => _selectRow(row, value == true)),
                  )
                : null,
            title: Text(inGroup ? date : payee ?? description,
                maxLines: editing ? null : 1,
                overflow:
                    editing ? TextOverflow.visible : TextOverflow.ellipsis),
            subtitle: Text([
              if (!inGroup) date,
              if (draft != null)
                'Unsaved · $draft'
              else ...[
                currentCategory ?? 'Uncategorized',
                if (suggestedCategory != null) 'Suggested · $suggestedCategory',
              ],
            ].join(' · ')),
            trailing: Row(mainAxisSize: MainAxisSize.min, children: [
              Text(amountLabel, style: theme.textTheme.labelLarge),
              Icon(editing ? Icons.expand_less : Icons.expand_more, size: 18),
            ]),
            onTap: () => setState(() => _editingId = editing ? null : id),
          ),
          if (editing)
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 16),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (inGroup || (payee != null && payee != description)) ...[
                      SelectableText(description,
                          key: PageStorageKey('review-description-$id'),
                          style: theme.textTheme.bodyMedium),
                      const SizedBox(height: 4),
                    ],
                    Text(row['account_id'] as String? ?? 'Default account',
                        style: theme.textTheme.bodySmall),
                    if (suggestedCategory != null && draft != suggestedCategory)
                      Align(
                        alignment: AlignmentDirectional.centerStart,
                        child: TextButton(
                          onPressed: _busy || id.isEmpty
                              ? null
                              : () => setState(() {
                                    _stageCategory(
                                        id, currentCategory, suggestedCategory);
                                    _editingId = null;
                                  }),
                          child: Text('Use $suggestedCategory'),
                        ),
                      ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      key: row['is_upi'] == true
                          ? ValueKey((id, _drafts[id]))
                          : ValueKey('category-$id'),
                      initialValue: _drafts[id] ??
                          (categories.contains(currentCategory)
                              ? currentCategory
                              : null),
                      isExpanded: true,
                      decoration: InputDecoration(
                          labelText: 'Assign category',
                          helperText: (draft ?? currentCategory) ==
                                  'Own Account Transfer'
                              ? 'Between two accounts you own'
                              : null),
                      items: categories
                          .map((category) => DropdownMenuItem(
                              value: category,
                              child: Text(category,
                                  overflow: TextOverflow.ellipsis)))
                          .toList(),
                      onChanged: _busy || id.isEmpty
                          ? null
                          : (value) {
                              if (value == null) return;
                              setState(() =>
                                  _stageCategory(id, currentCategory, value));
                            },
                    ),
                  ]),
            ),
          if (_rowErrors[id] != null)
            Text(_rowErrors[id]!,
                style: TextStyle(color: theme.colorScheme.error)),
          const Divider(height: 1),
        ]);
  }
}

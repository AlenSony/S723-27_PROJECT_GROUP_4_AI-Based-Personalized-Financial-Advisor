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
  final _selected = <String, ({String? current, bool debit})>{};
  final _savedIds = <String>{};
  final _rowErrors = <String, String>{};
  String _search = '';
  Timer? _searchDebounce;
  final _searchController = TextEditingController();
  String? _editingId;
  final _groupLimits = <String, int>{};
  bool get _busy => _loading || _saving;
  bool get _canChangeRules => !_busy && _drafts.isEmpty && _selected.isEmpty;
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

  Future<void> _manageRules() async {
    if (!_canChangeRules) return;
    final api = ref.read(apiClientProvider);
    setState(() => _loading = true);
    late final List<Map<String, dynamic>> rules;
    try {
      final response = await api.get('/transactions/review/automation');
      rules = (response['rules'] as List).cast<Map<String, dynamic>>();
    } catch (_) {
      if (mounted) {
        setState(() => _saveMessage = 'Could not load automatic categories.');
      }
      return;
    } finally {
      if (mounted) setState(() => _loading = false);
    }
    if (!mounted) return;
    final rule = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: ListView(
            shrinkWrap: true,
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
            children: [
              Text('Automatic categories',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              const Text(
                  'Three consistent corrections can categorize earlier and future payments. Credits and debits learn separately. Undo keeps your manual choices.'),
              const SizedBox(height: 12),
              if (rules.isEmpty) const Text('No active rules yet.'),
              for (final rule in rules)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title:
                      Text((rule['merchant_name'] ?? rule['payee']) as String),
                  subtitle: Text(
                      "${rule['merchant_name'] != null ? '${rule['payee']}\n' : ''}"
                      "${rule['is_expense'] == false ? 'Credits' : 'Debits'} · ${rule['assigned_count']} automatic\n"
                      "${_ruleDescription(rule)}\n"
                      "${_ruleSource(rule)}"),
                  trailing: TextButton(
                    onPressed: () => Navigator.pop(context, rule),
                    child: const Text('Undo'),
                  ),
                ),
            ]),
      ),
    );
    if (mounted && rule != null) {
      await _changeRule(rule['transaction_id'], rule['payee'], null,
          debit: rule['is_expense'] != false);
    }
  }

  String _ruleSource(Map<String, dynamic> rule) => switch (rule['mode']) {
        'always' => 'Always apply',
        'merchant_directory' => 'Merchant directory',
        'behavioral' => 'Payment pattern and purpose',
        _ => "${rule['confirmation_count']} corrections",
      };

  String _ruleDescription(Map<String, dynamic> rule) {
    if (rule['mode'] != 'mixed') return rule['category'] as String;
    String amount(num value) =>
        CurrencyFormatter.formatRupees(value.toDouble());
    return (rule['bands'] as List)
        .map(
            (b) => "${b['category']} · ${amount(b['min'])}–${amount(b['max'])}")
        .join('\n');
  }

  Future<void> _chooseRule(Map<String, dynamic> row) async {
    final debit = row['is_expense'] != false;
    final suggestion = row['suggested_category'] as String?;
    final choices = suggestion == null ||
            row['suggestion_source'] == 'behavioral'
        ? (_data![debit ? 'expense_categories' : 'credit_categories'] as List)
            .cast<String>()
        : [suggestion];
    final category = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text(debit
            ? 'Always categorize this payee as…'
            : 'Always categorize credits from this sender as…'),
        children: [
          for (final choice in choices)
            SimpleDialogOption(
              onPressed: () => Navigator.pop(context, choice),
              child: Text(choice),
            ),
        ],
      ),
    );
    if (mounted && category != null) {
      await _changeRule(
          row['transaction_id'], row['review_payee_key'], category,
          debit: debit);
    }
  }

  Future<void> _changeRule(String id, String payee, String? category,
      {required bool debit, bool resume = false}) async {
    final undo = category == null && !resume;
    final direction = debit ? 'debits' : 'credits';
    var merchantName = '';
    final confirm = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(undo
            ? 'Stop automatic categories?'
            : resume
                ? 'Resume learned categories?'
                : 'Always use $category?'),
        scrollable: true,
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          Text(undo
              ? 'Automatic $direction for $payee will return to review. Your manual choices will stay saved.'
              : resume
                  ? 'Recheck earlier and future $direction for $payee using your confirmed amounts and categories.'
                  : 'Apply $category to eligible unresolved $direction for $payee, including those outside this page and future uploads. You can undo this under Automatic categories.'),
          if (debit && !undo && !resume)
            TextField(
              key: const ValueKey('merchant-name'),
              maxLength: 64,
              textCapitalization: TextCapitalization.words,
              decoration: const InputDecoration(
                labelText: 'Merchant name (optional)',
                helperText: 'Private to your account',
              ),
              onChanged: (value) => merchantName = value.trim(),
            ),
        ]),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel')),
          FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: Text(undo
                  ? 'Stop and undo'
                  : resume
                      ? 'Resume'
                      : 'Always apply')),
        ],
      ),
    );
    if (!mounted || confirm != true) return;
    final revision = ref.read(financialDataRevisionProvider.notifier);
    setState(() => _saving = true);
    try {
      await ref
          .read(apiClientProvider)
          .post('/transactions/review/automation', data: {
        'transaction_id': id,
        'category': category,
        if (merchantName.isNotEmpty) 'merchant_name': merchantName,
        if (resume) 'resume': true
      });
      if (revision.mounted) revision.state++;
      if (!mounted) return;
      setState(() {
        _editingId = null;
        _saveMessage = undo
            ? 'Automatic matches returned to review.'
            : 'Automatic category saved.';
      });
      await _load(offset: 0);
    } catch (_) {
      if (mounted) {
        setState(() => _saveMessage =
            'Could not update this payee. Refresh and check your corrections.');
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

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

  List<String> _choices(List<String> categories, bool debit) {
    final credits = (_data?['credit_categories'] as List?)?.cast<String>() ??
        const <String>[];
    final common = categories.where((label) => !credits.contains(label));
    return [if (!debit) ...credits, ...common];
  }

  Future<void> _stageSelected(List<String> categories) async {
    final choices =
        _choices(categories, _selected.values.any((item) => item.debit));
    final category = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text('Category for ${_selected.length} selected'),
        children: [
          for (final category in choices)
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
        _stageCategory(entry.key, entry.value.current, category);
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
    final priority = (_data?['priority_groups'] as num?)?.toInt() ?? 0;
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
              if (_data?['expense_categories'] != null)
                Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      if (rows.isNotEmpty)
                        Text('Most pending first',
                            style: theme.textTheme.titleSmall),
                      TextButton.icon(
                        onPressed: _canChangeRules ? _manageRules : null,
                        icon: const Icon(Icons.tune_rounded, size: 18),
                        label: const Text('Automatic categories'),
                      ),
                    ]),
              if (priority > 0 && _offset == 0)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(
                      'The first $priority ${priority == 1 ? 'group covers' : 'groups cover'} '
                      "${_data!['priority_transactions']} pending transactions.",
                      style: theme.textTheme.bodyMedium),
                ),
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
              ..._reviewGroups(rows, categories),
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

  List<Widget> _reviewGroups(
      List<Map<String, dynamic>> rows, List<String> categories) {
    // Keep server ranking across directions and payment methods.
    final groups = <String, List<Map<String, dynamic>>>{};
    for (final row in rows) {
      final key = row['review_payee_key'] as String?;
      final group = key == null
          ? 'row:${row['transaction_id']}'
          : "${row['is_pos'] == true ? 'pos' : 'upi'}:${row['is_expense'] != false}:$key";
      groups.putIfAbsent(group, () => []).add(row);
    }
    return [
      for (final entry in groups.entries)
        if (entry.value.first['is_upi'] == true ||
            entry.value.first['is_pos'] == true)
          _payeeGroup(entry.key, entry.value,
              _choices(categories, entry.value.first['is_expense'] != false))
        else
          _transactionRow(entry.value.first,
              _choices(categories, entry.value.first['is_expense'] != false)),
    ];
  }

  String _paymentSummary(List<Map<String, dynamic>> rows) {
    final amounts = rows
        .map((r) => r['amount'])
        .whereType<num>()
        .map((n) => n.abs())
        .toList()
      ..sort();
    final dates = rows
        .map((r) => DateTime.tryParse(r['date'] ?? ''))
        .whereType<DateTime>()
        .toList()
      ..sort();
    final mid = amounts.length ~/ 2;
    final parts = <String>[];
    if (amounts.isNotEmpty) {
      final median = (amounts[mid] + amounts[(amounts.length - 1) ~/ 2]) / 2;
      parts.add(
          'Median ${CurrencyFormatter.formatRupees(median, showDecimals: median % 1 != 0)}');
    }
    if (dates.length > 1) {
      final days = dates.last.difference(dates.first).inDays;
      final interval = (days / (dates.length - 1)).round();
      parts.add(days == 0
          ? 'Same day'
          : interval < 1
              ? 'Multiple per day'
              : interval == 1
                  ? 'Daily on average'
                  : 'Every $interval days on average');
    }
    return parts.join(' · ');
  }

  Widget _payeeGroup(String groupKey, List<Map<String, dynamic>> rows,
      List<String> categories) {
    final debit = rows.first['is_expense'] != false;
    final rail = rows.first['is_pos'] == true ? 'POS' : 'UPI';
    final label =
        rows.first['review_payee_label'] as String? ?? 'Payee unavailable';
    final payeeKey = rows.first['review_payee_key'] as String? ?? '';
    final types = rows
        .map((r) => r['merchant_type'])
        .whereType<String>()
        .where((s) => s.isNotEmpty)
        .toSet();
    final partial = rows.first['payee_address_partial'] == true;
    final details = [
      if (types.length == 1 &&
          rows.every((r) => r['merchant_type'] == types.first))
        types.first,
      if (partial) 'Partial UPI ID',
    ];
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
      if (id == null ||
          id.isEmpty ||
          _drafts.containsKey(id) ||
          row['context_note'] != null) {
        continue;
      }
      final suggestion = _suggestedCategory(row, categories);
      if (suggestion != null) {
        suggestions.add(
            (id: id, current: _currentCategory(row), category: suggestion));
      }
    }
    final suggestionCount = suggestions.length;
    final eligible =
        rows.where((row) => row['learning_mode'] != null).firstOrNull;
    final mode = eligible?['learning_mode'];
    final count = eligible?['confirmation_count'] ?? 0;
    final limit = _groupLimits[groupKey] ?? _groupPreviewSize;
    return ExpansionTile(
      key: PageStorageKey(groupKey),
      tilePadding: const EdgeInsets.symmetric(horizontal: 8),
      title: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text("$rail ${debit ? 'debits' : 'credits'}",
            style: Theme.of(context).textTheme.labelSmall),
        Text(label),
      ]),
      subtitle: Text('${showHandle ? '$payeeKey\n' : ''}'
          "${details.isEmpty ? '' : '${details.join(' · ')}\n'}"
          '${rows.length} ${rows.length == 1 ? 'transaction' : 'transactions'}'
          '${selectedCount > 0 ? ' · $selectedCount selected' : ''}'
          '${stagedCount > 0 ? ' · $stagedCount staged' : ''}'
          '${suggestionCount > 0 ? ' · Suggestions available' : ''}'),
      children: [
        if (rows.length > 1)
          Align(
              alignment: Alignment.centerLeft,
              child: Text(_paymentSummary(rows))),
        if (eligible != null) ...[
          Align(
            alignment: Alignment.centerLeft,
            child: Text(
                switch (mode) {
                  'conflict' =>
                    'Different past categories. Review each payment separately.',
                  'paused' => 'Automatic categories are paused for this payee.',
                  'learned' =>
                    'Matching payments are categorized automatically. Check these exceptions individually.',
                  'mixed' =>
                    'Different amounts have different categories. Check these exceptions individually.',
                  'always' =>
                    'Only exceptions to your automatic category appear here.',
                  _ =>
                    '$count of 3 matching corrections. Matching earlier and future ${debit ? 'debits' : 'credits'} can be categorized automatically.',
                },
                style: Theme.of(context).textTheme.bodySmall),
          ),
          if (eligible['can_resume'] == true)
            TextButton(
              onPressed: _canChangeRules
                  ? () => _changeRule(
                      eligible['transaction_id'], payeeKey, null,
                      debit: debit, resume: true)
                  : null,
              child: const Text('Resume learned categories'),
            )
          else if (mode == 'suggest' || mode == 'paused')
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(
                onPressed: _canChangeRules ? () => _chooseRule(eligible) : null,
                child: Text(debit
                    ? 'Always categorize this payee…'
                    : 'Always categorize credits from this sender…'),
              ),
            ),
        ],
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
      _selected[id] =
          (current: _currentCategory(row), debit: row['is_expense'] != false);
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
    final inGroup = row['is_upi'] == true || row['is_pos'] == true;
    final paymentDetails = [
      if (!inGroup && (row['payment_method'] ?? '') != '')
        row['payment_method'],
      if ((row['payee_bank'] ?? '') != '') row['payee_bank'],
      if ((row['merchant_type'] ?? '') != '')
        "${row['merchant_type']} · MCC ${row['merchant_code']}",
      if ((row['payment_reference'] ?? '') != '')
        "Ref ${row['payment_reference']}",
    ].join(' · ');
    final description = row['description'] as String? ?? 'Transaction';
    final date = row['date'] as String? ?? 'Date unavailable';
    final draft = _drafts[id];
    final suggestedCategory = _suggestedCategory(row, categories);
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
                if (row['context_note'] is String)
                  row['context_note'] as String,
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
                    if (paymentDetails.isNotEmpty) ...[
                      Text(paymentDetails, style: theme.textTheme.bodySmall),
                      const SizedBox(height: 6),
                    ],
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

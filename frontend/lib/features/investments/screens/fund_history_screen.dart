import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exceptions.dart';
import '../../../core/utils/currency_format.dart';
import '../models/fund_history.dart';
import '../providers/fund_history_provider.dart';
import '../widgets/fund_history_chart.dart';
import '../widgets/investment_ui.dart';

/// All changes on this screen are local scenarios, independent of My plan.
class FundHistoryScreen extends ConsumerStatefulWidget {
  const FundHistoryScreen(
      {super.key,
      this.codes = const [],
      this.sip = 5000,
      this.months = 36,
      this.split,
      this.startWithSip = false});
  final List<int> codes;
  final int sip;
  final int months;
  final List<int>? split;
  final bool startWithSip;
  @override
  ConsumerState<FundHistoryScreen> createState() => _HistoryState();
}

class _HistoryState extends ConsumerState<FundHistoryScreen> {
  late List<int> _codes = widget.codes;
  late HistoryMode _mode =
      widget.startWithSip ? HistoryMode.sip : HistoryMode.performance;
  late final _amount = TextEditingController(text: widget.sip.toString());
  final _step = TextEditingController(text: '0');
  final _form = GlobalKey<FormState>();
  late int _months = widget.months;
  int _day = 1;
  late int _sip = widget.sip;
  double _growth = 0;
  bool get _mix => widget.split != null;
  bool _dirty = false;

  @override
  void dispose() {
    _amount.dispose();
    _step.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final funds = ref.watch(fundCatalogueProvider);
    return Scaffold(
      appBar: AppBar(title: Text(_mix ? 'Backtest SIP mix' : 'Fund research')),
      body: SafeArea(
          child: Center(
              child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 1050),
        child: funds.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (_, __) => _retry('Could not load the fund catalogue.',
              () => ref.invalidate(fundCatalogueProvider)),
          data: (list) => list.isEmpty
              ? _retry('Waiting for current fund data.',
                  () => ref.invalidate(fundCatalogueProvider))
              : _content(list),
        ),
      ))),
    );
  }

  Widget _retry(String message, VoidCallback retry) => Center(
      child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text(message),
            TextButton(onPressed: retry, child: const Text('Try again')),
          ])));

  Widget _content(List<ResearchFund> list) {
    final byCode = {for (final f in list) f.code: f};
    final missing = _codes.any((c) => !byCode.containsKey(c));
    final selected = [
      for (final c in _codes)
        if (byCode[c] != null) byCode[c]!
    ];
    final fromSip = _mode == HistoryMode.sip;
    return ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 60),
        children: [
          InvestmentPanel(
              padding: 16,
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    InvestmentHeading(
                        _mix
                            ? 'Proposed monthly split'
                            : 'Compare up to four funds',
                        subtitle: _mix
                            ? 'Only the allocated part of the proposed SIP is replayed.'
                            : 'Explore the full catalogue. These historical comparisons do not change your plan.'),
                    const SizedBox(height: 12),
                    if (missing)
                      const Text(
                          'A chosen fund is unavailable. Refresh the shortlist or change the selection.'),
                    for (final f in selected)
                      Row(children: [
                        Expanded(
                            child: Text(_mix
                                ? '${f.name} · ${formatINR(widget.split![_codes.indexOf(f.code)].toDouble())}'
                                : f.name)),
                        if (!_mix)
                          IconButton(
                              tooltip: 'Remove ${f.name}',
                              icon: const Icon(Icons.close, size: 18),
                              onPressed: () => setState(
                                  () => _codes = [..._codes]..remove(f.code))),
                      ]),
                    if (!_mix)
                      OutlinedButton.icon(
                          onPressed: () async {
                            final codes = await showDialog<List<int>>(
                                context: context,
                                builder: (_) => _FundPicker(list,
                                    selected.map((s) => s.code).toList()));
                            if (mounted && codes != null) {
                              setState(() => _codes = codes);
                            }
                          },
                          icon: const Icon(Icons.add_chart),
                          label: Text(_codes.isEmpty
                              ? 'Choose funds'
                              : 'Change funds')),
                    if (_codes.isNotEmpty && !missing) ...[
                      const Divider(height: 26),
                      Wrap(spacing: 8, runSpacing: 6, children: [
                        for (final (mode, title) in const [
                          (HistoryMode.performance, 'Returns'),
                          (HistoryMode.nav, 'NAV'),
                          (HistoryMode.sip, 'SIP backtest')
                        ])
                          ChoiceChip(
                              label: Text(title),
                              selected: mode == _mode,
                              showCheckmark: false,
                              onSelected: (_) => setState(() => _mode = mode)),
                      ]),
                      const SizedBox(height: 8),
                      Wrap(
                          spacing: 10,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            const Text('Period'),
                            for (final years in [1, 3, 5])
                              ChoiceChip(
                                  label: Text('${years}Y'),
                                  selected: _months == years * 12,
                                  showCheckmark: false,
                                  onSelected: (_) =>
                                      setState(() => _months = years * 12)),
                          ]),
                      if (fromSip) ...[
                        const SizedBox(height: 12),
                        Text(_mix
                            ? 'Starting SIP · ${formatINR(_sip.toDouble())} per month'
                            : 'Each fund receives the same hypothetical SIP as a separate alternative.'),
                        const SizedBox(height: 14),
                        _inputs(),
                      ],
                    ],
                  ])),
          if (!missing && selected.isNotEmpty && (!fromSip || !_dirty)) ...[
            const SizedBox(height: 16),
            _results(selected),
          ],
          const SizedBox(height: 16),
          Text(
              'AMFI data via TigZig · Completed months only. Current schemes are shown with hindsight. '
              'Historical performance cannot predict future returns.',
              style: Theme.of(context).textTheme.bodySmall),
        ]);
  }

  Widget _inputs() => Form(
      key: _form,
      child: Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            if (!_mix)
              SizedBox(
                  width: 188,
                  child: TextFormField(
                    controller: _amount,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                        labelText: 'Monthly SIP (₹)',
                        border: OutlineInputBorder()),
                    onChanged: (_) => setState(() => _dirty = true),
                    validator: (v) {
                      final n = int.tryParse(v?.trim() ?? '');
                      return n == null || n <= 0 || n > 100000000
                          ? 'Enter ₹1 to ₹10 crore'
                          : null;
                    },
                  )),
            SizedBox(
                width: 176,
                child: TextFormField(
                  controller: _step,
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(
                      labelText: 'Yearly step-up (%)',
                      border: OutlineInputBorder()),
                  onChanged: (_) => setState(() => _dirty = true),
                  validator: (v) {
                    final n = double.tryParse(v?.trim() ?? '');
                    return n == null || !n.isFinite || n < 0 || n > 30
                        ? 'Enter 0 to 30'
                        : null;
                  },
                )),
            SizedBox(
                width: 128,
                child: DropdownButtonFormField<int>(
                  initialValue: _day,
                  decoration: const InputDecoration(
                      labelText: 'SIP day', border: OutlineInputBorder()),
                  items: [
                    for (int i = 1; i <= 25; i++)
                      DropdownMenuItem(value: i, child: Text('$i'))
                  ],
                  onChanged: (v) {
                    if (v != null) setState(() => _day = v);
                  },
                )),
            FilledButton(
                onPressed: () {
                  if (_form.currentState!.validate()) {
                    setState(() {
                      _sip = int.parse(_amount.text.trim());
                      _growth = double.parse(_step.text.trim());
                      _dirty = false;
                    });
                  }
                },
                child: const Text('Run backtest')),
          ]));

  Widget _results(List<ResearchFund> selected) {
    final key = jsonEncode({
      'codes': _codes,
      'months': _months,
      'monthly_sip': _sip,
      'day': _mode == HistoryMode.sip ? _day : 1,
      'annual_step_pct': _growth,
      if (_mix) 'split': widget.split
    });
    final provider = historyProvider(key);
    return ref.watch(provider).when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => _retry(
              e is ApiException && e.statusCode == 422
                  ? e.message
                  : 'Could not load this period.',
              () => ref.invalidate(provider)),
          data: (h) {
            final sip = _mode == HistoryMode.sip;
            final names = [
              for (final f in selected)
                '${f.name.split(' ').first} · ${f.category}'
            ];
            return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  InvestmentPanel(
                      padding: 16,
                      child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            InvestmentHeading(
                                switch (_mode) {
                                  HistoryMode.performance =>
                                    'Cumulative return',
                                  HistoryMode.nav => 'Month-end NAV',
                                  HistoryMode.sip =>
                                    'Invested and portfolio value',
                                },
                                subtitle:
                                    '${historyDate(h.dates.first)} – ${historyDate(h.dates.last)}'),
                            const SizedBox(height: 16),
                            if (sip &&
                                (h.portfolio != null || h.funds.length == 1))
                              _summary(h.portfolio ?? h.funds.first),
                            FundHistoryChart(
                                key: ValueKey(key),
                                history: h,
                                mode: _mode,
                                labels: names),
                            const SizedBox(height: 14),
                            Text(
                                switch (_mode) {
                                  HistoryMode.performance =>
                                    'Each line starts at 0% and tracks the change in NAV from the same date.',
                                  HistoryMode.nav =>
                                    'NAV is the price per unit. Use Returns to compare growth from a common baseline.',
                                  HistoryMode.sip =>
                                    'Purchases use the first common published NAV on or after day $_day each month. '
                                        'Step-ups apply every 12 payments. XIRR is the annualized return on dated payments. '
                                        'This simulation ignores order cutoffs, taxes, exit loads and subscription restrictions.',
                                },
                                style: Theme.of(context).textTheme.bodySmall),
                          ])),
                  const SizedBox(height: 16),
                  _comparison(selected, h, sip),
                ]);
          },
        );
  }

  Widget _summary(SipResult s) => Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Wrap(spacing: 24, runSpacing: 12, children: [
        InvestmentMetric('Invested', investmentMoney(s.invested)),
        InvestmentMetric('Final value', investmentMoney(s.value)),
        InvestmentMetric('Gain / loss', investmentMoney(s.gain)),
        InvestmentMetric('XIRR', _rate(s.xirr)),
      ]));

  String _rate(num? value) =>
      value == null ? '—' : '${value.toStringAsFixed(2)}%';

  Widget _comparison(List<ResearchFund> list, FundHistory h, bool sip) {
    final rows = <String, List<String>>{
      'Riskometer': [for (final f in list) f.risk],
      'Expense ratio': [for (final f in list) '${f.expense}%'],
      'Start NAV': [for (final f in h.funds) '₹${f.navs.first}'],
      'End NAV': [for (final f in h.funds) '₹${f.navs.last}'],
      'Period return': [for (final f in h.funds) _rate(f.returns.last)],
      if (sip) ...{
        'Invested': [for (final f in h.funds) investmentMoney(f.invested)],
        'Final value': [for (final f in h.funds) investmentMoney(f.value)],
        'Gain / loss': [for (final f in h.funds) investmentMoney(f.gain)],
        'XIRR': [for (final f in h.funds) _rate(f.xirr)],
      },
    };
    return InvestmentPanel(
        padding: 16,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          InvestmentHeading(list.length == 1 ? 'Fund details' : 'Side by side',
              subtitle:
                  'Current risk and fees · Performance for the selected period'),
          const SizedBox(height: 12),
          SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: DataTable(
                horizontalMargin: 8,
                columnSpacing: 20,
                headingRowHeight: 96,
                columns: [
                  const DataColumn(label: Text('Metric')),
                  for (final f in list)
                    DataColumn(
                        label: SizedBox(
                            width: 200,
                            child: Text(f.name,
                                maxLines: 3, overflow: TextOverflow.ellipsis)))
                ],
                rows: [
                  for (final row in rows.entries)
                    DataRow(cells: [
                      DataCell(Text(row.key)),
                      for (final value in row.value) DataCell(Text(value)),
                    ])
                ],
              )),
        ]));
  }
}

class _FundPicker extends StatefulWidget {
  const _FundPicker(this.funds, this.initial);
  final List<ResearchFund> funds;
  final List<int> initial;
  @override
  State<_FundPicker> createState() => _FundPickerState();
}

class _FundPickerState extends State<_FundPicker> {
  late final _chosen = [...widget.initial];
  String _search = '';
  @override
  Widget build(BuildContext context) {
    final matches = widget.funds.where((f) =>
        '${f.name} ${f.category} ${f.code}'.toLowerCase().contains(_search));
    return AlertDialog(
      insetPadding: const EdgeInsets.all(12),
      title: Text('Choose funds (${_chosen.length}/4)'),
      content: SizedBox(
          width: 520,
          height: 440,
          child: Column(children: [
            TextField(
                decoration: const InputDecoration(
                    hintText: 'Search name, category or code',
                    prefixIcon: Icon(Icons.search)),
                onChanged: (v) =>
                    setState(() => _search = v.trim().toLowerCase())),
            Expanded(
                child: matches.isEmpty
                    ? const Center(child: Text('No matching funds'))
                    : ListView(children: [
                        for (final f in matches)
                          CheckboxListTile(
                              contentPadding: EdgeInsets.zero,
                              title: Text(f.name),
                              subtitle: Text('${f.risk} · AMFI ${f.code}'),
                              value: _chosen.contains(f.code),
                              onChanged: _chosen.length == 4 &&
                                      !_chosen.contains(f.code)
                                  ? null
                                  : (v) => setState(() {
                                        if (v == true) {
                                          _chosen.add(f.code);
                                        } else {
                                          _chosen.remove(f.code);
                                        }
                                      })),
                      ])),
          ])),
      actions: [
        TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel')),
        FilledButton(
            onPressed:
                _chosen.isEmpty ? null : () => Navigator.pop(context, _chosen),
            child: const Text('Apply')),
      ],
    );
  }
}

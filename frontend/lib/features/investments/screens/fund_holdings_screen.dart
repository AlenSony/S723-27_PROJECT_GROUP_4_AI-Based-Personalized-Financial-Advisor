import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/utils/currency_format.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/fund_holdings.dart';
import '../providers/fund_history_provider.dart';
import '../providers/fund_holdings_provider.dart';
import '../providers/fund_provider.dart';
import '../widgets/investment_ui.dart';

String _cash(num amount) => formatINR(amount.toDouble(), decimalDigits: 2);

class FundHoldingsScreen extends ConsumerStatefulWidget {
  const FundHoldingsScreen({super.key});
  @override
  ConsumerState<FundHoldingsScreen> createState() => _HoldingsState();
}

class _HoldingsState extends ConsumerState<FundHoldingsScreen> {
  late final AppLifecycleListener _lifecycle;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _refresh);
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  void _refresh() => ref.invalidate(fundHoldingsProvider);

  Future<void> _write(Future<void> Function(ApiClient) run) async {
    setState(() => _busy = true);
    try {
      await run(ref.read(apiClientProvider));
      if (mounted) {
        _refresh();
        ref.invalidate(fundPortfolioProvider);
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
            content:
                Text('Could not update holdings. Refresh and try again.')));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _edit(FundHoldings data, [FundHolding? holding]) async {
    final token = ref.read(authSessionTokenProvider);
    final entry = await showDialog<Map<String, dynamic>>(
        context: context,
        builder: (_) => _HoldingEditor(
            holding: holding,
            tracked: data.holdings.map((f) => f.code).toSet()));
    if (!mounted ||
        entry == null ||
        token == null ||
        ref.read(authSessionTokenProvider) != token) {
      return;
    }
    await _write((api) async {
      await api.post(holdingsPath, data: entry);
    });
  }

  Future<void> _remove(FundHolding holding) async {
    final token = ref.read(authSessionTokenProvider);
    final confirmed = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
                title: const Text('Stop tracking this fund?'),
                content: Text(
                    'Remove ${holding.name} from this tracker? Your actual units will be unaffected.'),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(context),
                      child: const Text('Cancel')),
                  FilledButton(
                      onPressed: () => Navigator.pop(context, true),
                      child: const Text('Remove')),
                ]));
    if (!mounted ||
        confirmed != true ||
        token == null ||
        ref.read(authSessionTokenProvider) != token) {
      return;
    }
    await _write((api) => api.delete('$holdingsPath/${holding.code}'));
  }

  @override
  Widget build(BuildContext context) {
    final result = ref.watch(fundHoldingsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('My holdings'), actions: [
        IconButton(
            onPressed: _busy ? null : _refresh,
            tooltip: 'Refresh holdings',
            icon: const Icon(Icons.refresh)),
      ]),
      body: SafeArea(
          child: Center(
              child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 940),
        child: result.when(
          skipLoadingOnRefresh: false,
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (_, __) => Center(
              child: TextButton(
                  onPressed: _refresh,
                  child: const Text('Retry loading holdings'))),
          data: (data) => ListView(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 64),
              children: [
                InvestmentPanel(
                    padding: 18,
                    child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          InvestmentHeading(
                              data.holdings.isEmpty
                                  ? 'Track the funds you own'
                                  : 'Portfolio value',
                              subtitle: data.updated == null
                                  ? null
                                  : 'Market snapshot · ${data.updated}'),
                          if (data.total != null) ...[
                            const SizedBox(height: 16),
                            Wrap(spacing: 24, runSpacing: 12, children: [
                              InvestmentMetric(
                                  'Current value', _cash(data.total!),
                                  large: true),
                              if (data.cost != null)
                                InvestmentMetric(
                                    'Total cost', _cash(data.cost!)),
                              if (data.gain != null)
                                InvestmentMetric(
                                    'Gain / loss', _cash(data.gain!)),
                            ]),
                            if (data.cost == null)
                              const Text(
                                  'Enter the cost of every holding for total gain or loss.'),
                          ],
                          const SizedBox(height: 12),
                          const Text(
                              'Enter units from your latest fund statement. Prices refresh from the daily catalogue. Update units manually after purchases or redemptions.'),
                          const SizedBox(height: 14),
                          FilledButton.icon(
                              onPressed: _busy ? null : () => _edit(data),
                              icon: const Icon(Icons.add),
                              label: const Text('Add holding')),
                          if (_busy) const LinearProgressIndicator(),
                        ])),
                if (data.holdings.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  _Review(data),
                  const SizedBox(height: 22),
                  const InvestmentHeading('Tracked funds'),
                  for (final h in data.holdings) ...[
                    const SizedBox(height: 12),
                    InvestmentPanel(
                        padding: 16,
                        child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              if (h.flagged)
                                InvestmentTag('Above goal risk limit',
                                    color: Theme.of(context).colorScheme.error),
                              Text(h.name,
                                  style:
                                      Theme.of(context).textTheme.titleMedium),
                              const SizedBox(height: 8),
                              Text('${h.units} units · AMFI ${h.code}'),
                              if (h.value != null) ...[
                                Text('NAV ₹${h.nav} on ${h.navDate}'),
                                const SizedBox(height: 12),
                                Wrap(spacing: 20, runSpacing: 8, children: [
                                  InvestmentMetric('Value', _cash(h.value!)),
                                  if (h.gain != null)
                                    InvestmentMetric(
                                        'Gain / loss', _cash(h.gain!)),
                                ]),
                              ] else
                                const Text('Current NAV unavailable'),
                              Wrap(spacing: 8, children: [
                                TextButton(
                                    onPressed:
                                        _busy ? null : () => _edit(data, h),
                                    child: const Text('Edit holding')),
                                TextButton(
                                    onPressed: _busy ? null : () => _remove(h),
                                    child: const Text('Remove')),
                              ]),
                            ])),
                  ],
                ],
              ]),
        ),
      ))),
    );
  }
}

class _Review extends StatelessWidget {
  const _Review(this.data);
  final FundHoldings data;
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return InvestmentPanel(
        padding: 18,
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          InvestmentHeading(
              switch (data.status) {
                'review' => 'Review your allocation',
                'balanced' => 'Within target range',
                _ => 'Rebalancing paused',
              },
              subtitle: data.profile == null
                  ? null
                  : '${data.profile} goal allocation'),
          for (final note in data.notes) ...[
            const SizedBox(height: 10),
            Text(note)
          ],
          if (data.categories.isNotEmpty) ...[
            const SizedBox(height: 12),
            Text(
                'Next SIP · ${_cash(data.budget!)} available. Review starts at 5 percentage points from target or when a fund exceeds your risk limit.'),
            for (final row in data.categories) ...[
              const Divider(height: 28),
              Text(row.category, style: theme.textTheme.titleMedium),
              const SizedBox(height: 6),
              Text('Held · ${row.actual}%'),
              const SizedBox(height: 4),
              LinearProgressIndicator(
                  semanticsLabel: 'Current allocation',
                  value: row.actual / 100,
                  minHeight: 7),
              const SizedBox(height: 8),
              Text('Target · ${row.target}%'),
              const SizedBox(height: 4),
              LinearProgressIndicator(
                  semanticsLabel: 'Target allocation',
                  value: row.target / 100,
                  color: theme.colorScheme.tertiary,
                  minHeight: 7),
              if (row.drift != 0) ...[
                const SizedBox(height: 6),
                Text(
                    '${row.drift.abs()} percentage points ${row.drift > 0 ? 'above' : 'below'} target'),
              ],
              const SizedBox(height: 8),
              Text(row.amount == 0
                  ? 'No new contribution suggested'
                  : '${_cash(row.amount)} → ${row.name}'),
            ],
            if ((data.unallocated ?? 0) > 0)
              Text('Unallocated · ${_cash(data.unallocated!)}'),
            const SizedBox(height: 14),
            Text(
                'This illustration shifts new contributions toward underweight categories. It does not sell units, place orders or change your saved SIP.',
                style: theme.textTheme.bodySmall),
          ],
        ]));
  }
}

class _HoldingEditor extends ConsumerStatefulWidget {
  const _HoldingEditor({required this.holding, required this.tracked});
  final FundHolding? holding;
  final Set<int> tracked;
  @override
  ConsumerState<_HoldingEditor> createState() => _EditorState();
}

class _EditorState extends ConsumerState<_HoldingEditor> {
  final _form = GlobalKey<FormState>();
  late int? _code = widget.holding?.code;
  late final _units =
      TextEditingController(text: widget.holding?.units.toString() ?? '');
  late final _cost =
      TextEditingController(text: widget.holding?.cost?.toString() ?? '');

  @override
  void dispose() {
    _units.dispose();
    _cost.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final holding = widget.holding;
    return AlertDialog(
      insetPadding: const EdgeInsets.all(14),
      scrollable: true,
      title: Text(holding == null ? 'Add holding' : 'Edit holding'),
      content: SizedBox(
          width: 460,
          child: Form(
              key: _form,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (holding != null)
                    Text(holding.name)
                  else
                    ref.watch(fundCatalogueProvider).when(
                          loading: () => const LinearProgressIndicator(),
                          error: (_, __) => TextButton(
                              onPressed: () =>
                                  ref.invalidate(fundCatalogueProvider),
                              child: const Text('Retry catalogue')),
                          data: (funds) {
                            final options = funds
                                .where((f) => !widget.tracked.contains(f.code))
                                .toList();
                            if (options.isEmpty) {
                              return Text(funds.isEmpty
                                  ? 'Waiting for a current catalogue.'
                                  : 'All available funds are tracked.');
                            }
                            return DropdownButtonFormField<int>(
                              isExpanded: true,
                              initialValue: _code,
                              menuMaxHeight: 360,
                              itemHeight: null,
                              decoration:
                                  const InputDecoration(labelText: 'Fund'),
                              items: [
                                for (final f in options)
                                  DropdownMenuItem(
                                      value: f.code,
                                      child: Text(f.name,
                                          maxLines: 2,
                                          overflow: TextOverflow.ellipsis))
                              ],
                              onChanged: (v) => setState(() => _code = v),
                              validator: (v) =>
                                  v == null ? 'Select a fund' : null,
                            );
                          },
                        ),
                  const SizedBox(height: 14),
                  TextFormField(
                      controller: _units,
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                      decoration:
                          const InputDecoration(labelText: 'Current units'),
                      validator: (v) {
                        final n = double.tryParse(v?.trim() ?? '');
                        return n == null ||
                                !n.isFinite ||
                                n < 0.000001 ||
                                n > 1e8
                            ? 'Enter positive units up to 10 crore'
                            : null;
                      }),
                  const SizedBox(height: 12),
                  TextFormField(
                      controller: _cost,
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                      decoration: const InputDecoration(
                          labelText: 'Total cost (₹, optional)',
                          helperText: 'Cost of units still held'),
                      validator: (v) {
                        if (v == null || v.trim().isEmpty) return null;
                        final n = double.tryParse(v.trim());
                        return n == null || !n.isFinite || n < 0.01 || n > 1e12
                            ? 'Check total cost'
                            : null;
                      }),
                ],
              ))),
      actions: [
        TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel')),
        FilledButton(
            onPressed: () {
              if (!_form.currentState!.validate() || _code == null) return;
              Navigator.pop(context, <String, dynamic>{
                'code': _code,
                'units': double.parse(_units.text.trim()),
                'cost': double.tryParse(_cost.text.trim())
              });
            },
            child: const Text('Save holding')),
      ],
    );
  }
}

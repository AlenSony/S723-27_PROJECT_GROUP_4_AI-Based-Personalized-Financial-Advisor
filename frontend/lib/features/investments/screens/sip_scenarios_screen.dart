import 'package:flutter/material.dart';

import '../../../core/utils/currency_format.dart';
import '../models/investment_plan.dart';
import '../models/sip_scenarios.dart';
import '../widgets/investment_ui.dart';
import '../widgets/sip_scenarios_chart.dart';

String _number(double n) => n.toString().replaceFirst(RegExp(r'\.0$'), '');

/// A local illustration. Inputs never change the recommendation or saved plan.
class SipScenariosScreen extends StatefulWidget {
  const SipScenariosScreen(
      {super.key,
      required this.plan,
      this.fromFunds = false,
      this.initialScenarios});
  final InvestmentPlan plan;
  final bool fromFunds;
  final SipScenarios? initialScenarios;

  @override
  State<SipScenariosScreen> createState() => _SipScenariosState();
}

class _SipScenariosState extends State<SipScenariosScreen> {
  late final _fields = List.generate(5, (_) => TextEditingController());
  bool _targetIsToday = false;
  int _reset = 0;

  @override
  void initState() {
    super.initState();
    _defaults();
  }

  void _defaults() {
    final plan = widget.plan;
    _reset++;
    final initial = widget.initialScenarios;
    _targetIsToday = initial?.targetIsToday ?? false;
    for (var i = 0; i < 3; i++) {
      final rate = initial?.rates[i] ?? plan.annualReturnPct + (i - 1) * 3;
      _fields[i].text = _number(rate.clamp(-20.0, 30.0).toDouble());
    }
    _fields[3].text = _number(initial?.inflation ?? 5);
    _fields[4].text =
        plan.targetAmount == null ? '' : _number(plan.targetAmount!);
  }

  @override
  void dispose() {
    for (final c in _fields) {
      c.dispose();
    }
    super.dispose();
  }

  double? _value(int i) => double.tryParse(_fields[i].text.trim());

  String? _error(int i) {
    final v = _value(i);
    if (i == 4 && _fields[i].text.trim().isEmpty) return null;
    if (v == null || !v.isFinite) return 'Enter a number';
    if (i == 4) {
      return v <= 0 || v > 1e10
          ? 'Use a positive amount up to ₹1,000 crore'
          : null;
    }
    if (v > 30 || v < (i == 3 ? 0 : -20)) {
      return i == 3 ? 'Use 0 to 30' : 'Use −20 to 30';
    }
    return null;
  }

  Widget _input(int i, String label) => TextField(
        controller: _fields[i],
        decoration: InputDecoration(
          labelText: label,
          errorText: _error(i),
          errorMaxLines: 2,
          suffixText: i < 4 ? '%' : null,
          prefixText: i == 4 ? '₹ ' : null,
          border: const OutlineInputBorder(),
        ),
        keyboardType:
            TextInputType.numberWithOptions(signed: i < 3, decimal: true),
        onChanged: (_) => setState(() {}),
      );

  @override
  Widget build(BuildContext context) {
    final plan = widget.plan;
    final valid = !_fields.asMap().keys.any((i) => _error(i) != null);
    final outOfOrder =
        valid && (_value(0)! > _value(1)! || _value(1)! > _value(2)!);
    final projection = !valid || outOfOrder
        ? null
        : SipScenarios(
            plan: plan,
            rates: [for (int i = 0; i < 3; i++) _value(i)!],
            inflation: _value(3)!,
            target: _value(4),
            targetIsToday: _targetIsToday,
          );
    final theme = Theme.of(context);
    final name = plan.goalName.isEmpty ? 'SIP' : plan.goalName;
    return Scaffold(
      appBar: AppBar(title: const Text('SIP scenarios'), actions: [
        TextButton(
            onPressed: () => setState(_defaults), child: const Text('Reset')),
      ]),
      body: SafeArea(
          child: Center(
              child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 920),
        child: ListView(
          keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 52),
          children: [
            InvestmentPanel(
                padding: 18,
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      InvestmentHeading(name,
                          subtitle:
                              '${plan.months} months · ${widget.initialScenarios != null ? "Chat preview" : widget.fromFunds ? "Recommended mix" : "My plan preview"}'),
                      const SizedBox(height: 16),
                      Wrap(spacing: 24, runSpacing: 12, children: [
                        InvestmentMetric(
                            'Starting SIP', formatINR(plan.monthlySip)),
                        InvestmentMetric(
                            'Starting balance', formatINR(plan.initialAmount)),
                        InvestmentMetric('Yearly SIP increase',
                            '${_number(plan.annualIncomeGrowthPct)}%'),
                      ]),
                      const SizedBox(height: 12),
                      if (widget.fromFunds && widget.initialScenarios == null)
                        const Text(
                            'Only the allocated SIP and your plan’s starting balance are included. Tracked holdings and unallocated cash are excluded.'),
                      const Text(
                          'These illustrations use the same return assumption across the mix. They do not predict fund performance or change your plan.'),
                    ])),
            const SizedBox(height: 16),
            InvestmentPanel(
                padding: 18,
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const InvestmentHeading('Annual assumptions',
                          subtitle:
                              'Edit the rates to compare outcomes. The starting values are examples.'),
                      const SizedBox(height: 20),
                      LayoutBuilder(builder: (context, box) {
                        final scale =
                            MediaQuery.textScalerOf(context).scale(14) / 14;
                        final columns = box.maxWidth >= 720 * scale
                            ? 4
                            : box.maxWidth >= 300 * scale
                                ? 2
                                : 1;
                        return Wrap(spacing: 12, runSpacing: 18, children: [
                          for (final (i, label) in const [
                            'Lower',
                            'Baseline',
                            'Higher',
                            'Inflation'
                          ].indexed)
                            SizedBox(
                                width: (box.maxWidth + 12) / columns - 12,
                                child: _input(i, label)),
                        ]);
                      }),
                      if (outOfOrder) ...[
                        const SizedBox(height: 12),
                        Text(
                            'Keep the baseline between the lower and higher returns.',
                            style: TextStyle(color: theme.colorScheme.error)),
                      ],
                      const SizedBox(height: 20),
                      _input(4, 'Goal amount (optional)'),
                      const SizedBox(height: 8),
                      SwitchListTile.adaptive(
                        contentPadding: EdgeInsets.zero,
                        title: const Text('Goal is in today’s rupees'),
                        subtitle: Text(_targetIsToday
                            ? 'Inflation will increase this amount until the goal date.'
                            : 'This amount is already the future target, as in My plan.'),
                        value: _targetIsToday,
                        onChanged: (v) => setState(() => _targetIsToday = v),
                      ),
                    ])),
            const SizedBox(height: 16),
            if (projection == null)
              const Text('Check the assumptions to see the updated results.')
            else ...[
              InvestmentPanel(
                  padding: 18,
                  child: SipScenariosChart(
                      key: ValueKey(_reset), scenarios: projection)),
              const SizedBox(height: 16),
              _Outcomes(scenarios: projection, plan: plan),
              const SizedBox(height: 14),
              Text(
                  'Contributions arrive at month end and increase after each 12 payments. Check affordability before increasing a SIP. Estimates exclude taxes and fees.',
                  style: theme.textTheme.bodySmall),
            ],
          ],
        ),
      ))),
    );
  }
}

class _Outcomes extends StatelessWidget {
  const _Outcomes({required this.scenarios, required this.plan});
  final SipScenarios scenarios;
  final InvestmentPlan plan;

  @override
  Widget build(BuildContext context) {
    final target = scenarios.futureTarget;
    final theme = Theme.of(context);
    return InvestmentPanel(
        padding: 18,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            InvestmentHeading('At the goal date',
                subtitle:
                    'Total paid in · ${formatINR(scenarios.paths.first.contributed)}'),
            const SizedBox(height: 12),
            if (target == null)
              const Text(
                  'Enter a goal amount above to estimate a shortfall and the starting SIP needed.')
            else
              InvestmentMetric('Target in future rupees', formatINR(target),
                  large: true),
            for (final (i, path) in scenarios.paths.indexed) ...[
              const Divider(height: 30),
              Text(
                  '${scenarioLabels[i]} · ${_number(scenarios.rates[i])}% annual return',
                  style: theme.textTheme.titleMedium),
              const SizedBox(height: 12),
              Wrap(spacing: 26, runSpacing: 14, children: [
                InvestmentMetric('Future value', formatINR(path.futureValue)),
                InvestmentMetric('In today’s rupees',
                    formatINR(scenarios.todayValues[i].last)),
                if (target != null) ...[
                  InvestmentMetric(
                      (path.futureValue - target).abs() < 0.005
                          ? 'On target'
                          : path.futureValue < target
                              ? 'Shortfall'
                              : 'Surplus',
                      formatINR((path.futureValue - target).abs(),
                          decimalDigits: 2)),
                  InvestmentMetric(
                      'Starting SIP needed',
                      formatINR(
                          (path.requiredMonthly! - 1e-8).ceil().toDouble())),
                ],
              ]),
              if (target != null &&
                  path.requiredMonthly! > plan.monthlySip + 1e-8) ...[
                const SizedBox(height: 10),
                Text(
                    'This would need ${formatINR((path.requiredMonthly! - plan.monthlySip - 1e-8).ceilToDouble())} more per month at the start. Check your budget before making changes.'),
              ],
            ],
          ],
        ));
  }
}

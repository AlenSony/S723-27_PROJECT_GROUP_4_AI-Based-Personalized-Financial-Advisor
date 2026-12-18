import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../dashboard/widgets/dashboard_panel.dart';

final _rupees =
    NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 2);
String rupees(num value) =>
    _rupees.format(value).replaceFirst(RegExp(r'\.00$'), '');

class TaxPanel extends StatelessWidget {
  const TaxPanel({super.key, required this.child, this.tint = false});
  final Widget child;
  final bool tint;

  @override
  Widget build(BuildContext context) => DashboardPanel(
        tint: tint,
        padding: const EdgeInsets.all(20),
        child: Material(type: MaterialType.transparency, child: child),
      );
}

class TaxResults extends StatelessWidget {
  const TaxResults(
      {super.key,
      required this.report,
      required this.onReview,
      required this.onExport});
  final Map<String, dynamic> report;
  final VoidCallback onReview;
  final ValueChanged<String> onExport;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final t = report['totals'] as Map;
    final c = report['comparison'] as Map?;
    final receipts = report['receipts'] as Map;
    Widget panel(String title, List<Widget> contents, {bool tint = false}) =>
        Padding(
            padding: const EdgeInsets.only(top: 14),
            child: TaxPanel(
                tint: tint,
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(title, style: theme.textTheme.titleLarge),
                      const SizedBox(height: 12),
                      ...contents
                    ])));
    Widget item(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Wrap(
            alignment: WrapAlignment.spaceBetween,
            spacing: 14,
            runSpacing: 4,
            children: [
              Text(label),
              Text(value, style: theme.textTheme.titleSmall)
            ]));
    Widget compare(String label, String old, String newer,
        {bool strong = false}) {
      final style =
          strong ? theme.textTheme.titleSmall : theme.textTheme.bodyMedium;
      return Padding(
          padding: const EdgeInsets.symmetric(vertical: 8),
          child: Row(children: [
            Expanded(flex: 4, child: Text(label, style: style)),
            for (final n in [old, newer])
              Expanded(
                  flex: 3,
                  child: Align(
                      alignment: Alignment.centerRight,
                      child: FittedBox(
                          fit: BoxFit.scaleDown, child: Text(n, style: style))))
          ]));
    }

    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      panel(
          'Statement overview',
          [
            Text(
                "${t['count']} transactions across ${t['months']} of 12 months. Totals include only uploaded activity."),
            const SizedBox(height: 12),
            for (final pair in const {
              'credits': 'Total credits',
              'debits': 'Total debits',
              'income': 'Identified income',
              'spending': 'Identified spending',
              'business': 'Business receipts',
              'excluded': 'Excluded receipts'
            }.entries)
              item(pair.value, rupees(t[pair.key])),
            item('Unresolved credits', rupees(receipts['Review'])),
            const Divider(height: 24),
            Text(
                "${t['flagged']} flagged for review · ${t['recurring']} recurring transactions",
                style: theme.textTheme.titleSmall),
            const SizedBox(height: 12),
            FilledButton.icon(
                onPressed: onReview,
                icon: const Icon(Icons.fact_check_outlined),
                label: const Text('Review transactions')),
            const SizedBox(height: 10),
            const Text(
                'Unresolved credits stay outside the estimate until classified. Review any loan, gift, reimbursement or transfer before excluding it.'),
          ],
          tint: true),
      panel('Regime comparison', [
        if (c == null)
          for (final reason in report['blockers'])
            Padding(
                padding: const EdgeInsets.only(bottom: 8), child: Text(reason))
        else ...[
          Text(
              c['lower'] == 'Equal'
                  ? 'Both regimes have the same liability.'
                  : "${c['lower']} regime is lower by ${rupees(c['savings'])}.",
              style: theme.textTheme.titleMedium
                  ?.copyWith(color: theme.colorScheme.primary)),
          const SizedBox(height: 8),
          if (t['months'] < 12)
            const Text('Partial year. Missing months have not been projected.'),
          const Text(
              'Bank credits can be net of tax. Use gross amounts and verified tax credits in Edit inputs.'),
          const SizedBox(height: 10),
          compare('Estimate', 'Old', 'New', strong: true),
          for (final e in (report['tax_lines'] as Map).entries) ...[
            if (['taxable', 'liability', 'payable'].contains(e.key))
              const Divider(),
            compare(
                e.key == 'rebate'
                    ? "Rebate · ${report['rebate_section']}"
                    : e.value,
                rupees(c['old'][e.key]),
                rupees(c['new'][e.key]),
                strong: ['taxable', 'liability', 'payable'].contains(e.key))
          ],
          ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('Income used in this estimate'),
              children: [
                for (final e in const {
                  'salary': 'Salary',
                  'interest': 'Interest',
                  'profit': 'Business profit',
                  'other_income': 'Other income'
                }.entries)
                  if (report['inputs'][e.key] != null)
                    item("${e.value} · ${report['input_sources'][e.key]}",
                        rupees(report['inputs'][e.key]))
              ]),
        ],
        const SizedBox(height: 8),
        Text(
            'Preliminary estimate. Verify exclusions, deductions and eligibility with a Chartered Accountant before filing.',
            style: theme.textTheme.bodySmall),
      ]),
      panel('Monthly cash flow', [
        _MonthChart(months: report['monthly']),
        const SizedBox(height: 12),
        Text(
            'Spending excludes transfers, cash withdrawals, investments and card repayments. Business receipts are shown separately from income.',
            style: theme.textTheme.bodySmall),
      ]),
      panel('Receipt breakdown', [
        for (final e in receipts.entries)
          if (e.value != 0) item(e.key, rupees(e.value)),
        const SizedBox(height: 12),
        ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: const Text('Payment methods'),
            children: [
              compare('Channel', 'Credits', 'Debits', strong: true),
              for (final e in (report['methods'] as Map).entries)
                compare("${e.key} ( ${e.value['count']} )",
                    rupees(e.value['credits']), rupees(e.value['debits']))
            ])
      ]),
      panel('Checks before filing', [
        for (final note in report['notes'])
          Padding(
              padding: const EdgeInsets.only(bottom: 12), child: Text(note)),
        const Divider(height: 28),
        const Text(
            'The report includes transaction details. Store it securely.'),
        const SizedBox(height: 12),
        Wrap(spacing: 12, runSpacing: 8, children: [
          for (final e in const {'pdf': 'PDF', 'xlsx': 'Excel'}.entries)
            OutlinedButton.icon(
                onPressed: () => onExport(e.key),
                icon: const Icon(Icons.download_outlined),
                label: Text(e.value))
        ]),
      ])
    ]);
  }
}

class _MonthChart extends StatefulWidget {
  const _MonthChart({required this.months});
  final Map<String, dynamic> months;
  @override
  State<_MonthChart> createState() => _MonthChartState();
}

class _MonthChartState extends State<_MonthChart> {
  String? selected;
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = [
      theme.colorScheme.primary,
      theme.brightness == Brightness.dark
          ? const Color(0xfff3a86d)
          : const Color(0xffaa5523)
    ];
    final months = widget.months;
    final max = months.values.fold<num>(
        1,
        (p, m) =>
            math.max(p, math.max(m['income'] as num, m['spending'] as num)));
    final key = selected ??
        months.keys.lastWhere((k) => months[k]['count'] > 0,
            orElse: () => months.keys.first);
    final month = months[key];
    String label(String k) => DateFormat('MMM').format(DateTime.parse('$k-01'));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 16, runSpacing: 6, children: [
        for (final (i, text) in ['Income', 'Spending'].indexed)
          Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(Icons.square_rounded, size: 12, color: colors[i]),
            const SizedBox(width: 5),
            Text(text)
          ])
      ]),
      const SizedBox(height: 14),
      for (final entry in months.entries)
        Semantics(
            button: true,
            selected: key == entry.key,
            label:
                "${entry.key}, income ${rupees(entry.value['income'])}, spending ${rupees(entry.value['spending'])}",
            child: InkWell(
                onTap: () => setState(() => selected = entry.key),
                child: Container(
                    color: key == entry.key
                        ? theme.colorScheme.primary.withValues(alpha: .08)
                        : null,
                    padding:
                        const EdgeInsets.symmetric(vertical: 6, horizontal: 6),
                    child: Row(children: [
                      SizedBox(
                          width: 48,
                          child: Text(label(entry.key),
                              style: theme.textTheme.labelMedium)),
                      Expanded(
                          child: entry.value['count'] == 0
                              ? Text('No activity',
                                  style: theme.textTheme.bodySmall)
                              : Column(children: [
                                  for (final (i, k)
                                      in ['income', 'spending'].indexed)
                                    Padding(
                                        padding: const EdgeInsets.symmetric(
                                            vertical: 1),
                                        child: Align(
                                            alignment: Alignment.centerLeft,
                                            child: FractionallySizedBox(
                                                widthFactor:
                                                    entry.value[k] / max,
                                                child: Container(
                                                    height: 7,
                                                    color: colors[i]))))
                                ]))
                    ])))),
      const Divider(height: 28),
      Text(DateFormat('MMMM yyyy').format(DateTime.parse('$key-01')),
          style: theme.textTheme.titleSmall),
      const SizedBox(height: 6),
      Wrap(spacing: 18, runSpacing: 6, children: [
        for (final e in const {
          'income': 'Income',
          'spending': 'Spending',
          'business': 'Business receipts',
          'credits': 'Credits',
          'debits': 'Debits'
        }.entries)
          Text('${e.value}  ${rupees(month[e.key])}')
      ]),
    ]);
  }
}

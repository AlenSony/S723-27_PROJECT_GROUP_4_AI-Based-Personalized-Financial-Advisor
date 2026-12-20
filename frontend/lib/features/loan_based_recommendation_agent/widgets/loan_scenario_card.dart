import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_formatter.dart';
import '../models/loan_assessment.dart';
import '../models/loan_repayment.dart';
import 'loan_installment_chart.dart';
import 'loan_tenure_warning.dart';

enum _LoanVariable {
  amount('Amount'),
  rate('Interest rate'),
  tenure('Tenure');

  const _LoanVariable(this.label);
  final String label;
}

enum _LoanMetric {
  emi('Monthly EMI'),
  interest('Total interest');

  const _LoanMetric(this.label);
  final String label;
}

class LoanScenarioCard extends StatefulWidget {
  const LoanScenarioCard({
    super.key,
    this.initialTerms,
    this.initialAmount,
    this.initialRate,
    this.initialMonths,
    this.readOnlyRate = false,
    this.onTermsChanged,
    this.estimationNote,
    this.showInstallmentBreakdown = false,
  });

  final LoanTerms? initialTerms;
  final double? initialAmount;
  final double? initialRate;
  final int? initialMonths;
  final bool readOnlyRate;
  final ValueChanged<LoanTerms?>? onTermsChanged;
  final String? estimationNote;
  final bool showInstallmentBreakdown;

  @override
  State<LoanScenarioCard> createState() => _LoanScenarioCardState();
}

class _LoanScenarioCardState extends State<LoanScenarioCard> {
  late double? _amount = widget.initialTerms?.amount ?? widget.initialAmount;
  late double? _annualRate =
      widget.initialTerms?.annualRate ?? widget.initialRate;
  late int? _months = widget.initialTerms?.months ?? widget.initialMonths;
  _LoanVariable _variable = _LoanVariable.tenure;
  _LoanMetric _metric = _LoanMetric.emi;

  static double? _readDecimal(String text, double min, double max) {
    final value = double.tryParse(text.replaceAll(',', '').trim());
    return value != null && value.isFinite && value >= min && value <= max
        ? value
        : null;
  }

  static String _editableNumber(double? value) => value == null
      ? ''
      : value == value.roundToDouble()
          ? value.toStringAsFixed(0)
          : '$value';

  LoanTerms? get _terms {
    final amount = _amount;
    final rate = _annualRate;
    final months = _months;
    if (amount == null || rate == null || months == null) return null;
    return LoanTerms(amount: amount, annualRate: rate, months: months);
  }

  void _editTerms(VoidCallback edit) {
    setState(edit);
    widget.onTermsChanged?.call(_terms);
  }

  Widget _input({
    required String label,
    required String initial,
    required String? error,
    required ValueChanged<String> onChanged,
    bool decimal = true,
    bool readOnly = false,
  }) =>
      SizedBox(
        width: 168,
        child: TextFormField(
          initialValue: initial,
          readOnly: readOnly,
          autovalidateMode: AutovalidateMode.onUserInteraction,
          validator: (_) => error,
          keyboardType: TextInputType.numberWithOptions(decimal: decimal),
          decoration: InputDecoration(
            labelText: label,
            border: const OutlineInputBorder(),
            isDense: true,
          ),
          onChanged: onChanged,
        ),
      );

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final terms = _terms;
    return Card(
      margin: EdgeInsets.zero,
      elevation: 0,
      color: AppColors.surfaceLight,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: AppColors.borderLight),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Loan simulator', style: theme.textTheme.titleMedium),
            const SizedBox(height: 14),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              children: [
                _input(
                  label: 'Loan amount (₹)',
                  initial: _editableNumber(
                      widget.initialTerms?.amount ?? widget.initialAmount),
                  error: _amount == null ? 'Enter ₹1 to ₹1,000 Cr' : null,
                  onChanged: (value) => _editTerms(() =>
                      _amount = _readDecimal(value, 1, LoanTerms.maxAmount)),
                ),
                _input(
                  label: 'Annual interest (%)',
                  readOnly: widget.readOnlyRate,
                  initial: _editableNumber(
                      widget.initialTerms?.annualRate ?? widget.initialRate),
                  error: _annualRate == null ? 'Enter 0 to 100%' : null,
                  onChanged: (value) => _editTerms(() =>
                      _annualRate = _readDecimal(value, 0, LoanTerms.maxRate)),
                ),
                _input(
                  label: 'Tenure (months)',
                  initial: (widget.initialTerms?.months ?? widget.initialMonths)
                          ?.toString() ??
                      '',
                  error: _months == null ? 'Enter 1 to 480 months' : null,
                  decimal: false,
                  onChanged: (value) {
                    final parsed = int.tryParse(value.trim());
                    _editTerms(() => _months = parsed != null &&
                            parsed >= 1 &&
                            parsed <= LoanTerms.maxMonths
                        ? parsed
                        : null);
                  },
                ),
              ],
            ),
            if (terms != null) _results(context, terms),
            const SizedBox(height: 12),
            Text(
              [
                'Estimates assume a constant annual rate and exclude fees.',
                if (widget.estimationNote case final note?) note,
              ].join(' '),
              style:
                  const TextStyle(color: AppColors.textSecondary, fontSize: 12),
            ),
          ],
        ),
      ),
    );
  }

  Widget _results(BuildContext context, LoanTerms terms) {
    final repayment = LoanRepayment(terms);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 16),
        Wrap(
          spacing: 24,
          runSpacing: 10,
          children: [
            _figure(context, 'Estimated monthly EMI', repayment.emi),
            _figure(
                context, 'Estimated total interest', repayment.totalInterest),
            _figure(context, 'Total repayment',
                terms.amount + repayment.totalInterest),
          ],
        ),
        const SizedBox(height: 16),
        if (widget.showInstallmentBreakdown)
          LoanInstallmentChart(repayment: repayment)
        else
          _comparisonChart(terms),
        LoanTenureWarning(repayments: [(label: null, repayment: repayment)]),
      ],
    );
  }

  Widget _comparisonChart(LoanTerms terms) {
    final amount = terms.amount;
    final rate = terms.annualRate;
    final months = terms.months;
    final current = switch (_variable) {
      _LoanVariable.amount => amount,
      _LoanVariable.rate => rate,
      _LoanVariable.tenure => months.toDouble(),
    };
    final values = {
      for (final offset in [-2, -1, 0, 1, 2])
        switch (_variable) {
          _LoanVariable.amount =>
            (amount * (1 + offset * .2)).clamp(1.0, LoanTerms.maxAmount),
          _LoanVariable.rate => (rate + offset).clamp(0.0, LoanTerms.maxRate),
          _LoanVariable.tenure =>
            (months + offset * 12).clamp(1, LoanTerms.maxMonths),
        }
            .toDouble(),
    }.toList();
    final estimates = [
      for (final value in values)
        LoanRepayment(LoanTerms(
          amount: _variable == _LoanVariable.amount ? value : amount,
          annualRate: _variable == _LoanVariable.rate ? value : rate,
          months: _variable == _LoanVariable.tenure ? value.toInt() : months,
        )),
    ];
    final measurements = [
      for (final item in estimates)
        _metric == _LoanMetric.emi ? item.emi : item.totalInterest,
    ];
    final largest = measurements.reduce(math.max);
    final maxY = math.max(1.0, largest * 1.16);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Compare by'),
        Wrap(
          spacing: 6,
          children: [
            for (final variable in _LoanVariable.values)
              ChoiceChip(
                label: Text(variable.label),
                selected: variable == _variable,
                onSelected: (_) => setState(() => _variable = variable),
              ),
          ],
        ),
        Wrap(
          spacing: 6,
          children: [
            for (final metric in _LoanMetric.values)
              ChoiceChip(
                label: Text(metric.label),
                selected: metric == _metric,
                onSelected: (_) => setState(() => _metric = metric),
              ),
          ],
        ),
        const SizedBox(height: 8),
        Semantics(
          label: '${_metric.label} by ${_variable.label}. '
              '${[
            for (var i = 0; i < values.length; i++)
              '${_label(values[i])}, ${CurrencyFormatter.formatRupees(measurements[i])}',
          ].join('; ')}',
          child: SizedBox(
            height: 196,
            child: BarChart(
              BarChartData(
                maxY: maxY,
                minY: 0,
                borderData: FlBorderData(show: false),
                gridData: FlGridData(
                  drawVerticalLine: false,
                  horizontalInterval: maxY / 3,
                  getDrawingHorizontalLine: (_) =>
                      const FlLine(color: AppColors.gridLine, strokeWidth: 1),
                ),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(),
                  rightTitles: const AxisTitles(),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 51,
                      interval: maxY / 3,
                      getTitlesWidget: (value, _) {
                        if (largest == 0 && value > 0) {
                          return const SizedBox.shrink();
                        }
                        return Text(
                          CurrencyFormatter.formatCompact(value),
                          style: const TextStyle(fontSize: 10),
                        );
                      },
                    ),
                  ),
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 26,
                      getTitlesWidget: (index, meta) => SideTitleWidget(
                        axisSide: meta.axisSide,
                        space: 5,
                        child: Text(_label(values[index.toInt()]),
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: values[index.toInt()] == current
                                  ? FontWeight.w700
                                  : FontWeight.w400,
                            )),
                      ),
                    ),
                  ),
                ),
                barTouchData: BarTouchData(
                  touchTooltipData: BarTouchTooltipData(
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipItem: (group, groupIndex, rod, rodIndex) =>
                        BarTooltipItem(
                      '${_label(values[group.x])}\n'
                      '${CurrencyFormatter.formatRupees(rod.toY, showDecimals: true)}',
                      const TextStyle(color: Colors.white),
                    ),
                  ),
                ),
                barGroups: [
                  for (var i = 0; i < values.length; i++)
                    BarChartGroupData(x: i, barRods: [
                      BarChartRodData(
                        toY: measurements[i],
                        width: 20,
                        color: values[i] == current
                            ? AppColors.primary
                            : AppColors.primaryLight,
                        borderRadius: const BorderRadius.vertical(
                          top: Radius.circular(4),
                        ),
                      ),
                    ]),
                ],
              ),
              duration: Duration.zero,
            ),
          ),
        ),
      ],
    );
  }

  String _label(double value) => switch (_variable) {
        _LoanVariable.amount => CurrencyFormatter.formatCompact(value),
        _LoanVariable.rate =>
          '${value.toStringAsFixed(2).replaceFirst(RegExp(r"\.?0+$"), "")}%',
        _LoanVariable.tenure => '${value.toInt()} mo',
      };

  Widget _figure(BuildContext context, String label, double value) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: Theme.of(context).textTheme.bodySmall),
          Text(CurrencyFormatter.formatRupees(value, showDecimals: true),
              style: Theme.of(context).textTheme.titleMedium),
        ],
      );
}

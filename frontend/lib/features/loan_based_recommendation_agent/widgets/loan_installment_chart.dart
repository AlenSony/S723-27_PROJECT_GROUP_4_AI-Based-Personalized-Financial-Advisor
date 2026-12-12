import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_formatter.dart';
import '../models/loan_repayment.dart';

class LoanInstallmentChart extends StatelessWidget {
  const LoanInstallmentChart({super.key, required this.repayment});

  final LoanRepayment repayment;

  static const _principalColor = AppColors.primary;
  static const _interestColor = AppColors.accent;

  @override
  Widget build(BuildContext context) {
    final months = repayment.terms.months;
    final emi = repayment.emi;
    final principalSpots = <FlSpot>[];
    final interestSpots = <FlSpot>[];
    for (var month = 1; month <= months; month++) {
      final principal = repayment.principalInInstallment(month);
      principalSpots.add(FlSpot(month.toDouble(), principal));
      interestSpots.add(FlSpot(month.toDouble(), emi - principal));
    }

    final maxY = math.max(1.0, emi * 1.1);
    const axisStyle = TextStyle(fontSize: 10, color: AppColors.textSecondary);
    final titleStyle = Theme.of(context).textTheme.titleSmall;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Monthly payment breakdown', style: titleStyle),
        const SizedBox(height: 8),
        Wrap(
          spacing: 16,
          runSpacing: 6,
          children: [
            _legend('Principal repaid', _principalColor),
            _legend('Interest paid', _interestColor, dashed: true),
          ],
        ),
        const SizedBox(height: 12),
        Semantics(
          label: 'Principal and interest for $months monthly installments. '
              'First payment: ${_split(principalSpots.first.y, interestSpots.first.y)}. '
              'Final payment: ${_split(principalSpots.last.y, interestSpots.last.y)}.',
          child: SizedBox(
            height: 216,
            child: LineChart(
              LineChartData(
                minX: months == 1 ? 0 : 1,
                maxX: months == 1 ? 2 : months.toDouble(),
                minY: 0,
                maxY: maxY,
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
                      interval: maxY / 3,
                      reservedSize: 51,
                      getTitlesWidget: (value, _) => Text(
                        CurrencyFormatter.formatCompact(value),
                        style: axisStyle,
                      ),
                    ),
                  ),
                  bottomTitles: AxisTitles(
                    axisNameSize: 18,
                    axisNameWidget:
                        const Text('Installment number', style: axisStyle),
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 23,
                      interval: (months / 3).ceilToDouble(),
                      getTitlesWidget: (value, meta) {
                        if (value < 1 || value > months) {
                          return const SizedBox.shrink();
                        }
                        return SideTitleWidget(
                          axisSide: meta.axisSide,
                          space: 5,
                          child: Text('${value.toInt()}', style: axisStyle),
                        );
                      },
                    ),
                  ),
                ),
                lineTouchData: LineTouchData(
                  touchTooltipData: LineTouchTooltipData(
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipItems: (spots) => [
                      if (spots.isNotEmpty)
                        _tooltip(principalSpots, interestSpots, spots.first.x),
                      for (var i = 1; i < spots.length; i++) null,
                    ],
                  ),
                ),
                lineBarsData: [
                  _line(principalSpots, _principalColor),
                  _line(interestSpots, _interestColor, dashed: true),
                ],
              ),
              duration: Duration.zero,
            ),
          ),
        ),
      ],
    );
  }

  static LineChartBarData _line(List<FlSpot> spots, Color color,
          {bool dashed = false}) =>
      LineChartBarData(
        spots: spots,
        color: color,
        barWidth: 2.5,
        dashArray: dashed ? [5, 4] : null,
        dotData: FlDotData(show: spots.length == 1),
      );

  static LineTooltipItem _tooltip(
      List<FlSpot> principal, List<FlSpot> interest, double x) {
    final month = x.toInt();
    final principalPaid = principal[month - 1].y;
    final interestPaid = interest[month - 1].y;
    return LineTooltipItem(
      'Installment $month\n'
      'Principal ${_rupees(principalPaid)}\n'
      'Interest ${_rupees(interestPaid)}\n'
      'Total payment ${_rupees(principalPaid + interestPaid)}',
      const TextStyle(color: Colors.white, fontSize: 12),
      textAlign: TextAlign.start,
    );
  }

  static String _split(double principal, double interest) =>
      '${_rupees(principal)} principal and ${_rupees(interest)} interest';

  static String _rupees(double value) =>
      CurrencyFormatter.formatRupees(value, showDecimals: true);

  static Widget _legend(String label, Color color, {bool dashed = false}) =>
      Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          SizedBox(
            width: 18,
            height: 3,
            child: dashed
                ? Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      for (var i = 0; i < 2; i++)
                        SizedBox(width: 7, child: ColoredBox(color: color)),
                    ],
                  )
                : ColoredBox(color: color),
          ),
          const SizedBox(width: 7),
          Text(label, style: const TextStyle(color: AppColors.textSecondary)),
        ],
      );
}

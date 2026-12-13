import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_formatter.dart';
import '../models/loan_repayment.dart';

class LoanTenureComparison extends StatelessWidget {
  const LoanTenureComparison({super.key, required this.repayment});

  final LoanRepayment repayment;

  @override
  Widget build(BuildContext context) {
    final shorter = repayment.fiveYearsShorter;
    final theme = Theme.of(context).textTheme;
    final valueStyle = theme.bodySmall?.copyWith(
      fontFeatures: const [FontFeature.tabularFigures()],
    );

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        border: Border.all(color: AppColors.borderLight),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Tenure comparison', style: theme.titleMedium),
          const SizedBox(height: 6),
          if (shorter == null)
            const Text(
                'Enter a tenure over 60 months to compare it with a term five years shorter.')
          else ...[
            Text('Same loan amount and interest rate.', style: theme.bodySmall),
            const SizedBox(height: 8),
            Table(
              columnWidths: const {0: FlexColumnWidth(1.2)},
              defaultVerticalAlignment: TableCellVerticalAlignment.middle,
              border: const TableBorder(
                horizontalInside: BorderSide(color: AppColors.borderLight),
              ),
              children: [
                TableRow(
                  children: [
                    const SizedBox.shrink(),
                    _cell('Selected tenure\n${repayment.terms.months} months',
                        style: theme.labelMedium, numeric: true),
                    _cell('5 years shorter\n${shorter.terms.months} months',
                        style: theme.labelMedium, numeric: true),
                  ],
                ),
                for (final (label, selected, alternative) in [
                  ('Monthly EMI', repayment.emi, shorter.emi),
                  (
                    'Total interest',
                    repayment.totalInterest,
                    shorter.totalInterest
                  ),
                  (
                    'Balance after 10 years',
                    repayment.balanceAfterTenYears,
                    shorter.balanceAfterTenYears
                  ),
                ])
                  TableRow(
                    children: [
                      _cell(label, style: theme.bodySmall),
                      _cell(
                          CurrencyFormatter.formatRupees(selected,
                              showDecimals: true),
                          style: valueStyle,
                          numeric: true),
                      _cell(
                          CurrencyFormatter.formatRupees(alternative,
                              showDecimals: true),
                          style: valueStyle,
                          numeric: true),
                    ],
                  ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  static Widget _cell(String text, {TextStyle? style, bool numeric = false}) =>
      Padding(
        padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
        child: Text(text,
            style: style, textAlign: numeric ? TextAlign.end : TextAlign.start),
      );
}

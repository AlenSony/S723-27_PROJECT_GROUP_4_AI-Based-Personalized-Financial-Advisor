import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_formatter.dart';
import '../models/loan_assessment.dart';
import '../models/loan_repayment.dart';

class LoanTenureWarning extends StatelessWidget {
  const LoanTenureWarning({super.key, required this.repayments});

  factory LoanTenureWarning.forOffers({
    required double? amount,
    required int? months,
    required Iterable<({String label, double? rate})> offers,
  }) {
    return LoanTenureWarning(repayments: [
      for (final offer in offers)
        if (LoanTerms.fromJson({
          'loan_amount': amount,
          'annual_interest_rate': offer.rate,
          'tenure_months': months,
        })
            case final terms?)
          (label: offer.label, repayment: LoanRepayment(terms)),
    ]);
  }

  final List<({String? label, LoanRepayment repayment})> repayments;

  @override
  Widget build(BuildContext context) {
    final warnings = [
      for (final entry in repayments)
        if (entry.repayment.tenureRisk case final risk?)
          (
            label: entry.label,
            amount: entry.repayment.terms.amount,
            risk: risk
          ),
    ];
    if (warnings.isEmpty) return const SizedBox.shrink();

    final theme = Theme.of(context).textTheme;
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(top: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.warningSubtle,
        border: Border.all(color: AppColors.warning.withValues(alpha: 0.30)),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.warning_amber_rounded, color: AppColors.warning),
              const SizedBox(width: 8),
              Expanded(
                child: Text('Long-tenure interest warning',
                    style: theme.titleSmall),
              ),
            ],
          ),
          for (final warning in warnings) ...[
            const SizedBox(height: 8),
            if (warning.label case final label?)
              Text(label, style: theme.labelLarge),
            Text(
              'About ${_percent(warning.risk.firstInterestShare)} of the first EMI goes to interest. '
              'After 10 years, you would still owe '
              '${CurrencyFormatter.formatRupees(warning.risk.balanceAfterTenYears)} '
              '(${_percent(warning.risk.balanceAfterTenYears / warning.amount)} of the original principal).',
            ),
            const SizedBox(height: 4),
            Text(
              'At the same rate, this term costs an estimated '
              '${CurrencyFormatter.formatRupees(warning.risk.extraInterest)} '
              'more in interest than a term five years shorter.',
            ),
          ],
        ],
      ),
    );
  }

  static String _percent(double share) =>
      '${(share * 100).toStringAsFixed(1)}%';
}

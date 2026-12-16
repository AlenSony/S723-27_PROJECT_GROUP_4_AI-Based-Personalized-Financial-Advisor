import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../core/utils/currency_format.dart';
import '../../monthly_report/widgets/statement_months.dart' show monthLabel;
import '../models/loan_assessment.dart';

class CapacityCalculationDetails extends StatelessWidget {
  const CapacityCalculationDetails(this.calculation, {super.key});
  final CapacityCalculation calculation;

  @override
  Widget build(BuildContext context) {
    final c = calculation;
    String money(double? value) =>
        value == null ? 'Unavailable' : formatINR(value);
    final percent = (100 * c.targetFoir).toStringAsFixed(1);
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      title: const Text('How was this calculated?'),
      expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Text(
            'Monthly averages use the latest three usable complete statement months within the last six completed calendar months.'),
        if (c.months.isEmpty)
          const Text('No usable complete months.')
        else ...[
          const SizedBox(height: 8),
          const Text('Review transactions or correct a category'),
          Wrap(spacing: 8, children: [
            for (final month in c.months)
              ActionChip(
                  label: Text(monthLabel(month)),
                  avatar: const Icon(Icons.receipt_long, size: 16),
                  onPressed: () => context.push('/loan-statement/$month')),
          ]),
        ],
        const SizedBox(height: 12),
        Text('Detected monthly income · ${money(c.income)}'),
        const Text(
            'Salary and recurring income credits identified by a rule or confirmed by you.'),
        Text('Existing monthly EMIs · ${money(c.existingEmi)}'),
        Text(
            'Fixed obligations including EMIs and recurring transfer obligations · ${money(c.fixedObligations)}'),
        Text(
            'Essential expenses excluding EMIs · ${money(c.essentialExpense)}'),
        const SizedBox(height: 12),
        if (c.additionalCapacity != null)
          Text(
              'Additional EMI capacity = max(₹0, $percent% × ${money(c.income)} − ${money(c.fixedObligations)}) = ${money(c.additionalCapacity)}.')
        else
          const Text(
              'Additional EMI capacity needs sufficient income and statement evidence.'),
        const Text(
            'This limit uses income and fixed obligations. The affordability check also considers essential expenses.'),
        const SizedBox(height: 12),
        Text('All recorded credits · ${money(c.recordedCredits)}'),
        Text(
            'All recorded debits, including existing EMIs · ${money(c.recordedDebits)}'),
        Text(
            'Spending and other payments, excluding savings and own-account transfers · ${money(c.spendingDebits)}'),
        Text(
            'Transfers to your own accounts, including savings · ${money(c.ownTransferDebits)}'),
        Text(
            'Transfers received from your own accounts · ${money(c.ownTransferCredits)}'),
        const Text(
            'Own-account transfers are separate from spending. When both sides appear in the statements, they cancel in the cash balance.'),
      ],
    );
  }
}

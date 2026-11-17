import 'package:flutter/material.dart';

import '../../monthly_report/models/monthly_report_model.dart';
import '../../monthly_report/widgets/income_expenditure_chart.dart';

class CumulativeAnalysisView extends StatelessWidget {
  const CumulativeAnalysisView({
    super.key,
    required this.cumulativeMonthly,
  });

  final List<MonthlyIncomeExpense> cumulativeMonthly;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (cumulativeMonthly.isEmpty) {
      return const SizedBox.shrink();
    }

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Overall Financial Picture',
              style: textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            Text(
              'Combined trend from your deduplicated transaction history.',
              style: textTheme.bodySmall
                  ?.copyWith(color: colorScheme.onSurfaceVariant),
            ),
            const SizedBox(height: 16),

            // Reuse the existing chart
            IncomeExpenditureChart(
              data: cumulativeMonthly,
              selectedMonth: null,
              onMonthSelected: (_) {}, // No-op for now on cumulative view
            ),
          ],
        ),
      ),
    );
  }
}

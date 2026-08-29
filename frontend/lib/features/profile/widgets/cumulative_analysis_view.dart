import 'package:flutter/material.dart';

import '../../monthly_report/models/monthly_report_model.dart';
import '../../monthly_report/widgets/income_expenditure_chart.dart';

class CumulativeAnalysisView extends StatelessWidget {
  const CumulativeAnalysisView({
    super.key,
    required this.cumulativeMonthly,
    required this.overlappingMonthsCount,
  });

  final List<MonthlyIncomeExpense> cumulativeMonthly;
  final int overlappingMonthsCount;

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
              'Combined trend across all uploaded statements.',
              style: textTheme.bodySmall?.copyWith(color: colorScheme.onSurfaceVariant),
            ),
            const SizedBox(height: 16),
            
            if (overlappingMonthsCount > 0)
              Container(
                margin: const EdgeInsets.only(bottom: 16),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: colorScheme.errorContainer,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Row(
                  children: [
                    Icon(Icons.warning_amber_rounded, color: colorScheme.onErrorContainer, size: 20),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Warning: $overlappingMonthsCount months overlap with previous uploads. '
                        'Transactions may be double-counted since server-side deduplication is not yet available.',
                        style: textTheme.bodySmall?.copyWith(color: colorScheme.onErrorContainer),
                      ),
                    ),
                  ],
                ),
              ),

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

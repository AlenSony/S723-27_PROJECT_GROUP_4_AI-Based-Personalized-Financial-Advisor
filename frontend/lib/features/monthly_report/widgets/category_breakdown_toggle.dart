import 'package:flutter/material.dart';
import '../../../core/theme/category_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../models/monthly_report_model.dart';

class CategoryBreakdownToggle extends StatelessWidget {
  const CategoryBreakdownToggle({
    super.key,
    required this.monthData,
  });

  final MonthlyIncomeExpense monthData;

  @override
  Widget build(BuildContext context) {
    if (monthData.expenditureByCategory.isEmpty) {
      return const Padding(
        padding: EdgeInsets.all(16.0),
        child: Center(
          child: Text('No expenditure for this month.'),
        ),
      );
    }

    final entries = monthData.expenditureByCategory.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));

    final maxVal = entries.first.value;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 8.0),
          child: Text(
            'Expenditure Breakdown',
            style: Theme.of(context).textTheme.titleSmall,
          ),
        ),
        ...entries.map((e) {
          final color = CategoryColors.forCategory(e.key);
          final ratio = maxVal > 0 ? e.value / maxVal : 0.0;
          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 4.0),
            child: Row(
              children: [
                Expanded(
                  flex: 2,
                  child: Text(
                    e.key,
                    style: Theme.of(context).textTheme.bodySmall,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                Expanded(
                  flex: 3,
                  child: Row(
                    children: [
                      Expanded(
                        child: LayoutBuilder(
                          builder: (context, constraints) {
                            return Align(
                              alignment: Alignment.centerLeft,
                              child: Container(
                                height: 8,
                                width: constraints.maxWidth * ratio,
                                decoration: BoxDecoration(
                                  color: color,
                                  borderRadius: BorderRadius.circular(4),
                                ),
                              ),
                            );
                          },
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        formatINR(e.value),
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              fontWeight: FontWeight.bold,
                            ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          );
        }),
      ],
    );
  }
}

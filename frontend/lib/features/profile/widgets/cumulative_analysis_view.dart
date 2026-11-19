import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_format.dart';
import '../../financial_summary/widgets/cash_flow_overview.dart';
import '../../monthly_report/models/monthly_report_model.dart';
import '../../monthly_report/widgets/income_expenditure_chart.dart';
import '../../monthly_report/widgets/category_breakdown_toggle.dart';

class CumulativeAnalysisView extends StatefulWidget {
  const CumulativeAnalysisView({super.key, required this.cumulativeMonthly});

  final List<MonthlyIncomeExpense> cumulativeMonthly;

  @override
  State<CumulativeAnalysisView> createState() => _CumulativeAnalysisViewState();
}

class _CumulativeAnalysisViewState extends State<CumulativeAnalysisView> {
  String? _month;

  @override
  Widget build(BuildContext context) {
    final months = widget.cumulativeMonthly;
    if (months.isEmpty) return const SizedBox.shrink();
    final month = months.firstWhere((item) => item.month == _month,
        orElse: () => months.last);
    final date = DateTime.tryParse('${month.month}-01');
    final label = date == null ? month.month : DateFormat.yMMMM().format(date);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CashFlowOverview(
          caption:
              '$label · All statements${month.isPartialMonth ? ' · Partial month' : ''}',
          label: 'Net cash flow',
          value: formatINR(month.net),
          metrics: [
            (label: 'Income', value: formatINR(month.totalIncome)),
            (label: 'Expenses', value: formatINR(month.totalExpenditure)),
          ],
        ),
        const SizedBox(height: 20),
        Text('Select a month to compare cash flow',
            style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 12),
        IncomeExpenditureChart(
          data: months,
          selectedMonth: month.month,
          onMonthSelected: (value) => setState(() => _month = value),
        ),
        const SizedBox(height: 20),
        CategoryBreakdownToggle(monthData: month),
      ],
    );
  }
}

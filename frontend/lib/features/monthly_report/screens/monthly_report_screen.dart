import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/monthly_report_provider.dart';
import '../widgets/income_expenditure_chart.dart';
import '../widgets/category_breakdown_toggle.dart';

import '../models/monthly_report_model.dart';

class MonthlyReportScreen extends ConsumerStatefulWidget {
  final String? jobId;
  const MonthlyReportScreen({super.key, this.jobId});

  @override
  ConsumerState<MonthlyReportScreen> createState() => _MonthlyReportScreenState();
}

class _MonthlyReportScreenState extends ConsumerState<MonthlyReportScreen> {
  String? _selectedMonth;

  @override
  Widget build(BuildContext context) {
    if (widget.jobId != null) {
      final asyncReport = ref.watch(monthlyReportJobProvider(widget.jobId!));
      return asyncReport.when(
        data: (report) => _buildReport(context, report),
        loading: () => const Scaffold(
          body: Center(child: CircularProgressIndicator()),
        ),
        error: (err, stack) => Scaffold(
          appBar: AppBar(title: const Text('Monthly Pattern')),
          body: Center(child: Text('Failed to load report: $err')),
        ),
      );
    } else {
      final report = ref.watch(monthlyReportProvider);
      return _buildReport(context, report);
    }
  }

  Widget _buildReport(BuildContext context, MonthlyReport? report) {
    if (report == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Monthly Pattern')),
        body: const Center(
          child: Text('No monthly data available.'),
        ),
      );
    }

    final monthlyData = report.monthly;
    if (monthlyData.isEmpty) {
      return Scaffold(
        appBar: AppBar(title: const Text('Monthly Pattern')),
        body: const Center(
          child: Text('No monthly data available.'),
        ),
      );
    }

    // Default to latest month
    _selectedMonth ??= monthlyData.last.month;

    final selectedMonthData = monthlyData.firstWhere(
      (m) => m.month == _selectedMonth,
      orElse: () => monthlyData.last,
    );

    // Calculate header summary for complete months only
    final completeMonths = monthlyData.where((m) => !m.isPartialMonth).toList();
    double avgIncome = 0;
    double avgExpenditure = 0;
    String trend = "Neutral";
    
    if (completeMonths.isNotEmpty) {
      avgIncome = completeMonths.map((m) => m.totalIncome).reduce((a, b) => a + b) / completeMonths.length;
      avgExpenditure = completeMonths.map((m) => m.totalExpenditure).reduce((a, b) => a + b) / completeMonths.length;
      final net = avgIncome - avgExpenditure;
      if (net > 0) {
        trend = "Net Positive";
      } else if (net < 0) {
        trend = "Net Negative";
      }
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Monthly Pattern'),
      ),
      body: SingleChildScrollView(
        child: Padding(
          padding: const EdgeInsets.all(16.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Header Summary
              if (completeMonths.isNotEmpty)
                Card(
                  elevation: 0,
                  color: Theme.of(context).colorScheme.surfaceContainerHighest.withValues(alpha: 0.3),
                  child: Padding(
                    padding: const EdgeInsets.all(16.0),
                    child: Column(
                      children: [
                        Text(
                          'Overall Trend (Complete Months)',
                          style: Theme.of(context).textTheme.titleSmall,
                        ),
                        const SizedBox(height: 8),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceAround,
                          children: [
                            Column(
                              children: [
                                Text('Avg Income', style: Theme.of(context).textTheme.bodySmall),
                                Text('₹${avgIncome.toStringAsFixed(0)}', style: Theme.of(context).textTheme.titleMedium?.copyWith(color: const Color(0xFF27AE60))),
                              ],
                            ),
                            Column(
                              children: [
                                Text('Avg Spend', style: Theme.of(context).textTheme.bodySmall),
                                Text('₹${avgExpenditure.toStringAsFixed(0)}', style: Theme.of(context).textTheme.titleMedium?.copyWith(color: const Color(0xFFFF6B6B))),
                              ],
                            ),
                            Column(
                              children: [
                                Text('Trend', style: Theme.of(context).textTheme.bodySmall),
                                Text(
                                  trend, 
                                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                    color: trend == "Net Positive" ? const Color(0xFF27AE60) : const Color(0xFFFF6B6B),
                                  )
                                ),
                              ],
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              if (completeMonths.isEmpty)
                const Padding(
                  padding: EdgeInsets.all(8.0),
                  child: Text('Not enough complete months for trend analysis.', textAlign: TextAlign.center),
                ),
                
              const SizedBox(height: 24),

              // Chart
              Text(
                'Income vs Expenditure',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 16),
              IncomeExpenditureChart(
                data: monthlyData,
                selectedMonth: _selectedMonth,
                onMonthSelected: (month) {
                  setState(() {
                    _selectedMonth = month;
                  });
                },
              ),

              const SizedBox(height: 24),
              
              // Selected Month Details
              Card(
                elevation: 0,
                color: Theme.of(context).colorScheme.surfaceContainerHighest.withValues(alpha: 0.3),
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            'Month: ${selectedMonthData.month}',
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          if (selectedMonthData.isPartialMonth)
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                              decoration: BoxDecoration(
                                color: Theme.of(context).colorScheme.tertiary.withValues(alpha: 0.15),
                                borderRadius: BorderRadius.circular(4),
                              ),
                              child: Text(
                                'Partial',
                                style: TextStyle(
                                  color: Theme.of(context).colorScheme.tertiary,
                                  fontSize: 12,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            )
                        ],
                      ),
                      if (selectedMonthData.isPartialMonth) ...[
                        const SizedBox(height: 4),
                        Text(
                          'Totals are incomplete (statement started/ended mid-month).',
                          style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: Theme.of(context).colorScheme.tertiary,
                          ),
                        ),
                      ],
                      const SizedBox(height: 16),
                      Row(
                        children: [
                          Text('Net: ', style: Theme.of(context).textTheme.bodyLarge),
                          Icon(
                            selectedMonthData.net >= 0 ? Icons.arrow_upward : Icons.arrow_downward,
                            color: selectedMonthData.net >= 0 ? const Color(0xFF27AE60) : const Color(0xFFFF6B6B),
                            size: 16,
                          ),
                          Text(
                            '₹${selectedMonthData.net.abs().toStringAsFixed(2)}',
                            style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                  color: selectedMonthData.net >= 0 ? const Color(0xFF27AE60) : const Color(0xFFFF6B6B),
                                  fontWeight: FontWeight.bold,
                                ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),

              const SizedBox(height: 16),

              // Category Breakdown for selected month
              CategoryBreakdownToggle(monthData: selectedMonthData),
              
              const SizedBox(height: 24),
              
              // Recurring Income Sources
              if (report.recurringIncomeSources.isNotEmpty) ...[
                Text(
                  'Detected Recurring Income',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                ...report.recurringIncomeSources.entries.map((e) {
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 8.0),
                    child: Text(
                      '• We noticed a recurring payment averaging ₹${e.value.avgAmount.toStringAsFixed(0)} that looks like regular income.',
                      style: Theme.of(context).textTheme.bodyMedium,
                    ),
                  );
                }),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

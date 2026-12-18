import '../../../core/constants/app_colors.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/monthly_report_provider.dart';
import '../widgets/income_expenditure_chart.dart';
import '../widgets/category_breakdown_toggle.dart';
import '../widgets/statement_months.dart';

import '../../../core/utils/currency_format.dart';
import '../models/monthly_report_model.dart';

class MonthlyReportScreen extends ConsumerStatefulWidget {
  final String? jobId;
  const MonthlyReportScreen({super.key, this.jobId});

  @override
  ConsumerState<MonthlyReportScreen> createState() =>
      _MonthlyReportScreenState();
}

class _MonthlyReportScreenState extends ConsumerState<MonthlyReportScreen> {
  String? _selectedMonth;

  @override
  Widget build(BuildContext context) {
    if (widget.jobId != null) {
      final provider = monthlyReportJobProvider(widget.jobId!);
      final asyncReport = ref.watch(provider);
      return asyncReport.when(
        data: (result) => StatementMonths(result: result),
        loading: () => Scaffold(
          backgroundColor: AppColors.backgroundLight,
          body: const Center(child: CircularProgressIndicator()),
        ),
        error: (err, stack) => Scaffold(
          backgroundColor: AppColors.backgroundLight,
          appBar: AppBar(
            title: const Text('Monthly Pattern'),
            elevation: 0,
            backgroundColor: Colors.transparent,
          ),
          body: Center(
              child: Column(mainAxisSize: MainAxisSize.min, children: [
            const Text('Could not load this statement.'),
            TextButton(
                onPressed: () => ref.invalidate(provider),
                child: const Text('Retry')),
          ])),
        ),
      );
    } else {
      final report = ref.watch(monthlyReportProvider);
      return _buildReport(context, report);
    }
  }

  Widget _buildReport(BuildContext context, MonthlyReport? report) {
    final textTheme = Theme.of(context).textTheme;

    if (report == null) {
      return Scaffold(
        backgroundColor: AppColors.backgroundLight,
        appBar: AppBar(
          title: const Text('Monthly Pattern'),
          elevation: 0,
          backgroundColor: Colors.transparent,
        ),
        body: const Center(
          child: Text('No monthly data available.'),
        ),
      );
    }

    final monthlyData = report.monthly;
    if (monthlyData.isEmpty) {
      return Scaffold(
        backgroundColor: AppColors.backgroundLight,
        appBar: AppBar(
          title: const Text('Monthly Pattern'),
          elevation: 0,
          backgroundColor: Colors.transparent,
        ),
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
      backgroundColor: AppColors.backgroundLight, // Clean white theme background
      appBar: AppBar(
        title: Text(
          'Monthly Pattern',
          style: textTheme.headlineSmall?.copyWith(
            fontWeight: FontWeight.w800,
            letterSpacing: -0.5,
          ),
        ),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
      ),
      body: SingleChildScrollView(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 16.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // ── Header Summary ─────────────────────────────────────────────
              if (completeMonths.isNotEmpty)
                Container(
                  padding: const EdgeInsets.all(24),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(24),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: 0.03),
                        blurRadius: 20,
                        offset: const Offset(0, 8),
                      ),
                    ],
                    border: Border.all(color: AppColors.surfaceSubtle, width: 1.5),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Overall Trend (Complete Months)',
                        style: TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textSecondaryLight,
                        ),
                      ),
                      const SizedBox(height: 20),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          _buildStatColumn('Avg Income', formatINR(avgIncome), const Color(0xFF27AE60)),
                          _buildStatColumn('Avg Spend', formatINR(avgExpenditure), const Color(0xFFFF6B6B)),
                          _buildTrendColumn(trend),
                        ],
                      ),
                    ],
                  ),
                ),

              if (completeMonths.isEmpty)
                Container(
                  padding: const EdgeInsets.all(16.0),
                  decoration: BoxDecoration(
                    color: Colors.blue.shade50,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: Text(
                    'Not enough complete months for trend analysis.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.blue.shade900, fontWeight: FontWeight.w500),
                  ),
                ),
                
              const SizedBox(height: 32),

              // ── Chart ──────────────────────────────────────────────────────
              Text(
                'Income vs Expenditure',
                style: textTheme.titleLarge?.copyWith(
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.5,
                ),
              ),
              const SizedBox(height: 24),
              IncomeExpenditureChart(
                data: monthlyData,
                selectedMonth: _selectedMonth,
                onMonthSelected: (month) {
                  setState(() {
                    _selectedMonth = month;
                  });
                },
              ),

              const SizedBox(height: 32),
              
              // ── Selected Month Details ─────────────────────────────────────
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: AppColors.borderLight, width: 1.5),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Month: ${selectedMonthData.month}',
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.w700,
                            letterSpacing: -0.3,
                          ),
                        ),
                        if (selectedMonthData.isPartialMonth)
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(
                              color: Colors.amber.shade100,
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Text(
                              'Partial',
                              style: TextStyle(
                                color: Colors.amber.shade900,
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          )
                      ],
                    ),
                    if (selectedMonthData.cardRepayments > 0)
                      Text('Card repayments of ${formatINR(selectedMonthData.cardRepayments)} reduce your balance and are excluded from expenses.'),
                    if (selectedMonthData.isPartialMonth) ...[
                      const SizedBox(height: 8),
                      Text(
                        'Totals are incomplete (statement started/ended mid-month).',
                        style: TextStyle(
                          fontSize: 13,
                          color: AppColors.textSecondaryLight,
                          height: 1.4,
                        ),
                      ),
                    ],
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 16),
                      child: Divider(height: 1),
                    ),
                    Row(
                      children: [
                        Text('Net Balance: ', style: TextStyle(fontSize: 15, color: Colors.grey.shade700, fontWeight: FontWeight.w500)),
                        const Spacer(),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                          decoration: BoxDecoration(
                            color: selectedMonthData.net >= 0 
                                ? const Color(0xFF27AE60).withValues(alpha: 0.1) 
                                : const Color(0xFFFF6B6B).withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Row(
                            children: [
                              Icon(
                                selectedMonthData.net >= 0 ? Icons.arrow_upward_rounded : Icons.arrow_downward_rounded,
                                color: selectedMonthData.net >= 0 ? const Color(0xFF27AE60) : const Color(0xFFFF6B6B),
                                size: 16,
                              ),
                              const SizedBox(width: 4),
                              Text(
                                formatINR(selectedMonthData.net.abs()),
                                style: TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w800,
                                  fontFeatures: const [FontFeature.tabularFigures()],
                                  color: selectedMonthData.net >= 0 ? const Color(0xFF27AE60) : const Color(0xFFFF6B6B),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),

              const SizedBox(height: 24),

              // Category Breakdown for selected month
              CategoryBreakdownToggle(monthData: selectedMonthData),
              
              const SizedBox(height: 32),
              
              // ── Recurring Income Sources ───────────────────────────────────
              if (report.recurringIncomeSources.isNotEmpty) ...[
                Text(
                  'Detected Recurring Income',
                  style: textTheme.titleLarge?.copyWith(
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.5,
                  ),
                ),
                const SizedBox(height: 16),
                ...report.recurringIncomeSources.entries.map((e) {
                  return Container(
                    margin: const EdgeInsets.only(bottom: 12),
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: AppColors.surfaceSubtle, width: 1.5),
                    ),
                    child: Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: const Color(0xFF27AE60).withValues(alpha: 0.1),
                            shape: BoxShape.circle,
                          ),
                          child: const Icon(Icons.autorenew_rounded, color: Color(0xFF27AE60), size: 20),
                        ),
                        const SizedBox(width: 16),
                        Expanded(
                          child: Text(
                            'We noticed a recurring payment averaging ${formatINR(e.value.avgAmount)} that looks like regular income.',
                            style: TextStyle(
                              fontSize: 14,
                              color: Colors.grey.shade700,
                              height: 1.4,
                            ),
                          ),
                        ),
                      ],
                    ),
                  );
                }),
                const SizedBox(height: 40),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStatColumn(String label, String value, Color color) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label, 
          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: AppColors.textMuted),
        ),
        const SizedBox(height: 6),
        Text(
          value, 
          style: TextStyle(
            fontSize: 20, 
            fontWeight: FontWeight.w800, 
            color: color,
            fontFeatures: const [FontFeature.tabularFigures()],
          ),
        ),
      ],
    );
  }

  Widget _buildTrendColumn(String trend) {
    final isPositive = trend == "Net Positive";
    final color = isPositive ? const Color(0xFF27AE60) : const Color(0xFFFF6B6B);
    
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Trend', 
          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: AppColors.textMuted),
        ),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.1),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Text(
            trend, 
            style: TextStyle(
              fontSize: 13, 
              fontWeight: FontWeight.w700, 
              color: color,
            ),
          ),
        ),
      ],
    );
  }
}

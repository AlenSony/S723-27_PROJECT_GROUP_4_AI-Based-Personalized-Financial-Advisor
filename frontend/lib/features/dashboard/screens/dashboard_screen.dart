import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_formatter.dart';
import '../../monthly_report/models/monthly_report_model.dart';
import '../../profile/screens/transaction_review_screen.dart';
import '../providers/dashboard_provider.dart';
import '../widgets/dashboard_panel.dart';
import '../widgets/dashboard_cashflow_chart.dart';
import '../widgets/expenses_pie_chart.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final report = ref.watch(cumulativeReportProvider);
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
          child: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(cumulativeReportProvider);
          await ref.read(cumulativeReportProvider.future);
        },
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(
              MediaQuery.sizeOf(context).width < 600 ? 20 : 36,
              28,
              MediaQuery.sizeOf(context).width < 600 ? 20 : 36,
              100),
          children: [
            Center(
                child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 1200),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Wrap(
                        alignment: WrapAlignment.spaceBetween,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        spacing: 24,
                        runSpacing: 20,
                        children: [
                          Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text('YOUR FINANCIAL PICTURE',
                                    style: theme.textTheme.labelSmall?.copyWith(
                                        letterSpacing: 1.8,
                                        color: theme.colorScheme.primary,
                                        fontWeight: FontWeight.w600)),
                                const SizedBox(height: 10),
                                Text('Cumulative overview',
                                    style: theme.textTheme.headlineLarge
                                        ?.copyWith(
                                            fontSize: 30,
                                            fontWeight: FontWeight.w600,
                                            letterSpacing: -1)),
                                const SizedBox(height: 8),
                                Text(
                                    'A little clarity for your everyday decisions.',
                                    style: theme.textTheme.bodyMedium),
                              ]),
                          OutlinedButton.icon(
                            onPressed: () => context.pushNamed('taxAnalysis'),
                            icon: const Icon(Icons.receipt_long_outlined, size: 18),
                            label: const Text('Tax analysis'),
                          ),
                          OutlinedButton.icon(
                            onPressed: () => context.go('/profile'),
                            icon: const Icon(Icons.add_rounded, size: 18),
                            label: const Text('Add statement'),
                            style: OutlinedButton.styleFrom(
                                minimumSize: const Size(48, 48),
                                backgroundColor: theme.colorScheme.surface,
                                shape: const StadiumBorder()),
                          ),
                        ]),
                    const SizedBox(height: 32),
                    report.when(
                      loading: () => const DashboardPanel(
                          child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                            Text('Preparing your financial overview…'),
                            SizedBox(height: 20),
                            LinearProgressIndicator()
                          ])),
                      error: (_, __) => DashboardPanel(
                          child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                            const Icon(Icons.cloud_off_outlined),
                            const SizedBox(height: 16),
                            Text('Your overview is temporarily unavailable',
                                style: theme.textTheme.titleLarge),
                            const SizedBox(height: 8),
                            const Text(
                                'Could not load your cumulative totals.'),
                            const SizedBox(height: 16),
                            TextButton.icon(
                                onPressed: () =>
                                    ref.invalidate(cumulativeReportProvider),
                                icon: const Icon(Icons.refresh_rounded),
                                label: const Text('Retry')),
                          ])),
                      data: (data) => _CumulativeOverview(report: data),
                    ),
                  ]),
            ))
          ],
        ),
      )),
    );
  }
}

class _CumulativeOverview extends StatefulWidget {
  const _CumulativeOverview({required this.report});
  final MonthlyReport report;

  @override
  State<_CumulativeOverview> createState() => _CumulativeOverviewState();
}

class _CumulativeOverviewState extends State<_CumulativeOverview> {
  String? _selectedMonth;

  @override
  Widget build(BuildContext context) {
    final report = widget.report;
    final theme = Theme.of(context);
    final months = [...report.monthly]
      ..sort((a, b) => a.month.compareTo(b.month));
    if (months.isEmpty) {
      return DashboardPanel(
          child:
              Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(Icons.account_balance_wallet_outlined,
            color: theme.colorScheme.primary, size: 36),
        const SizedBox(height: 24),
        Text('Your financial overview starts here',
            style: theme.textTheme.headlineSmall),
        const SizedBox(height: 12),
        const Text(
            'Upload a bank statement to see income and spending across all your statements.'),
        const SizedBox(height: 24),
        FilledButton.icon(
            onPressed: () => context.go('/profile'),
            icon: const Icon(Icons.upload_file_outlined),
            label: const Text('Upload a statement')),
        const SizedBox(height: 32),
        _ReviewCount(count: report.transactionsNeedingReview),
      ]));
    }
    final income = months.fold(0.0, (sum, m) => sum + m.totalIncome);
    final spending = months.fold(0.0, (sum, m) => sum + m.totalExpenditure);
    final categories = <String, double>{};
    for (final month in months) {
      for (final category in month.expenditureByCategory.entries) {
        categories.update(category.key, (amount) => amount + category.value,
            ifAbsent: () => category.value);
      }
    }
    String label(String month) {
      final date = DateTime.tryParse('$month-01');
      return date == null ? month : DateFormat('MMM yyyy').format(date);
    }

    // Determine data for the Expenses pie chart and header based on selection
    MonthlyIncomeExpense? selectedMonthData;
    if (_selectedMonth != null) {
      final matches = months.where((m) => m.month == _selectedMonth);
      if (matches.isNotEmpty) {
        selectedMonthData = matches.first;
      }
    }

    final activeSpending = selectedMonthData != null
        ? selectedMonthData.totalExpenditure
        : spending;
    final activeCategories = selectedMonthData != null
        ? selectedMonthData.expenditureByCategory
        : categories;

    final period = months.length == 1
        ? label(months.first.month)
        : '${label(months.first.month)} to ${label(months.last.month)}';
    final trend = DashboardPanel(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('Money in. Money out.',
          style: theme.textTheme.titleLarge
              ?.copyWith(fontSize: 20, letterSpacing: -0.4)),
      const SizedBox(height: 6),
      Text('See how income and spending move together.',
          style: theme.textTheme.bodyMedium),
      const SizedBox(height: 24),
      DashboardCashflowChart(
        months: months,
        selectedMonth: _selectedMonth,
        onMonthSelected: (month) {
          setState(() {
            _selectedMonth = month;
          });
        },
      ),
    ]));
    final breakdown = DashboardPanel(
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Wrap(
        alignment: WrapAlignment.spaceBetween,
        crossAxisAlignment: WrapCrossAlignment.center,
        spacing: 16,
        runSpacing: 8,
        children: [
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Expenses',
                  style: theme.textTheme.titleLarge?.copyWith(
                      fontSize: 22,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -0.4)),
              if (_selectedMonth != null) ...[
                const SizedBox(height: 2),
                Text(
                  label(_selectedMonth!),
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.primary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ],
          ),
          Text(CurrencyFormatter.formatRupees(activeSpending),
              style: theme.textTheme.titleLarge?.copyWith(
                  fontSize: 22,
                  fontWeight: FontWeight.w700,
                  letterSpacing: -0.6,
                  fontFeatures: const [FontFeature.tabularFigures()])),
        ],
      ),
      const SizedBox(height: 14),
      _MonthSelectorRow(
        months: months,
        selectedMonth: _selectedMonth,
        onMonthSelected: (month) {
          setState(() {
            _selectedMonth = month;
          });
        },
      ),
      const SizedBox(height: 20),
      ExpensesPieChart(categories: activeCategories, total: activeSpending),
      const SizedBox(height: 16),
      Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
              onPressed: () => context.go('/profile'),
              icon: const Icon(Icons.arrow_forward_rounded, size: 16),
              label: const Text('Explore transactions'))),
    ]));
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      LayoutBuilder(builder: (context, constraints) {
        final cards = [
          _TotalCard(
              label: 'Net cash flow',
              amount: income - spending,
              icon: Icons.account_balance_wallet_outlined,
              note: 'Income minus spending',
              emphasize: true),
          _TotalCard(
              label: 'Total income',
              amount: income,
              icon: Icons.south_west_rounded,
              note: 'Across all your statements'),
          _TotalCard(
              label: 'Total spending',
              amount: spending,
              icon: Icons.north_east_rounded,
              note: 'Across all your statements'),
        ];
        final wide = constraints.maxWidth >= 760 &&
            MediaQuery.textScalerOf(context).scale(14) < 22;
        return Wrap(spacing: 20, runSpacing: 16, children: [
          for (final card in cards)
            SizedBox(
                width: wide
                    ? (constraints.maxWidth - 40) / 3
                    : constraints.maxWidth,
                child: card)
        ]);
      }),
      const SizedBox(height: 28),
      LayoutBuilder(builder: (context, constraints) {
        if (constraints.maxWidth < 960 ||
            MediaQuery.textScalerOf(context).scale(14) > 22) {
          return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [trend, const SizedBox(height: 20), breakdown]);
        }
        return Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(flex: 6, child: trend),
          const SizedBox(width: 20),
          Expanded(flex: 5, child: breakdown)
        ]);
      }),
      const SizedBox(height: 28),
      DashboardPanel(
          padding: const EdgeInsets.all(24),
          child: LayoutBuilder(builder: (context, constraints) {
            final coverage =
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Statement coverage', style: theme.textTheme.titleMedium),
              const SizedBox(height: 10),
              Text(
                  '$period · ${months.length} ${months.length == 1 ? 'month' : 'months'} of statement data',
                  style: theme.textTheme.bodyMedium),
              if (months.any((m) => m.isPartialMonth)) ...[
                const SizedBox(height: 8),
                Text(
                    'Includes partial months. Totals reflect the dates covered by your statements.',
                    style: theme.textTheme.bodySmall),
              ],
            ]);
            final review =
                _ReviewCount(count: report.transactionsNeedingReview);
            if (constraints.maxWidth < 700) {
              return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    coverage,
                    const SizedBox(height: 24),
                    const Divider(),
                    const SizedBox(height: 24),
                    review
                  ]);
            }
            return Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Expanded(flex: 6, child: coverage),
              const SizedBox(width: 40),
              Expanded(flex: 4, child: review)
            ]);
          })),
    ]);
  }
}

class _ReviewCount extends StatelessWidget {
  const _ReviewCount({required this.count});
  final int count;

  @override
  Widget build(BuildContext context) =>
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Transactions needing review',
            style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 10),
        Text(
            count == 0
                ? 'No transactions need review.'
                : '$count ${count == 1 ? 'transaction needs' : 'transactions need'} review',
            style: Theme.of(context).textTheme.bodyMedium),
        if (count > 0) ...[
          const SizedBox(height: 8),
          TextButton.icon(
              icon: const Icon(Icons.fact_check_outlined, size: 18),
              label: const Text('Review transactions'),
              onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(
                      builder: (_) => const TransactionReviewScreen()))),
        ],
      ]);
}

class _TotalCard extends StatelessWidget {
  const _TotalCard(
      {required this.label,
      required this.amount,
      required this.icon,
      required this.note,
      this.emphasize = false});
  final String label;
  final double amount;
  final IconData icon;
  final String note;
  final bool emphasize;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return DashboardPanel(
        tint: emphasize,
        padding: const EdgeInsets.all(24),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(
                child: Text(label,
                    style: theme.textTheme.titleSmall
                        ?.copyWith(color: theme.colorScheme.onSurfaceVariant))),
            const SizedBox(width: 12),
            Icon(icon, color: theme.colorScheme.primary, size: 22)
          ]),
          const SizedBox(height: 26),
          Text(CurrencyFormatter.formatRupees(amount),
              style: theme.textTheme.headlineLarge?.copyWith(
                  fontSize: 32,
                  fontWeight: FontWeight.w600,
                  letterSpacing: -1.1,
                  fontFeatures: const [FontFeature.tabularFigures()])),
          const SizedBox(height: 10),
          Text(note, style: theme.textTheme.bodySmall),
        ]));
  }
}

class _MonthSelectorRow extends StatelessWidget {
  const _MonthSelectorRow({
    required this.months,
    required this.selectedMonth,
    required this.onMonthSelected,
  });

  final List<MonthlyIncomeExpense> months;
  final String? selectedMonth;
  final ValueChanged<String?> onMonthSelected;

  static String _shortMonth(String monthStr, bool multiYear) {
    final date = DateTime.tryParse('$monthStr-01');
    if (date == null) return monthStr;
    return multiYear
        ? DateFormat('MMM yy').format(date)
        : DateFormat('MMM').format(date);
  }

  @override
  Widget build(BuildContext context) {
    final years = months.map((m) => m.month.split('-').first).toSet();
    final multiYear = years.length > 1;

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      physics: const BouncingScrollPhysics(),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _MonthPill(
            label: 'All',
            isSelected: selectedMonth == null,
            onTap: () => onMonthSelected(null),
          ),
          for (final m in months) ...[
            const SizedBox(width: 8),
            _MonthPill(
              label: _shortMonth(m.month, multiYear),
              isSelected: selectedMonth == m.month,
              onTap: () {
                onMonthSelected(selectedMonth == m.month ? null : m.month);
              },
            ),
          ],
        ],
      ),
    );
  }
}

class _MonthPill extends StatelessWidget {
  const _MonthPill({
    required this.label,
    required this.isSelected,
    required this.onTap,
  });

  final String label;
  final bool isSelected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        decoration: BoxDecoration(
          color: isSelected
              ? colors.primary.withValues(alpha: 0.1)
              : Colors.transparent,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: isSelected
                ? colors.primary
                : colors.outline.withValues(alpha: 0.28),
            width: isSelected ? 1.5 : 1.0,
          ),
        ),
        child: Text(
          label,
          style: theme.textTheme.labelMedium?.copyWith(
            fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
            color: isSelected ? colors.primary : colors.onSurfaceVariant,
            fontSize: 13,
          ),
        ),
      ),
    );
  }
}

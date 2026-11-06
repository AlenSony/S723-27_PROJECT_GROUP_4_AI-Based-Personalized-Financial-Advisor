import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/dashboard_theme_tokens.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../../core/widgets/dashboard/delta_chip.dart';
import '../../../core/widgets/dashboard/metric_card.dart';
import '../../../core/widgets/dashboard/month_picker_chip.dart';
import '../../../core/widgets/dashboard/section_header.dart';
import '../../../core/widgets/dashboard/widget_shell.dart';
import '../../../data/models/market_analysis.dart';
import '../../../data/models/recommendations.dart';
import '../../investments/providers/market_analysis_provider.dart';
import '../../loan_based_recommendation_agent/models/loan_assessment.dart';
import '../../loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import '../../risk_profile/models/risk_profile.dart';
import '../../risk_profile/providers/risk_profile_provider.dart';
import '../models/dashboard_models.dart';
import '../providers/dashboard_provider.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final tokens = DashboardThemeTokens.of(context);
    final selectedMonth = ref.watch(dashboardMonthProvider);
    final summaryAsync = ref.watch(dashboardSummaryProvider);
    final marketOverviewAsync = ref.watch(marketOverviewProvider);
    final recommendationsAsync = ref.watch(recommendationsProvider);
    final riskProfileAsync = ref.watch(riskProfileProvider);
    final loanCapacityAsync = ref.watch(loanCapacityProvider);

    return Scaffold(
      backgroundColor: tokens.background,
      body: SafeArea(
        child: RefreshIndicator(
          color: tokens.ink,
          backgroundColor: tokens.surfaceElevated,
          onRefresh: () async {
            ref.invalidate(dashboardSummaryProvider);
            ref.invalidate(marketOverviewProvider);
            ref.invalidate(recommendationsProvider);
            ref.read(riskProfileProvider.notifier).loadProfile();
            ref.invalidate(loanCapacityProvider);
          },
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              // Top App Bar / Header
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(20, 16, 20, 8),
                sliver: SliverToBoxAdapter(
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Financial Overview',
                            style: tokens.headlineLarge,
                          ),
                          const SizedBox(height: 2),
                          Text(
                            'Where you stand & what to do next',
                            style: tokens.bodySmall,
                          ),
                        ],
                      ),
                      MonthPickerChip(
                        selectedMonth: selectedMonth,
                        onMonthChanged: (newMonth) {
                          ref.read(dashboardMonthProvider.notifier).state = newMonth;
                        },
                      ),
                    ],
                  ),
                ),
              ),

              // Quick Action Bar (e.g. Cashflow Map Link)
              SliverPadding(
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
                sliver: SliverToBoxAdapter(
                  child: InkWell(
                    onTap: () => context.push('/cashflow'),
                    borderRadius: BorderRadius.circular(tokens.cardRadius),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                      decoration: BoxDecoration(
                        color: tokens.surfaceElevated,
                        borderRadius: BorderRadius.circular(tokens.cardRadius),
                        border: Border.all(color: tokens.border, width: 1),
                      ),
                      child: Row(
                        children: [
                          Container(
                            padding: const EdgeInsets.all(8),
                            decoration: BoxDecoration(
                              color: tokens.accentYellow,
                              shape: BoxShape.circle,
                            ),
                            child: Icon(Icons.account_tree_rounded, size: 18, color: tokens.ink),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'Explore Interactive Cash Flow Map',
                                  style: tokens.titleSmall,
                                ),
                                Text(
                                  'See full Sankey inflow and outflow paths',
                                  style: tokens.bodySmall,
                                ),
                              ],
                            ),
                          ),
                          Icon(Icons.arrow_forward_ios_rounded, size: 14, color: tokens.inkSecondary),
                        ],
                      ),
                    ),
                  ),
                ),
              ),

              // Main Body Content
              SliverPadding(
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                sliver: summaryAsync.when(
                  data: (data) => _buildDashboardWidgets(
                    context,
                    tokens,
                    data,
                    marketOverviewAsync,
                    recommendationsAsync,
                    riskProfileAsync,
                    loanCapacityAsync,
                  ),
                  loading: () => SliverToBoxAdapter(
                    child: Column(
                      children: List.generate(
                        4,
                        (index) => Padding(
                          padding: const EdgeInsets.only(bottom: 16.0),
                          child: WidgetShell(
                            status: WidgetStatus.loading,
                            child: const SizedBox.shrink(),
                          ),
                        ),
                      ),
                    ),
                  ),
                  error: (err, _) => SliverToBoxAdapter(
                    child: WidgetShell(
                      status: WidgetStatus.error,
                      errorMessage: 'Failed to load dashboard: $err',
                      onRetry: () => ref.invalidate(dashboardSummaryProvider),
                      child: const SizedBox.shrink(),
                    ),
                  ),
                ),
              ),
              const SliverToBoxAdapter(child: SizedBox(height: 32)),
            ],
          ),
        ),
      ),
    );
  }

  SliverList _buildDashboardWidgets(
    BuildContext context,
    DashboardThemeTokens tokens,
    DashboardSummaryData data,
    AsyncValue<MarketOverview> marketOverviewAsync,
    AsyncValue<PersonalizedRecommendationResponse> recommendationsAsync,
    AsyncValue<RiskProfileMeResponse?> riskProfileAsync,
    AsyncValue<LoanCapacityResponse?> loanCapacityAsync,
  ) {
    return SliverList(
      delegate: SliverChildListDelegate([
        // ── 1. Monthly Snapshot (Where Do I Stand) ──────────────────────────
        _buildMonthlySnapshot(context, tokens, data.snapshot),
        const SizedBox(height: 16),

        // ── 2. Safe to Spend ────────────────────────────────────────────────
        _buildSafeToSpend(context, tokens, data.safeToSpend),
        const SizedBox(height: 16),

        // ── 3. Emergency Fund & Runway ──────────────────────────────────────
        _buildEmergencyFund(context, tokens, data.emergencyFund),
        const SizedBox(height: 24),

        // ── 4. Category vs 3-Month Average (What Changed) ───────────────────
        const SectionHeader(
          title: 'Category Spending',
          subtitle: 'Monthly spend compared to your 3-month trailing average',
        ),
        _buildCategoryVsAverage(context, tokens, data.categoryVsAverage),
        const SizedBox(height: 24),

        // ── 5. Alerts Feed (Top 5 Anomalies) ────────────────────────────────
        const SectionHeader(
          title: 'Priority Alerts',
          subtitle: 'Recent spending spikes and unusual transactions',
        ),
        _buildAlertsFeed(context, tokens, data.alerts),
        const SizedBox(height: 24),

        // ── 6. 6-Month Income vs Expense Trend ──────────────────────────────
        const SectionHeader(
          title: '6-Month Financial Trend',
          subtitle: 'Income vs expense trajectory over time',
        ),
        _buildTrendChart(context, tokens, data.trend),
        const SizedBox(height: 24),

        // ── 7. Top 3 Savings Opportunities (What Should I Do Next) ──────────
        const SectionHeader(
          title: 'Top Savings Opportunities',
          subtitle: 'Actionable recommendations with proven savings potential',
        ),
        _buildSavingsOpportunities(context, tokens, data.savings),
        const SizedBox(height: 24),

        // ── 8. Debt Load & EMI Burden ───────────────────────────────────────
        const SectionHeader(
          title: 'Debt & Obligation Load',
          subtitle: 'Monthly EMI commitments against income',
        ),
        _buildDebtLoad(context, tokens, data.debtLoad),
        const SizedBox(height: 24),

        // ── 9. Risk Summary (Capacity-Only) ─────────────────────────────────
        const SectionHeader(
          title: 'Financial Risk Capacity',
          subtitle: 'Objective capacity to bear financial variance',
        ),
        _buildRiskSummary(context, tokens, data.riskSummary),
        const SizedBox(height: 24),

        // ── 10. Upcoming Recurring Payments (Next 14 Days) ──────────────────
        const SectionHeader(
          title: 'Upcoming Payments',
          subtitle: 'Expected subscription and bill renewals in the next 14 days',
        ),
        _buildUpcomingPayments(context, tokens, data.upcomingPayments),
        const SizedBox(height: 24),

        // ── 11. Market Strategy & Investment Discovery ─────────────────────
        SectionHeader(
          title: 'Market Strategy & Discovery',
          subtitle: 'Regime insights, investable surplus, and equity screening',
          action: InkWell(
            onTap: () => context.push('/analysis'),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  'Discovery',
                  style: tokens.labelPill.copyWith(color: tokens.ink),
                ),
                const SizedBox(width: 2),
                Icon(Icons.arrow_forward_ios_rounded, size: 12, color: tokens.ink),
              ],
            ),
          ),
        ),
        _buildMarketStrategy(context, tokens, marketOverviewAsync, recommendationsAsync),
        const SizedBox(height: 24),

        // ── 12. Personalized Profile & Borrowing Limits ────────────────────
        const SectionHeader(
          title: 'Personalized Profile & Loan Limits',
          subtitle: 'Questionnaire-based risk tolerance and safe borrowing ceiling',
        ),
        _buildAssessmentsRow(context, tokens, riskProfileAsync, loanCapacityAsync),
      ]),
    );
  }

  // ── 1. Monthly Snapshot Widget ─────────────────────────────────────────────
  Widget _buildMonthlySnapshot(
    BuildContext context,
    DashboardThemeTokens tokens,
    MonthlySnapshotData snapshot,
  ) {
    if (snapshot.status == 'insufficient_data') {
      return WidgetShell(
        title: 'Monthly Summary',
        status: WidgetStatus.insufficientData,
        insufficientDataMessage: snapshot.basis,
        child: const SizedBox.shrink(),
      );
    }

    final isSavingsPositive = snapshot.netSavings >= 0;

    return Container(
      decoration: BoxDecoration(
        color: tokens.surfaceElevated,
        borderRadius: BorderRadius.circular(tokens.cardRadius),
        border: Border.all(color: tokens.border, width: 1),
      ),
      padding: EdgeInsets.all(tokens.spacing20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                'Net Savings',
                style: tokens.titleSmall.copyWith(color: tokens.inkSecondary),
              ),
              if (snapshot.savingsRate > 0)
                DeltaChip(
                  label: '${snapshot.savingsRate.toStringAsFixed(0)}% Savings Rate',
                  sentiment: DeltaSentiment.positive,
                  showIcon: false,
                ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            CurrencyFormatter.formatRupees(snapshot.netSavings.abs()),
            style: tokens.headlineHero.copyWith(
              color: isSavingsPositive ? tokens.ink : tokens.negative,
            ),
          ),
          const SizedBox(height: 16),
          const Divider(height: 1),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Total Income', style: tokens.bodySmall),
                    const SizedBox(height: 4),
                    Text(
                      CurrencyFormatter.formatRupees(snapshot.totalIncome),
                      style: tokens.numberMedium,
                    ),
                    if (snapshot.incomeDeltaPct != null) ...[
                      const SizedBox(height: 4),
                      DeltaChip.fromValue(
                        delta: snapshot.incomeDeltaPct!,
                        suffix: 'vs last mo',
                        isPositiveGood: true,
                      ),
                    ],
                  ],
                ),
              ),
              Container(width: 1, height: 48, color: tokens.border),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Total Expenses', style: tokens.bodySmall),
                    const SizedBox(height: 4),
                    Text(
                      CurrencyFormatter.formatRupees(snapshot.totalExpense),
                      style: tokens.numberMedium,
                    ),
                    if (snapshot.expenseDeltaPct != null) ...[
                      const SizedBox(height: 4),
                      DeltaChip.fromValue(
                        delta: snapshot.expenseDeltaPct!,
                        suffix: 'vs last mo',
                        isPositiveGood: false,
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ── 2. Safe to Spend Widget ────────────────────────────────────────────────
  Widget _buildSafeToSpend(
    BuildContext context,
    DashboardThemeTokens tokens,
    SafeToSpendData safe,
  ) {
    if (safe.status == 'insufficient_data') {
      return WidgetShell(
        title: 'Safe to Spend',
        status: WidgetStatus.insufficientData,
        insufficientDataMessage: safe.basis,
        child: const SizedBox.shrink(),
      );
    }

    return MetricCard(
      label: 'Safe to Spend This Month',
      value: CurrencyFormatter.formatRupees(safe.safeToSpendAmount),
      icon: Icons.shield_outlined,
      backgroundColor: tokens.surfaceElevated,
      caption:
          '₹${safe.dailyRate.toStringAsFixed(0)} / day recommended across ${safe.daysRemaining} days remaining (${safe.bufferPercentage.toStringAsFixed(0)}% cushion reserved).',
      trailing: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(
          color: tokens.positiveSubtle,
          borderRadius: BorderRadius.circular(tokens.pillRadius),
        ),
        child: Text(
          'Protected',
          style: tokens.labelPill.copyWith(color: tokens.positive),
        ),
      ),
    );
  }

  // ── 3. Emergency Fund & Runway Widget ──────────────────────────────────────
  Widget _buildEmergencyFund(
    BuildContext context,
    DashboardThemeTokens tokens,
    EmergencyFundData emergency,
  ) {
    if (emergency.status == 'insufficient_data') {
      return WidgetShell(
        title: 'Emergency Cushion',
        status: WidgetStatus.insufficientData,
        insufficientDataMessage: emergency.basis,
        child: const SizedBox.shrink(),
      );
    }

    final runwayText = emergency.runwayMonths != null
        ? '${emergency.runwayMonths!.toStringAsFixed(1)} mo'
        : 'Stable';

    final DeltaSentiment sentiment;
    if (emergency.healthStatus == 'healthy') {
      sentiment = DeltaSentiment.positive;
    } else if (emergency.healthStatus == 'critical') {
      sentiment = DeltaSentiment.negative;
    } else {
      sentiment = DeltaSentiment.neutral;
    }

    return MetricCard(
      isHero: true,
      label: 'Emergency Reserve Runway',
      value: runwayText,
      icon: Icons.umbrella_rounded,
      backgroundColor: tokens.accentYellow,
      delta: DeltaChip(
        label: emergency.healthStatus.toUpperCase(),
        sentiment: sentiment,
        showIcon: false,
      ),
      caption: emergency.isBurnRateHighlighted
          ? 'Burn rate ₹${emergency.monthlyBurnRate.toStringAsFixed(0)}/mo highlighted due to high income variability.'
          : 'Liquid reserves cover expenses against the recommended ${emergency.targetRunwayMonths.toStringAsFixed(0)}-month target.',
    );
  }

  // ── 4. Category vs 3-Month Average Widget ──────────────────────────────────
  Widget _buildCategoryVsAverage(
    BuildContext context,
    DashboardThemeTokens tokens,
    CategoryVsAverageData catData,
  ) {
    if (catData.categories.isEmpty) {
      return WidgetShell(
        status: WidgetStatus.insufficientData,
        insufficientDataMessage: catData.basis ?? 'No spending categories detected.',
        child: const SizedBox.shrink(),
      );
    }

    return WidgetShell(
      child: ListView.separated(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        itemCount: catData.categories.length,
        separatorBuilder: (_, __) => const Divider(height: 16),
        itemBuilder: (context, index) {
          final item = catData.categories[index];
          return Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Text(
                          item.category,
                          style: tokens.titleSmall,
                        ),
                        if (item.isOverspent) ...[
                          const SizedBox(width: 8),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                            decoration: BoxDecoration(
                              color: tokens.negativeSubtle,
                              borderRadius: BorderRadius.circular(tokens.pillRadius),
                            ),
                            child: Text(
                              'OVER BUDGET',
                              style: tokens.labelPill.copyWith(
                                color: tokens.negative,
                                fontSize: 9,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '3-mo avg: ${CurrencyFormatter.formatRupees(item.avgAmount3m)}',
                      style: tokens.bodySmall,
                    ),
                  ],
                ),
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    CurrencyFormatter.formatRupees(item.amount),
                    style: tokens.titleSmall.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 2),
                  DeltaChip.fromValue(
                    delta: item.deltaPct,
                    suffix: '',
                    isPositiveGood: false,
                  ),
                ],
              ),
            ],
          );
        },
      ),
    );
  }

  // ── 5. Alerts Feed Widget ──────────────────────────────────────────────────
  Widget _buildAlertsFeed(
    BuildContext context,
    DashboardThemeTokens tokens,
    AlertsFeedData alertsData,
  ) {
    if (alertsData.alerts.isEmpty) {
      return WidgetShell(
        child: Row(
          children: [
            Icon(Icons.check_circle_outline_rounded, color: tokens.positive, size: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'No unusual spending anomalies detected this month. Everything is within normal baseline.',
                style: tokens.bodyMedium,
              ),
            ),
          ],
        ),
      );
    }

    return WidgetShell(
      child: Column(
        children: alertsData.alerts.map((alert) {
          final Color badgeColor = alert.severity == 'high'
              ? tokens.negative
              : (alert.severity == 'medium' ? tokens.warning : tokens.inkSecondary);

          return Padding(
            padding: const EdgeInsets.symmetric(vertical: 8.0),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 8,
                  height: 8,
                  margin: const EdgeInsets.only(top: 6),
                  decoration: BoxDecoration(
                    color: badgeColor,
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Text(
                              alert.title,
                              style: tokens.titleSmall,
                            ),
                          ),
                          Text(
                            CurrencyFormatter.formatRupees(alert.amount),
                            style: tokens.titleSmall.copyWith(fontWeight: FontWeight.w700),
                          ),
                        ],
                      ),
                      const SizedBox(height: 2),
                      Text(
                        alert.description,
                        style: tokens.bodySmall,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          );
        }).toList(),
      ),
    );
  }

  // ── 6. 6-Month Trend Chart Widget ──────────────────────────────────────────
  Widget _buildTrendChart(
    BuildContext context,
    DashboardThemeTokens tokens,
    TrendData trendData,
  ) {
    if (trendData.history.length < 2) {
      return WidgetShell(
        status: WidgetStatus.insufficientData,
        insufficientDataMessage:
            'Requires at least 2 months of statement data to draw financial trajectory.',
        child: const SizedBox.shrink(),
      );
    }

    final points = trendData.history;
    final maxIncome = points.map((p) => p.income).reduce((a, b) => a > b ? a : b);
    final maxExpense = points.map((p) => p.expense).reduce((a, b) => a > b ? a : b);
    final maxY = ((maxIncome > maxExpense ? maxIncome : maxExpense) * 1.2).clamp(1000.0, double.infinity);

    return WidgetShell(
      child: Column(
        children: [
          SizedBox(
            height: 180,
            child: BarChart(
              BarChartData(
                maxY: maxY,
                barTouchData: BarTouchData(enabled: true),
                titlesData: FlTitlesData(
                  show: true,
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      getTitlesWidget: (val, meta) {
                        final i = val.toInt();
                        if (i >= 0 && i < points.length) {
                          final parts = points[i].month.split('-');
                          final monthLabel = parts.length == 2 ? parts[1] : points[i].month;
                          return Padding(
                            padding: const EdgeInsets.only(top: 6.0),
                            child: Text(monthLabel, style: tokens.bodySmall),
                          );
                        }
                        return const SizedBox.shrink();
                      },
                    ),
                  ),
                  leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                  topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                  rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                ),
                gridData: const FlGridData(show: false),
                borderData: FlBorderData(show: false),
                barGroups: List.generate(points.length, (i) {
                  return BarChartGroupData(
                    x: i,
                    barRods: [
                      BarChartRodData(
                        toY: points[i].income,
                        color: tokens.ink,
                        width: 10,
                        borderRadius: BorderRadius.circular(4),
                      ),
                      BarChartRodData(
                        toY: points[i].expense,
                        color: tokens.border,
                        width: 10,
                        borderRadius: BorderRadius.circular(4),
                      ),
                    ],
                  );
                }),
              ),
            ),
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _buildLegendPill(tokens.ink, 'Income', tokens),
              const SizedBox(width: 16),
              _buildLegendPill(tokens.border, 'Expense', tokens),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildLegendPill(Color color, String label, DashboardThemeTokens tokens) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(2)),
        ),
        const SizedBox(width: 6),
        Text(label, style: tokens.bodySmall),
      ],
    );
  }

  // ── 7. Top 3 Savings Opportunities Widget ──────────────────────────────────
  Widget _buildSavingsOpportunities(
    BuildContext context,
    DashboardThemeTokens tokens,
    SavingsOpportunitiesData savingsData,
  ) {
    if (savingsData.opportunities.isEmpty) {
      return WidgetShell(
        child: Row(
          children: [
            Icon(Icons.savings_outlined, color: tokens.positive, size: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'No leaky subscriptions or recurring fee anomalies found. Good job!',
                style: tokens.bodyMedium,
              ),
            ),
          ],
        ),
      );
    }

    return Column(
      children: savingsData.opportunities.map((opp) {
        return Padding(
          padding: const EdgeInsets.only(bottom: 12.0),
          child: Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: tokens.surfaceElevated,
              borderRadius: BorderRadius.circular(tokens.cardRadius),
              border: Border.all(color: tokens.border, width: 1),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: tokens.accentYellow.withValues(alpha: 0.5),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(Icons.bolt_rounded, size: 20, color: tokens.ink),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Text(
                              opp.title,
                              style: tokens.titleSmall,
                            ),
                          ),
                          Text(
                            '+${CurrencyFormatter.formatRupees(opp.potentialMonthlySavings)}/mo',
                            style: tokens.titleSmall.copyWith(
                              color: tokens.positive,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(
                        opp.action,
                        style: tokens.bodySmall,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      }).toList(),
    );
  }

  // ── 8. Debt Load Widget ────────────────────────────────────────────────────
  Widget _buildDebtLoad(
    BuildContext context,
    DashboardThemeTokens tokens,
    DebtLoadData debt,
  ) {
    final sentiment = debt.debtStatus == 'healthy'
        ? DeltaSentiment.positive
        : (debt.debtStatus == 'moderate' ? DeltaSentiment.neutral : DeltaSentiment.negative);

    return MetricCard(
      label: 'Debt-to-Income (DTI)',
      value: '${debt.emiToIncomeRatio.toStringAsFixed(1)}%',
      icon: Icons.account_balance_wallet_outlined,
      backgroundColor: tokens.surfaceElevated,
      delta: DeltaChip(
        label: debt.debtStatus.toUpperCase(),
        sentiment: sentiment,
        showIcon: false,
      ),
      caption:
          'Total monthly loan EMI burden of ${CurrencyFormatter.formatRupees(debt.totalMonthlyEmi)} across ${debt.activeDebtCount} detected obligation(s).',
    );
  }

  // ── 9. Risk Summary Widget (Capacity-Only) ─────────────────────────────────
  Widget _buildRiskSummary(
    BuildContext context,
    DashboardThemeTokens tokens,
    RiskSummaryData risk,
  ) {
    if (risk.status == 'insufficient_data') {
      return WidgetShell(
        title: 'Risk Capacity (Objective)',
        status: WidgetStatus.insufficientData,
        insufficientDataMessage: risk.basis,
        child: const SizedBox.shrink(),
      );
    }

    final scoreText = risk.capacityScore != null
        ? '${risk.capacityScore!.toStringAsFixed(0)} / 100'
        : (risk.capacityCategory ?? 'Moderate');

    return MetricCard(
      label: 'Objective Risk Capacity',
      value: scoreText,
      icon: Icons.speed_rounded,
      backgroundColor: tokens.surfaceElevated,
      delta: risk.capacityCategory != null
          ? DeltaChip(
              label: risk.capacityCategory!,
              sentiment: DeltaSentiment.neutral,
              showIcon: false,
            )
          : null,
      caption: risk.basis ?? 'Computed from objective income stability, debt ratio, and emergency reserves.',
    );
  }

  // ── 10. Upcoming Recurring Payments (Next 14 Days) ─────────────────────────
  Widget _buildUpcomingPayments(
    BuildContext context,
    DashboardThemeTokens tokens,
    UpcomingPaymentsData upcomingData,
  ) {
    if (upcomingData.payments.isEmpty) {
      return WidgetShell(
        child: Row(
          children: [
            Icon(Icons.event_available_rounded, color: tokens.positive, size: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'No recurring bills or subscriptions scheduled within the next 14 days.',
                style: tokens.bodyMedium,
              ),
            ),
          ],
        ),
      );
    }

    return WidgetShell(
      trailing: Text(
        'Total: ${CurrencyFormatter.formatRupees(upcomingData.totalUpcoming14d)}',
        style: tokens.titleSmall.copyWith(fontWeight: FontWeight.w700),
      ),
      child: Column(
        children: upcomingData.payments.map((p) {
          return Padding(
            padding: const EdgeInsets.symmetric(vertical: 6.0),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      decoration: BoxDecoration(
                        color: tokens.border.withValues(alpha: 0.4),
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Text(
                        'Day ${p.dayOfMonth}',
                        style: tokens.labelPill.copyWith(color: tokens.ink),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(p.payee, style: tokens.titleSmall),
                        Text(p.category, style: tokens.bodySmall),
                      ],
                    ),
                  ],
                ),
                Text(
                  CurrencyFormatter.formatRupees(p.estimatedAmount),
                  style: tokens.titleSmall.copyWith(fontWeight: FontWeight.w700),
                ),
              ],
            ),
          );
        }).toList(),
      ),
    );
  }

  // ── 11. Market Strategy & Investment Discovery ────────────────────────────
  Widget _buildMarketStrategy(
    BuildContext context,
    DashboardThemeTokens tokens,
    AsyncValue<MarketOverview> marketOverviewAsync,
    AsyncValue<PersonalizedRecommendationResponse> recommendationsAsync,
  ) {
    return Container(
      padding: EdgeInsets.all(tokens.spacing20),
      decoration: BoxDecoration(
        color: tokens.surfaceElevated,
        borderRadius: BorderRadius.circular(tokens.cardRadius),
        border: Border.all(color: tokens.border, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Subheader with Benchmark & Market Regime
          marketOverviewAsync.when(
            data: (overview) {
              final bench = overview.benchmark;
              final regime = overview.marketRegime ?? 'Uncertain';
              final isPositive = (bench?.changePct ?? 0) >= 0;

              return Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: tokens.surface,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: tokens.border),
                        ),
                        child: Icon(Icons.show_chart_rounded, color: tokens.ink, size: 18),
                      ),
                      const SizedBox(width: 10),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            bench?.name ?? 'NIFTY 50',
                            style: tokens.titleSmall.copyWith(fontWeight: FontWeight.w700),
                          ),
                          if (bench?.latestValue != null)
                            Text(
                              '${CurrencyFormatter.formatRupees(bench!.latestValue!, showDecimals: true)} (${isPositive ? '+' : ''}${bench.changePct?.toStringAsFixed(2)}%)',
                              style: tokens.bodySmall.copyWith(
                                fontWeight: FontWeight.w700,
                                color: isPositive ? tokens.positive : tokens.negative,
                              ),
                            ),
                        ],
                      ),
                    ],
                  ),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: tokens.surface,
                          borderRadius: BorderRadius.circular(tokens.pillRadius),
                          border: Border.all(color: tokens.border),
                        ),
                        child: Text(
                          'Regime: $regime',
                          style: tokens.labelPill.copyWith(color: tokens.ink),
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        overview.isDemoMode
                            ? 'Demo (illustrative)'
                            : overview.dataFreshness == 'stale'
                                ? 'Stale snapshot'
                                : 'Live market data',
                        style: tokens.bodySmall.copyWith(
                          fontSize: 10,
                          fontWeight: FontWeight.w600,
                          color: overview.isDemoMode || overview.dataFreshness == 'stale'
                              ? tokens.warning
                              : tokens.positive,
                        ),
                      ),
                    ],
                  ),
                ],
              );
            },
            loading: () => const LinearProgressIndicator(minHeight: 2),
            error: (_, __) => Text(
              'Market data unavailable',
              style: tokens.bodySmall,
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: Divider(height: 1, color: tokens.border),
          ),

          // Strategy Recommendations Preview
          recommendationsAsync.when(
            data: (recs) {
              final surplus = recs.surplus.monthlySurplus;
              final hasPositiveSurplus = recs.surplus.sufficientData && surplus > 0;
              final topStocks = recs.recommendations.take(3).toList();
              final allocations = recs.allocation.allocations;

              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Text(
                          'Personalized Portfolio Allocation',
                          style: tokens.titleSmall,
                        ),
                      ),
                      Text(
                        hasPositiveSurplus
                            ? 'Monthly Surplus: ${CurrencyFormatter.formatRupees(surplus)}'
                            : 'Illustrative (per ₹10,000)',
                        style: tokens.titleSmall.copyWith(
                          fontWeight: FontWeight.w700,
                          color: hasPositiveSurplus ? tokens.positive : tokens.inkSecondary,
                        ),
                      ),
                    ],
                  ),
                  if (!hasPositiveSurplus) ...[
                    const SizedBox(height: 4),
                    Text(
                      !recs.surplus.sufficientData
                          ? 'Upload bank statements to compute your exact monthly surplus. Showing target split per ₹10,000:'
                          : recs.surplus.emergencyFundStatus == 'inadequate'
                              ? 'Prioritise building your 3-month emergency reserve first. Target split once ready (per ₹10,000):'
                              : 'No monthly surplus detected this month. Showing target split per ₹10,000:',
                      style: tokens.bodySmall.copyWith(color: tokens.inkSecondary),
                    ),
                  ],
                  const SizedBox(height: 10),

                  // Allocation Percentage Chips (never show broken ₹0 chips)
                  if (allocations.isNotEmpty) ...[
                    Wrap(
                      spacing: 8,
                      runSpacing: 6,
                      children: allocations.map((a) {
                        final displayAmt = hasPositiveSurplus
                            ? CurrencyFormatter.formatRupees(a.monthlyAmount)
                            : '${CurrencyFormatter.formatRupees(10000.0 * a.weightPct / 100.0)} / ₹10K';
                        return Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: tokens.surface,
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: tokens.border),
                          ),
                          child: Text(
                            '${a.assetClass}: ${a.weightPct.toStringAsFixed(0)}% ($displayAmt)',
                            style: tokens.bodySmall.copyWith(
                              fontWeight: FontWeight.w600,
                              color: tokens.ink,
                            ),
                          ),
                        );
                      }).toList(),
                    ),
                    const SizedBox(height: 14),
                  ],

                  // Top Screened Equities
                  if (topStocks.isNotEmpty) ...[
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Top Screened Equities for Your Profile:',
                          style: tokens.bodySmall.copyWith(fontWeight: FontWeight.w600),
                        ),
                        InkWell(
                          onTap: () => context.push('/recommendations'),
                          child: Text(
                            'View All →',
                            style: tokens.labelPill.copyWith(color: tokens.ink),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: topStocks.map((stock) {
                        return Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: tokens.surface,
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: tokens.border),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                stock.symbol.replaceAll('.NS', ''),
                                style: tokens.titleSmall.copyWith(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              const SizedBox(width: 6),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                decoration: BoxDecoration(
                                  color: tokens.positiveSubtle,
                                  borderRadius: BorderRadius.circular(4),
                                ),
                                child: Text(
                                  '${stock.personalizedScore.toStringAsFixed(0)} pts',
                                  style: tokens.labelPill.copyWith(
                                    fontSize: 10,
                                    color: tokens.positive,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        );
                      }).toList(),
                    ),
                    const SizedBox(height: 16),
                  ],
                ],
              );
            },
            loading: () => const Center(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
            ),
            error: (_, __) => Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Text(
                'Upload statements to compute your investable surplus and asset allocation.',
                style: tokens.bodySmall,
              ),
            ),
          ),

          // Action Buttons
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: () => context.push('/recommendations'),
                  icon: const Icon(Icons.auto_awesome_rounded, size: 16),
                  label: const Text('View Full Strategy'),
                  style: FilledButton.styleFrom(
                    backgroundColor: tokens.ink,
                    foregroundColor: tokens.background,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(tokens.cardRadius / 2),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () => context.push('/analysis'),
                  icon: const Icon(Icons.search_rounded, size: 16),
                  label: const Text('Stock Discovery'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: tokens.ink,
                    side: BorderSide(color: tokens.border),
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(tokens.cardRadius / 2),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ── 12. Personalized Profile & Borrowing Capacity ─────────────────────────
  Widget _buildAssessmentsRow(
    BuildContext context,
    DashboardThemeTokens tokens,
    AsyncValue<RiskProfileMeResponse?> riskProfileAsync,
    AsyncValue<LoanCapacityResponse?> loanCapacityAsync,
  ) {
    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth < 600) {
          return Column(
            children: [
              _buildRiskProfileCard(context, tokens, riskProfileAsync),
              const SizedBox(height: 12),
              _buildLoanCapacityCard(context, tokens, loanCapacityAsync),
            ],
          );
        }
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(child: _buildRiskProfileCard(context, tokens, riskProfileAsync)),
            const SizedBox(width: 12),
            Expanded(child: _buildLoanCapacityCard(context, tokens, loanCapacityAsync)),
          ],
        );
      },
    );
  }

  Widget _buildRiskProfileCard(
    BuildContext context,
    DashboardThemeTokens tokens,
    AsyncValue<RiskProfileMeResponse?> riskProfileAsync,
  ) {
    return Container(
      padding: EdgeInsets.all(tokens.spacing16),
      decoration: BoxDecoration(
        color: tokens.surfaceElevated,
        borderRadius: BorderRadius.circular(tokens.cardRadius),
        border: Border.all(color: tokens.border, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('Risk Profile', style: tokens.titleSmall),
              Icon(Icons.shield_outlined, size: 18, color: tokens.inkSecondary),
            ],
          ),
          const SizedBox(height: 10),
          riskProfileAsync.when(
            data: (res) {
              if (res?.hasProfile == true && res?.profile != null) {
                final p = res!.profile!;
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      p.finalCategory,
                      style: tokens.numberMedium,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Score: ${p.finalRiskScore?.toStringAsFixed(0) ?? '--'} / 100',
                      style: tokens.bodySmall,
                    ),
                    const SizedBox(height: 12),
                    InkWell(
                      onTap: () => context.push('/risk-questionnaire'),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            'Re-assess questionnaire',
                            style: tokens.labelPill.copyWith(color: tokens.ink),
                          ),
                          const SizedBox(width: 4),
                          Icon(Icons.arrow_forward_rounded, size: 12, color: tokens.ink),
                        ],
                      ),
                    ),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Unassessed',
                    style: tokens.titleSmall.copyWith(color: tokens.inkMuted),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Take 2-min quiz to personalize portfolio',
                    style: tokens.bodySmall,
                  ),
                  const SizedBox(height: 10),
                  FilledButton.tonal(
                    onPressed: () => context.push('/risk-questionnaire'),
                    style: FilledButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                      minimumSize: Size.zero,
                    ),
                    child: const Text('Start Quiz', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                  ),
                ],
              );
            },
            loading: () => const LinearProgressIndicator(minHeight: 2),
            error: (_, __) => Text('Error loading profile', style: tokens.bodySmall),
          ),
        ],
      ),
    );
  }

  Widget _buildLoanCapacityCard(
    BuildContext context,
    DashboardThemeTokens tokens,
    AsyncValue<LoanCapacityResponse?> loanCapacityAsync,
  ) {
    return Container(
      padding: EdgeInsets.all(tokens.spacing16),
      decoration: BoxDecoration(
        color: tokens.surfaceElevated,
        borderRadius: BorderRadius.circular(tokens.cardRadius),
        border: Border.all(color: tokens.border, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('Loan Capacity', style: tokens.titleSmall),
              Icon(Icons.real_estate_agent_outlined, size: 18, color: tokens.inkSecondary),
            ],
          ),
          const SizedBox(height: 10),
          loanCapacityAsync.when(
            data: (capacity) {
              if (capacity != null && capacity.scenarios.isNotEmpty) {
                final topScenario = capacity.scenarios.first;
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      CurrencyFormatter.formatRupees(topScenario.maxSafePrincipal),
                      style: tokens.numberMedium,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Max safe EMI: ${CurrencyFormatter.formatRupees(topScenario.maxSafeEmi)}/mo',
                      style: tokens.bodySmall,
                    ),
                    const SizedBox(height: 12),
                    InkWell(
                      onTap: () => context.push('/loan-assessment'),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            'Test loan scenario',
                            style: tokens.labelPill.copyWith(color: tokens.ink),
                          ),
                          const SizedBox(width: 4),
                          Icon(Icons.arrow_forward_rounded, size: 12, color: tokens.ink),
                        ],
                      ),
                    ),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Pending Data',
                    style: tokens.titleSmall.copyWith(color: tokens.inkMuted),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Upload statement to check borrowing limits',
                    style: tokens.bodySmall,
                  ),
                  const SizedBox(height: 10),
                  FilledButton.tonal(
                    onPressed: () => context.push('/loan-assessment'),
                    style: FilledButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                      minimumSize: Size.zero,
                    ),
                    child: const Text('Assess Loan', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                  ),
                ],
              );
            },
            loading: () => const LinearProgressIndicator(minHeight: 2),
            error: (_, __) => Text('Data unavailable', style: tokens.bodySmall),
          ),
        ],
      ),
    );
  }
}

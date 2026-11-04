import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../../auth/providers/auth_provider.dart';
import '../../investments/providers/market_analysis_provider.dart';
import '../../loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import '../../profile/providers/profile_provider.dart';
import '../../risk_profile/providers/risk_profile_provider.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authProvider);
    final profileState = ref.watch(profileProvider);
    final profileNotifier = ref.read(profileProvider.notifier);

    // Initial fetch if not done yet
    if (!profileState.hasFetched && !profileState.isLoading) {
      Future.microtask(() => profileNotifier.refresh());
    }

    final user = authState is AuthAuthenticated ? authState.user : null;
    final rawName = user?['name'] as String?;
    final userName = (rawName != null && rawName.trim().isNotEmpty)
        ? rawName.trim().split(' ').first
        : 'there';
    final textTheme = Theme.of(context).textTheme;

    // Asynchronous providers
    final marketOverviewAsync = ref.watch(marketOverviewProvider);
    final recommendationsAsync = ref.watch(recommendationsProvider);
    final riskProfileAsync = ref.watch(riskProfileProvider);
    final loanCapacityAsync = ref.watch(loanCapacityProvider);

    // Cumulative numbers across uploaded statements
    double totalIncome = 0;
    double totalExpenses = 0;
    final Map<String, double> categoryTotals = {};

    for (final month in profileState.cumulativeMonthly) {
      totalIncome += month.totalIncome;
      totalExpenses += month.totalExpenditure;
      month.expenditureByCategory.forEach((cat, amt) {
        categoryTotals[cat] = (categoryTotals[cat] ?? 0) + amt;
      });
    }

    final netSavings = totalIncome - totalExpenses;
    final savingsRate = totalIncome > 0 ? (netSavings / totalIncome * 100) : 0.0;
    final hasStatements = profileState.history.isNotEmpty;

    return Scaffold(
      backgroundColor: Colors.grey.shade50,
      appBar: AppBar(
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: AppColors.primary.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(12),
              ),
              child: const Icon(Icons.account_balance_wallet_rounded, color: AppColors.primary, size: 20),
            ),
            const SizedBox(width: 12),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Financial Advisor',
                  style: textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.3,
                  ),
                ),
                Text(
                  'Dashboard & Strategy Hub',
                  style: textTheme.bodySmall?.copyWith(color: AppColors.textMuted, fontSize: 11),
                ),
              ],
            ),
          ],
        ),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.transparent,
        actions: [
          IconButton(
            icon: const Icon(Icons.upload_file_rounded, color: AppColors.primary),
            tooltip: 'Upload Statement',
            onPressed: () => context.push('/statement-upload'),
          ),
          IconButton(
            icon: const Icon(Icons.account_circle_outlined, color: AppColors.primary),
            tooltip: 'Profile & Statement History',
            onPressed: () => context.push('/profile'),
          ),
          const SizedBox(width: 8),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => context.pushNamed('chat'),
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
        elevation: 4,
        icon: const Icon(Icons.chat_bubble_outline_rounded, size: 20),
        label: const Text('Ask Advisor', style: TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: RefreshIndicator(
        color: AppColors.primary,
        backgroundColor: Colors.white,
        onRefresh: () async {
          await profileNotifier.refresh();
          ref.invalidate(marketOverviewProvider);
          ref.invalidate(recommendationsProvider);
          ref.invalidate(riskProfileProvider);
          ref.invalidate(loanCapacityProvider);
        },
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // ── 1. Greeting Banner ─────────────────────────────────────────
              _buildGreetingCard(userName, hasStatements, context),
              const SizedBox(height: 20),

              // ── 2. Onboarding Prompt (if no statement yet) ────────────────
              if (!hasStatements && !profileState.isLoading) ...[
                _buildOnboardingCard(context),
                const SizedBox(height: 24),
              ],

              // ── 3. High-Level Financial Snapshot ───────────────────────────
              _buildSectionHeader(
                context,
                title: 'Financial Health Snapshot',
                subtitle: 'Audited from uploaded statements',
                actionLabel: hasStatements ? 'Full Breakdown' : null,
                onAction: hasStatements ? () => context.push('/financial-summary') : null,
              ),
              const SizedBox(height: 12),
              _buildFinancialMetrics(totalIncome, totalExpenses, netSavings, savingsRate, profileState.history.length),
              const SizedBox(height: 28),

              // ── 4. Market Strategy & Investment Recommendations ────────────
              _buildSectionHeader(
                context,
                title: 'Market Strategy & Discovery',
                subtitle: 'Deterministic allocation & suitability-screened stocks',
              ),
              const SizedBox(height: 12),
              _buildMarketStrategyHub(context, marketOverviewAsync, recommendationsAsync),
              const SizedBox(height: 28),

              // ── 5. Risk Assessment & Borrowing Capacity ────────────────────
              _buildSectionHeader(
                context,
                title: 'Risk Profile & Borrowing Power',
                subtitle: 'Grounded in questionnaire responses and financial data',
              ),
              const SizedBox(height: 12),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: _buildRiskProfileCard(context, riskProfileAsync)),
                  const SizedBox(width: 14),
                  Expanded(child: _buildLoanCapacityCard(context, loanCapacityAsync)),
                ],
              ),
              const SizedBox(height: 28),

              // ── 6. Category Spending Preview ───────────────────────────────
              if (categoryTotals.isNotEmpty) ...[
                _buildSectionHeader(
                  context,
                  title: 'Top Spending Categories',
                  subtitle: 'Where your money goes',
                  actionLabel: 'View Monthly Trends',
                  onAction: () => context.push('/financial-summary'),
                ),
                const SizedBox(height: 12),
                _buildTopCategoriesCard(categoryTotals, totalExpenses, context),
                const SizedBox(height: 28),
              ],

              // Spacer for FAB clearance
              const SizedBox(height: 48),
            ],
          ),
        ),
      ),
    );
  }

  // ── Section Header ─────────────────────────────────────────────────────────

  Widget _buildSectionHeader(
    BuildContext context, {
    required String title,
    required String subtitle,
    String? actionLabel,
    VoidCallback? onAction,
  }) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w800,
                color: AppColors.textPrimary,
                letterSpacing: -0.4,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              subtitle,
              style: const TextStyle(fontSize: 12, color: AppColors.textMuted),
            ),
          ],
        ),
        if (actionLabel != null && onAction != null)
          TextButton(
            onPressed: onAction,
            style: TextButton.styleFrom(
              padding: EdgeInsets.zero,
              minimumSize: Size.zero,
              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  actionLabel,
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.primary),
                ),
                const SizedBox(width: 2),
                const Icon(Icons.arrow_forward_rounded, size: 14, color: AppColors.primary),
              ],
            ),
          ),
      ],
    );
  }

  // ── 1. Greeting Card ───────────────────────────────────────────────────────

  Widget _buildGreetingCard(String userName, bool hasStatements, BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF0F172A), Color(0xFF1E293B)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFF0F172A).withValues(alpha: 0.15),
            blurRadius: 16,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                'Welcome, $userName 👋',
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 20,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.4,
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      hasStatements ? Icons.verified_rounded : Icons.pending_outlined,
                      size: 14,
                      color: hasStatements ? const Color(0xFF34D399) : Colors.amber.shade300,
                    ),
                    const SizedBox(width: 6),
                    Text(
                      hasStatements ? 'Live Insights' : 'Setup Required',
                      style: TextStyle(
                        color: hasStatements ? const Color(0xFF34D399) : Colors.amber.shade200,
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          const Text(
            'Deterministic financial intelligence. Monitor cash flows, verify loan limits, and explore suitability-screened equity and asset allocations.',
            style: TextStyle(color: Color(0xFF94A3B8), fontSize: 13, height: 1.4),
          ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              _buildPillAction(
                icon: Icons.upload_file_rounded,
                label: 'Upload Statement',
                onTap: () => context.push('/statement-upload'),
              ),
              _buildPillAction(
                icon: Icons.auto_awesome_rounded,
                label: 'View Investment Strategy',
                onTap: () => context.push('/recommendations'),
              ),
              _buildPillAction(
                icon: Icons.candlestick_chart_rounded,
                label: 'Stock Discovery',
                onTap: () => context.push('/analysis'),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildPillAction({required IconData icon, required String label, required VoidCallback onTap}) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.1),
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: Colors.white.withValues(alpha: 0.15)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 14, color: Colors.white),
            const SizedBox(width: 6),
            Text(
              label,
              style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600),
            ),
          ],
        ),
      ),
    );
  }

  // ── 2. Onboarding Card ─────────────────────────────────────────────────────

  Widget _buildOnboardingCard(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: Colors.amber.shade200),
        boxShadow: [
          BoxShadow(
            color: Colors.amber.withValues(alpha: 0.05),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Colors.amber.shade50,
              shape: BoxShape.circle,
            ),
            child: Icon(Icons.rocket_launch_rounded, color: Colors.amber.shade800, size: 28),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'No Bank Statements Uploaded Yet',
                  style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15, color: AppColors.textPrimary),
                ),
                const SizedBox(height: 4),
                const Text(
                  'Upload your statement (PDF/CSV) to unlock automated categorization, emergency fund calculations, and personalized stock picks.',
                  style: TextStyle(fontSize: 12, color: AppColors.textSecondary, height: 1.3),
                ),
                const SizedBox(height: 10),
                FilledButton.tonalIcon(
                  onPressed: () => context.push('/statement-upload'),
                  icon: const Icon(Icons.upload_file_rounded, size: 16),
                  label: const Text('Upload Statement Now', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  // ── 3. Financial Metrics Grid ──────────────────────────────────────────────

  Widget _buildFinancialMetrics(
    double totalIncome,
    double totalExpenses,
    double netSavings,
    double savingsRate,
    int statementCount,
  ) {
    return LayoutBuilder(builder: (context, constraints) {
      final isCompact = constraints.maxWidth < 600;
      return Column(
        children: [
          Row(
            children: [
              Expanded(
                child: _buildMetricCard(
                  title: 'Total Income',
                  value: formatINR(totalIncome),
                  icon: Icons.arrow_downward_rounded,
                  iconColor: AppColors.income,
                  backgroundColor: AppColors.incomeSubtle,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _buildMetricCard(
                  title: 'Total Spend',
                  value: formatINR(totalExpenses),
                  icon: Icons.arrow_upward_rounded,
                  iconColor: AppColors.expense,
                  backgroundColor: AppColors.expenseSubtle,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: _buildMetricCard(
                  title: 'Net Savings',
                  value: formatINR(netSavings),
                  icon: Icons.savings_rounded,
                  iconColor: netSavings >= 0 ? AppColors.accent : AppColors.expense,
                  backgroundColor: netSavings >= 0 ? AppColors.incomeSubtle : AppColors.expenseSubtle,
                  badge: '${savingsRate.toStringAsFixed(1)}% rate',
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _buildMetricCard(
                  title: 'Statements Tracked',
                  value: '$statementCount Statements',
                  icon: Icons.receipt_long_rounded,
                  iconColor: AppColors.secondary,
                  backgroundColor: AppColors.surfaceAlt,
                ),
              ),
            ],
          ),
        ],
      );
    });
  }

  Widget _buildMetricCard({
    required String title,
    required String value,
    required IconData icon,
    required Color iconColor,
    required Color backgroundColor,
    String? badge,
  }) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 10,
            offset: const Offset(0, 3),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: backgroundColor,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Icon(icon, color: iconColor, size: 18),
              ),
              if (badge != null)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                  decoration: BoxDecoration(
                    color: AppColors.surfaceAlt,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    badge,
                    style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: AppColors.textSecondary),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            title,
            style: const TextStyle(fontSize: 12, color: AppColors.textMuted, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 4),
          Text(
            value,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimary,
              letterSpacing: -0.5,
              fontFeatures: AppColors.tabularFigures,
            ),
          ),
        ],
      ),
    );
  }

  // ── 4. Market Strategy & Discovery Hub ──────────────────────────────────────

  Widget _buildMarketStrategyHub(
    BuildContext context,
    AsyncValue marketOverviewAsync,
    AsyncValue recommendationsAsync,
  ) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AppColors.border),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Subheader with Nifty 50 overview
          marketOverviewAsync.when(
            data: (overview) {
              final bench = overview.benchmark;
              final regime = overview.marketRegime ?? 'Uncertain';
              final isPositive = (bench?.changePercent ?? 0) >= 0;
              return Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: Colors.indigo.shade50,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Icon(Icons.show_chart_rounded, color: Colors.indigo.shade700, size: 18),
                      ),
                      const SizedBox(width: 10),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            bench?.name ?? 'NIFTY 50',
                            style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14),
                          ),
                          if (bench?.latestValue != null)
                            Text(
                              '${formatINR(bench!.latestValue!, decimalDigits: 2)} (${isPositive ? '+' : ''}${bench.changePercent?.toStringAsFixed(2)}%)',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                color: isPositive ? AppColors.income : AppColors.expense,
                              ),
                            ),
                        ],
                      ),
                    ],
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.indigo.shade50,
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: Colors.indigo.shade100),
                    ),
                    child: Text(
                      'Regime: $regime',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        color: Colors.indigo.shade800,
                      ),
                    ),
                  ),
                ],
              );
            },
            loading: () => const LinearProgressIndicator(minHeight: 2),
            error: (_, __) => const Text('Market data in illustrative demo mode', style: TextStyle(fontSize: 12, color: AppColors.textMuted)),
          ),
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 14),
            child: Divider(height: 1, color: AppColors.border),
          ),

          // Strategy Recommendations Preview
          recommendationsAsync.when(
            data: (recs) {
              final surplus = recs.surplus.monthlySurplus;
              final topStocks = recs.recommendations.take(3).toList();
              final allocations = recs.allocation.allocations;

              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Personalized Portfolio Allocation',
                        style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: AppColors.textPrimary),
                      ),
                      Text(
                        'Monthly Surplus: ${formatINR(surplus)}',
                        style: const TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 13,
                          color: AppColors.accent,
                          fontFeatures: AppColors.tabularFigures,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),

                  // Allocation Percentage Chips
                  if (allocations.isNotEmpty) ...[
                    Wrap(
                      spacing: 8,
                      runSpacing: 6,
                      children: allocations.map((a) {
                        return Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: AppColors.surfaceAlt,
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            '${a.assetClass}: ${a.weightPct.toStringAsFixed(0)}% (${formatINRCompact(a.monthlyAmount)})',
                            style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: AppColors.textSecondary),
                          ),
                        );
                      }).toList(),
                    ),
                    const SizedBox(height: 14),
                  ],

                  // Top Screened Stocks
                  if (topStocks.isNotEmpty) ...[
                    const Text('Top Screened Equities for Your Profile:', style: TextStyle(fontSize: 11, color: AppColors.textMuted, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 6),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: topStocks.map((stock) {
                        return Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                          decoration: BoxDecoration(
                            color: AppColors.accent.withValues(alpha: 0.08),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: AppColors.accent.withValues(alpha: 0.2)),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(stock.symbol.replaceAll('.NS', ''), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 11, color: AppColors.primary)),
                              const SizedBox(width: 4),
                              Text(
                                '${stock.personalizedScore.toStringAsFixed(0)} pts',
                                style: const TextStyle(fontSize: 10, color: AppColors.accent, fontWeight: FontWeight.w700),
                              ),
                            ],
                          ),
                        );
                      }).toList(),
                    ),
                    const SizedBox(height: 14),
                  ],
                ],
              );
            },
            loading: () => const Center(child: Padding(padding: EdgeInsets.all(12), child: CircularProgressIndicator(strokeWidth: 2))),
            error: (_, __) => const Text('Upload statements to compute your investable surplus and asset allocation.', style: TextStyle(fontSize: 12, color: AppColors.textSecondary)),
          ),

          // Two Primary Action Buttons
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: () => context.push('/recommendations'),
                  icon: const Icon(Icons.auto_awesome_rounded, size: 16),
                  label: const Text('View Full Strategy', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                  style: FilledButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () => context.push('/analysis'),
                  icon: const Icon(Icons.search_rounded, size: 16),
                  label: const Text('Stock Discovery', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                  style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 12),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ── 5. Risk Profile & Borrowing Capacity ────────────────────────────────────

  Widget _buildRiskProfileCard(BuildContext context, AsyncValue riskProfileAsync) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text('Risk Profile', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 13, color: AppColors.textPrimary)),
              Icon(Icons.shield_outlined, size: 18, color: Colors.blue.shade700),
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
                      style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16, color: AppColors.primary),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Score: ${p.finalRiskScore.toStringAsFixed(0)} / 100',
                      style: const TextStyle(fontSize: 11, color: AppColors.textMuted, fontWeight: FontWeight.w600),
                    ),
                    const SizedBox(height: 10),
                    InkWell(
                      onTap: () => context.push('/risk-questionnaire'),
                      child: const Text('Re-assess →', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: AppColors.primary)),
                    ),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Unassessed', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15, color: AppColors.textMuted)),
                  const SizedBox(height: 4),
                  const Text('Take 2-min quiz', style: TextStyle(fontSize: 11, color: AppColors.textSecondary)),
                  const SizedBox(height: 8),
                  FilledButton.tonal(
                    onPressed: () => context.push('/risk-questionnaire'),
                    style: FilledButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                      minimumSize: Size.zero,
                    ),
                    child: const Text('Start Quiz', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700)),
                  ),
                ],
              );
            },
            loading: () => const LinearProgressIndicator(minHeight: 2),
            error: (_, __) => const Text('Error loading profile', style: TextStyle(fontSize: 11)),
          ),
        ],
      ),
    );
  }

  Widget _buildLoanCapacityCard(BuildContext context, AsyncValue loanCapacityAsync) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text('Loan Capacity', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 13, color: AppColors.textPrimary)),
              Icon(Icons.real_estate_agent_outlined, size: 18, color: Colors.orange.shade700),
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
                      formatINR(topScenario.maxSafePrincipal),
                      style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16, color: AppColors.primary),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Max safe EMI: ${formatINR(topScenario.maxSafeEmi)}/mo',
                      style: const TextStyle(fontSize: 11, color: AppColors.textMuted, fontWeight: FontWeight.w600),
                    ),
                    const SizedBox(height: 10),
                    InkWell(
                      onTap: () => context.push('/loan-assessment'),
                      child: const Text('Test loan →', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: AppColors.primary)),
                    ),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Pending Data', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15, color: AppColors.textMuted)),
                  const SizedBox(height: 4),
                  const Text('Upload statement to check', style: TextStyle(fontSize: 11, color: AppColors.textSecondary)),
                  const SizedBox(height: 8),
                  FilledButton.tonal(
                    onPressed: () => context.push('/loan-assessment'),
                    style: FilledButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                      minimumSize: Size.zero,
                    ),
                    child: const Text('Assess Loan', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700)),
                  ),
                ],
              );
            },
            loading: () => const LinearProgressIndicator(minHeight: 2),
            error: (_, __) => const Text('Data unavailable', style: TextStyle(fontSize: 11)),
          ),
        ],
      ),
    );
  }

  // ── 6. Category Spending Card ──────────────────────────────────────────────

  Widget _buildTopCategoriesCard(Map<String, double> categoryTotals, double totalExpenses, BuildContext context) {
    final sortedCats = categoryTotals.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));
    final top5 = sortedCats.take(5).toList();

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        children: top5.map((entry) {
          final pct = totalExpenses > 0 ? (entry.value / totalExpenses) : 0.0;
          final color = CategoryColors.forCategory(entry.key);

          return Padding(
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 10,
                          height: 10,
                          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
                        ),
                        const SizedBox(width: 8),
                        Text(entry.key, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                      ],
                    ),
                    Text(
                      '${formatINR(entry.value)} (${(pct * 100).toStringAsFixed(1)}%)',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, fontFeatures: AppColors.tabularFigures),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                ClipRRect(
                  borderRadius: BorderRadius.circular(4),
                  child: LinearProgressIndicator(
                    value: pct.clamp(0.0, 1.0),
                    backgroundColor: Colors.grey.shade100,
                    valueColor: AlwaysStoppedAnimation<Color>(color),
                    minHeight: 6,
                  ),
                ),
              ],
            ),
          );
        }).toList(),
      ),
    );
  }
}

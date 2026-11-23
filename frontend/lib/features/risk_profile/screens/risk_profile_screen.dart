import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../models/risk_profile.dart';
import '../models/tolerance_question.dart';
import '../providers/risk_profile_provider.dart';

class RiskProfileScreen extends ConsumerStatefulWidget {
  const RiskProfileScreen({super.key});

  @override
  ConsumerState<RiskProfileScreen> createState() => _RiskProfileScreenState();
}

class _RiskProfileScreenState extends ConsumerState<RiskProfileScreen> {
  final _currency =
      NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);

  @override
  Widget build(BuildContext context) {
    final profileState = ref.watch(riskProfileProvider);
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      backgroundColor: AppColors.backgroundLight,
      appBar: AppBar(
        title: Text(
          'Risk Profile',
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
      body: profileState.when(
        loading: () => const Center(
          child: CircularProgressIndicator(
            strokeWidth: 2,
            color: AppColors.primary,
          ),
        ),
        error: (err, _) => Center(
          child: Padding(
            padding: const EdgeInsets.all(24.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Icon(Icons.error_outline_rounded,
                    color: AppColors.error, size: 48),
                const SizedBox(height: 16),
                Text(
                  'Could not load risk profile',
                  style: textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                Text(
                  err.toString(),
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.grey),
                ),
                const SizedBox(height: 24),
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    OutlinedButton.icon(
                      onPressed: () =>
                          ref.read(riskProfileProvider.notifier).loadProfile(),
                      icon: const Icon(Icons.refresh_rounded),
                      label: const Text('Retry'),
                    ),
                    const SizedBox(width: 12),
                    FilledButton.icon(
                      onPressed: () async {
                        await context.push('/risk-questionnaire');
                        if (context.mounted) {
                          ref.read(riskProfileProvider.notifier).loadProfile();
                        }
                      },
                      icon: const Icon(Icons.assignment_outlined),
                      label: const Text('Take Assessment'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        data: (response) {
          if (response == null ||
              !response.hasProfile ||
              response.profile == null) {
            return _buildUnassessedView(context);
          }
          return _buildProfileView(context, response.profile!);
        },
      ),
    );
  }

  Widget _buildUnassessedView(BuildContext context) {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: 80,
              height: 80,
              decoration: BoxDecoration(
                color: AppColors.primary.withValues(alpha: 0.1),
                shape: BoxShape.circle,
              ),
              child: const Icon(
                Icons.shield_outlined,
                color: AppColors.primary,
                size: 40,
              ),
            ),
            const SizedBox(height: 24),
            Text(
              'Personalized Risk Profile',
              style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                    fontWeight: FontWeight.w800,
                    color: AppColors.textPrimaryLight,
                    letterSpacing: -0.5,
                  ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 12),
            Text(
              'Complete the assessment (Financial Situation and Financial Goals) to calibrate loan recommendations and surplus allocations to your actual capacity.',
              style: TextStyle(
                fontSize: 15,
                color: AppColors.textSecondaryLight,
                height: 1.5,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 40),
            SizedBox(
              width: double.infinity,
              height: 56,
              child: FilledButton.icon(
                onPressed: () async {
                  await context.push('/risk-questionnaire');
                  if (context.mounted) {
                    ref.read(riskProfileProvider.notifier).loadProfile();
                  }
                },
                icon: const Icon(Icons.assignment_outlined, size: 20),
                label: const Text(
                  'Take Risk Assessment',
                  style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                ),
                style: FilledButton.styleFrom(
                  backgroundColor: AppColors.primary,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(16),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildProfileView(BuildContext context, RiskProfile profile) {
    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _buildFinalScoreHero(profile),
          const SizedBox(height: 20),
          if (profile.needsReassessment || profile.isReassessmentDue)
            _buildReassessmentCallout(context, profile),
          if (profile.needsReassessment || profile.isReassessmentDue)
            const SizedBox(height: 20),
          if (profile.declarationDiscrepancy != null)
            _buildDiscrepancyCallout(profile.declarationDiscrepancy!),
          if (profile.declarationDiscrepancy != null)
            const SizedBox(height: 20),
          if (profile.mismatch) _buildMismatchCallout(profile),
          if (profile.mismatch) const SizedBox(height: 20),
          _buildToleranceVsCapacity(profile),
          if (profile.guidance['message'] case final String message) ...[
            const SizedBox(height: 24),
            Card(
              child: ListTile(
                title: const Text('Your next financial step'),
                subtitle: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(message),
                    if (profile.guidance['monthly_cash_surplus']
                        case final num surplus)
                      Text(
                          'Recent monthly cash surplus ${_currency.format(surplus)}'),
                    if (profile.guidance['combined_monthly_goal_need']
                        case final num need)
                      Text(
                          'Combined monthly need for goals with targets ${_currency.format(need)}'),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 24),
          _buildRadarChartSection(profile),
          const SizedBox(height: 24),
          _buildDetailedFactorBreakdown(profile),
          if (profile.goals.isNotEmpty) ...[
            const SizedBox(height: 24),
            _buildGoalsSection(profile.goals),
          ],
          const SizedBox(height: 36),
          SizedBox(
            width: double.infinity,
            height: 54,
            child: OutlinedButton.icon(
              onPressed: () async {
                await context.push('/risk-questionnaire');
                if (context.mounted) {
                  ref.read(riskProfileProvider.notifier).loadProfile();
                }
              },
              icon: const Icon(Icons.refresh_rounded, size: 20),
              label: const Text(
                'Retake Assessment',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
              ),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.primary,
                side: const BorderSide(color: AppColors.primary, width: 2),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(16),
                ),
              ),
            ),
          ),
          const SizedBox(height: 40),
        ],
      ),
    );
  }

  Widget _buildFinalScoreHero(RiskProfile profile) {
    final color = CategoryColors.forRiskCategory(profile.finalCategory);

    final confidenceColor = profile.confidence == 'high'
        ? AppColors.success
        : (profile.confidence == 'medium'
            ? Colors.orange.shade700
            : Colors.blue.shade700);

    return Container(
      padding: const EdgeInsets.all(28),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(28),
        boxShadow: [
          BoxShadow(
            color: color.withValues(alpha: 0.1),
            blurRadius: 24,
            offset: const Offset(0, 8),
          ),
        ],
        border: Border.all(color: color.withValues(alpha: 0.25), width: 2),
      ),
      child: Column(
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 8,
            alignment: WrapAlignment.center,
            children: [
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                decoration: BoxDecoration(
                  color: confidenceColor.withValues(alpha: 0.1),
                  borderRadius: BorderRadius.circular(20),
                  border:
                      Border.all(color: confidenceColor.withValues(alpha: 0.3)),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.verified_user_outlined,
                        size: 14, color: confidenceColor),
                    const SizedBox(width: 6),
                    Text(
                      '${profile.confidence.toUpperCase()} CONFIDENCE',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        color: confidenceColor,
                        letterSpacing: 0.8,
                      ),
                    ),
                  ],
                ),
              ),
              if (profile.bindingConstraint != 'none')
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                  decoration: BoxDecoration(
                    color: Colors.purple.shade50,
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: Colors.purple.shade200),
                  ),
                  child: Text(
                    '${profile.bindingConstraint.toUpperCase()} BINDING',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w800,
                      color: Colors.purple.shade800,
                      letterSpacing: 0.8,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 20),
          Text(
            profile.finalCategory.toUpperCase(),
            style: TextStyle(
              fontSize: 34,
              fontWeight: FontWeight.w900,
              color: color,
              letterSpacing: -1.0,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            'Score: ${(profile.finalRiskScore ?? 0).toStringAsFixed(1)} / 100',
            style: TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w600,
              color: AppColors.textSecondaryLight,
            ),
          ),
          const SizedBox(height: 20),
          if (profile.llmExplanation != null &&
              profile.llmExplanation!.isNotEmpty)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: AppColors.backgroundLight,
                borderRadius: BorderRadius.circular(16),
              ),
              child: Text(
                profile.llmExplanation!,
                style: TextStyle(
                  fontSize: 13,
                  height: 1.5,
                  color: Colors.grey.shade700,
                ),
                textAlign: TextAlign.center,
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildDiscrepancyCallout(Map<String, dynamic> discrepancy) {
    final declared = (discrepancy['declared_income'] as num?)?.toDouble() ?? 0;
    final statement =
        (discrepancy['statement_income'] as num?)?.toDouble() ?? 0;
    final diffPct = (discrepancy['difference_pct'] as num?)?.toDouble() ?? 0;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.blue.shade50,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.blue.shade200),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.compare_arrows_rounded,
              color: Colors.blue.shade800, size: 22),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Income Reconciliation Notice',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: Colors.blue.shade900,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Declared income (${_currency.format(declared)}) differs from verified statement income (${_currency.format(statement)}) by ${diffPct.toStringAsFixed(1)}%. Bank statement verification takes precedence in capacity scoring.',
                  style: TextStyle(
                    fontSize: 12,
                    color: Colors.blue.shade900,
                    height: 1.4,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildToleranceVsCapacity(RiskProfile profile) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Row(
        children: [
          Expanded(
            child: _buildComparisonSide(
              title: 'Risk Tolerance',
              category: profile.toleranceResponses.isEmpty
                  ? 'Not assessed'
                  : profile.toleranceCategory,
              subtitle: profile.toleranceResponses.isEmpty
                  ? 'Complete attitude questions'
                  : '${profile.toleranceScore.toStringAsFixed(1)} / 100',
              icon: Icons.psychology_outlined,
            ),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: _buildComparisonSide(
              title: 'Financial Capacity',
              category: profile.capacityCategory == 'insufficient_data'
                  ? 'Not assessed'
                  : profile.capacityCategory,
              subtitle: profile.capacityScore == null
                  ? 'More financial data needed'
                  : '${profile.capacityScore!.toStringAsFixed(1)} / 100',
              icon: Icons.account_balance_outlined,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildComparisonSide({
    required String title,
    required String category,
    required String subtitle,
    required IconData icon,
  }) {
    final color = CategoryColors.forRiskCategory(category);
    return Column(
      children: [
        Icon(icon, size: 24, color: AppColors.textMuted),
        const SizedBox(height: 8),
        Text(
          title,
          style: const TextStyle(
            fontSize: 12,
            color: AppColors.textMuted,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          category,
          style: TextStyle(
            fontSize: 15,
            fontWeight: FontWeight.w800,
            color: color,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          subtitle,
          style: TextStyle(
            fontSize: 11,
            color: AppColors.textMuted,
          ),
        ),
      ],
    );
  }

  double _mapCategoryToValue(String category) {
    switch (category.toLowerCase()) {
      case 'aggressive':
        return 3.0;
      case 'moderate':
        return 2.0;
      case 'conservative':
        return 1.0;
      default:
        return 0.0;
    }
  }

  Widget _buildRadarChartSection(RiskProfile profile) {
    if (profile.capacityCategory == 'insufficient_data' ||
        profile.usedToleranceOnly) {
      return const SizedBox.shrink();
    }

    final income = _mapCategoryToValue(profile.factorBreakdown.incomeStability);
    final debt = _mapCategoryToValue(profile.factorBreakdown.debtRatio);
    final emergency =
        _mapCategoryToValue(profile.factorBreakdown.savingsBuffer);
    final expense = _mapCategoryToValue(profile.factorBreakdown.expenseRatio);

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        children: [
          const Text(
            'Capacity Factor Dimensions',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimaryLight,
            ),
          ),
          const SizedBox(height: 24),
          SizedBox(
            height: 220,
            child: RadarChart(
              RadarChartData(
                dataSets: [
                  RadarDataSet(
                    fillColor: AppColors.primary.withValues(alpha: 0.2),
                    borderColor: AppColors.primary,
                    entryRadius: 3,
                    dataEntries: [
                      RadarEntry(value: income),
                      RadarEntry(value: debt),
                      RadarEntry(value: emergency),
                      RadarEntry(value: expense),
                    ],
                    borderWidth: 2,
                  ),
                ],
                radarBackgroundColor: Colors.transparent,
                borderData: FlBorderData(show: false),
                radarBorderData: const BorderSide(color: Colors.transparent),
                titlePositionPercentageOffset: 0.2,
                titleTextStyle: TextStyle(
                    color: AppColors.textSecondaryLight,
                    fontSize: 10,
                    fontWeight: FontWeight.w600),
                getTitle: (index, angle) {
                  switch (index) {
                    case 0:
                      return const RadarChartTitle(text: 'Income Stability');
                    case 1:
                      return const RadarChartTitle(text: 'Debt Ratio');
                    case 2:
                      return const RadarChartTitle(text: 'Savings Buffer');
                    case 3:
                      return const RadarChartTitle(text: 'Expense Ratio');
                    default:
                      return const RadarChartTitle(text: '');
                  }
                },
                tickCount: 3,
                ticksTextStyle:
                    const TextStyle(color: Colors.transparent, fontSize: 10),
                tickBorderData: BorderSide(color: AppColors.borderLight),
                gridBorderData:
                    BorderSide(color: AppColors.borderLight, width: 2),
              ),
              duration: const Duration(milliseconds: 150),
              curve: Curves.linear,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildDetailedFactorBreakdown(RiskProfile profile) {
    final ds = profile.dataSource;

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'Financial Capacity Breakdown',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimaryLight,
                ),
              ),
              Text(
                'Data Sources',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textMuted,
                ),
              ),
            ],
          ),
          const SizedBox(height: 20),
          _buildFactorBar(
            'Income Stability',
            profile.factorBreakdown.incomeStability,
            Icons.trending_up_rounded,
            ds['income_stability'] ??
                (profile.usedToleranceOnly ? 'none' : 'declared'),
          ),
          const SizedBox(height: 16),
          _buildFactorBar(
            'Savings Buffer',
            profile.factorBreakdown.savingsBuffer,
            Icons.savings_outlined,
            ds['savings_buffer'] ??
                (profile.usedToleranceOnly ? 'none' : 'declared'),
          ),
          const SizedBox(height: 16),
          _buildFactorBar(
            'Expense Ratio',
            profile.factorBreakdown.expenseRatio,
            Icons.pie_chart_outline_rounded,
            ds['expense_ratio'] ??
                (profile.usedToleranceOnly ? 'none' : 'declared'),
          ),
          const SizedBox(height: 16),
          _buildFactorBar(
            'Debt Ratio',
            profile.factorBreakdown.debtRatio,
            Icons.account_balance_wallet_outlined,
            ds['debt_ratio'] ??
                (profile.usedToleranceOnly ? 'none' : 'declared'),
          ),
        ],
      ),
    );
  }

  Widget _buildFactorBar(
      String label, String factorValue, IconData icon, String source) {
    final color = CategoryColors.forRiskCategory(factorValue);
    final value = _mapCategoryToValue(factorValue);
    final displayValue = factorValue == 'insufficient_data'
        ? 'Incomplete'
        : factorValue.toUpperCase();

    final isStatement = source.toLowerCase() == 'statements';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Icon(icon, size: 18, color: AppColors.textSecondaryLight),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                label,
                style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: Colors.grey.shade800),
              ),
            ),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color:
                    isStatement ? Colors.teal.shade50 : Colors.indigo.shade50,
                borderRadius: BorderRadius.circular(6),
                border: Border.all(
                  color: isStatement
                      ? Colors.teal.shade200
                      : Colors.indigo.shade200,
                ),
              ),
              child: Text(
                source.toUpperCase(),
                style: TextStyle(
                  fontSize: 9,
                  fontWeight: FontWeight.w800,
                  color: isStatement
                      ? Colors.teal.shade800
                      : Colors.indigo.shade800,
                ),
              ),
            ),
            const SizedBox(width: 10),
            Text(
              displayValue,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w800,
                color: color,
                letterSpacing: 0.5,
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        ClipRRect(
          borderRadius: BorderRadius.circular(8),
          child: LinearProgressIndicator(
            value: value / 3.0,
            backgroundColor: AppColors.surfaceSubtle,
            color: color,
            minHeight: 8,
          ),
        ),
      ],
    );
  }

  Widget _buildGoalsSection(List<GoalItemData> goals) {
    final goalLabels = {
      'emergency_fund': 'Emergency Fund',
      'house': 'Home Purchase',
      'education': 'Education',
      'retirement': 'Retirement',
      'wealth_growth': 'Wealth Growth',
      'other': 'Other',
    };

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Financial Goals & Horizon Caps',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimaryLight,
            ),
          ),
          const SizedBox(height: 16),
          ...goals.map((g) {
            final effCat = g.effectiveCategory ?? 'Moderate';
            final effColor = CategoryColors.forRiskCategory(effCat);

            return Container(
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: AppColors.backgroundLight,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppColors.borderLight),
              ),
              child: Row(
                children: [
                  const Icon(Icons.flag_rounded,
                      color: AppColors.primary, size: 20),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          goalLabels[g.goalType] ?? g.goalType,
                          style: const TextStyle(
                              fontWeight: FontWeight.w700, fontSize: 14),
                        ),
                        Text(
                          'Horizon: ${g.horizonYears.toStringAsFixed(1)} yrs ${g.mayNeedEarlyWithdrawal ? "• Early Liquidity" : ""}',
                          style: TextStyle(
                              fontSize: 12, color: AppColors.textSecondaryLight),
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: effColor.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Text(
                      effCat.toUpperCase(),
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        color: effColor,
                      ),
                    ),
                  ),
                ],
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildMismatchCallout(RiskProfile profile) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.amber.shade50,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.amber.shade200),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.info_outline_rounded,
              color: Colors.amber.shade800, size: 20),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              profile.bindingConstraint == 'capacity'
                  ? 'Tolerance vs Capacity Mismatch: You indicated higher risk tolerance (${profile.toleranceCategory}), but your financial capacity is ${profile.capacityCategory}. To protect your capital, recommendations are capped at Capacity + 10 points.'
                  : 'Tolerance vs Capacity Mismatch: Your financial capacity is ${profile.capacityCategory}, but your stated attitude is ${profile.toleranceCategory}. We respect your stated preference and apply conservative strategies.',
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w500,
                color: Colors.amber.shade900,
                height: 1.45,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildReassessmentCallout(BuildContext context, RiskProfile profile) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.warning.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.warning.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          const Icon(Icons.update_rounded, color: AppColors.warning, size: 22),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              profile.needsReassessment
                  ? 'New Assessment Available: Please complete the updated questionnaire (Financial Situation & Goals).'
                  : 'Scheduled 6-month reassessment is due. Retake the questionnaire to refresh your profile.',
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: Colors.amber.shade900,
              ),
            ),
          ),
          TextButton(
            onPressed: () async {
              await context.push('/risk-questionnaire');
              if (context.mounted) {
                ref.read(riskProfileProvider.notifier).loadProfile();
              }
            },
            child: const Text('Update',
                style: TextStyle(fontWeight: FontWeight.w700)),
          ),
        ],
      ),
    );
  }
}

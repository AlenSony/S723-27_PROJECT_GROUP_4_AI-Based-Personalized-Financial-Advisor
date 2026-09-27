import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:fl_chart/fl_chart.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../models/risk_profile.dart';
import '../providers/risk_profile_provider.dart';

class RiskProfileScreen extends ConsumerStatefulWidget {
  const RiskProfileScreen({super.key});

  @override
  ConsumerState<RiskProfileScreen> createState() => _RiskProfileScreenState();
}

class _RiskProfileScreenState extends ConsumerState<RiskProfileScreen> {
  @override
  Widget build(BuildContext context) {
    final profileState = ref.watch(riskProfileProvider);
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      backgroundColor: Colors.grey.shade50,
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
                const Icon(Icons.error_outline_rounded, color: AppColors.error, size: 48),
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
              ],
            ),
          ),
        ),
        data: (response) {
          if (response == null || !response.hasProfile || response.profile == null) {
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
              'Answer 6 quick questions to discover your risk profile and receive tailored recommendations for loans and investments. We will match your stated tolerance against your actual financial capacity.',
              style: TextStyle(
                fontSize: 15,
                color: Colors.grey.shade600,
                height: 1.5,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 40),
            SizedBox(
              width: double.infinity,
              height: 56,
              child: FilledButton.icon(
                onPressed: () => context.push('/risk-questionnaire'),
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
          const SizedBox(height: 24),
          if (profile.mismatch) _buildMismatchCallout(profile),
          if (profile.mismatch) const SizedBox(height: 24),
          if (profile.isReassessmentDue) _buildReassessmentCallout(context),
          if (profile.isReassessmentDue) const SizedBox(height: 24),
          _buildToleranceVsCapacity(profile),
          const SizedBox(height: 24),
          _buildRadarChartSection(profile),
          const SizedBox(height: 24),
          _buildDetailedFactorBreakdown(profile),
          const SizedBox(height: 40),
          SizedBox(
            width: double.infinity,
            height: 56,
            child: OutlinedButton.icon(
              onPressed: () => context.push('/risk-questionnaire'),
              icon: const Icon(Icons.refresh_rounded, size: 20),
              label: const Text(
                'Retake Questionnaire',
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
    
    return Container(
      padding: const EdgeInsets.all(32),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(32),
        boxShadow: [
          BoxShadow(
            color: color.withValues(alpha: 0.1),
            blurRadius: 30,
            offset: const Offset(0, 10),
          ),
        ],
        border: Border.all(color: color.withValues(alpha: 0.2), width: 2),
      ),
      child: Column(
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Text(
              profile.usedToleranceOnly ? 'TOLERANCE ONLY' : 'RECONCILED PROFILE',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w800,
                color: color,
                letterSpacing: 1.0,
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            profile.finalCategory.toUpperCase(),
            style: TextStyle(
              fontSize: 32,
              fontWeight: FontWeight.w900,
              color: color,
              letterSpacing: -1.0,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Your Final Risk Profile',
            style: TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w600,
              color: Colors.grey.shade500,
            ),
          ),
          const SizedBox(height: 24),
          if (profile.llmExplanation != null && profile.llmExplanation!.isNotEmpty)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.grey.shade50,
                borderRadius: BorderRadius.circular(16),
              ),
              child: Text(
                profile.llmExplanation!,
                style: TextStyle(
                  fontSize: 14,
                  height: 1.5,
                  color: Colors.grey.shade700,
                  fontStyle: FontStyle.italic,
                ),
                textAlign: TextAlign.center,
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildToleranceVsCapacity(RiskProfile profile) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: Colors.grey.shade200),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 15,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Row(
        children: [
          Expanded(
            child: _buildComparisonSide(
              title: 'Stated Tolerance',
              category: profile.toleranceCategory,
              subtitle: 'Score: ${profile.toleranceScore.toStringAsFixed(1)}',
              icon: Icons.psychology_outlined,
            ),
          ),
          Container(
            width: 1,
            height: 60,
            color: Colors.grey.shade200,
          ),
          Expanded(
            child: _buildComparisonSide(
              title: 'Financial Capacity',
              category: profile.capacityCategory == 'insufficient_data' ? 'Insufficient Data' : profile.capacityCategory,
              subtitle: profile.capacityCategory == 'insufficient_data' ? 'Need \u2265 3 months history' : 'Based on 4 factors',
              icon: Icons.account_balance_wallet_outlined,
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
        Icon(icon, size: 28, color: Colors.grey.shade400),
        const SizedBox(height: 12),
        Text(
          title,
          style: const TextStyle(
            fontSize: 13,
            color: AppColors.textMuted,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          category,
          style: TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w800,
            color: color,
          ),
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 4),
        Text(
          subtitle,
          style: TextStyle(
            fontSize: 12,
            color: Colors.grey.shade500,
          ),
          textAlign: TextAlign.center,
        ),
      ],
    );
  }

  double _mapCategoryToValue(String category) {
    switch (category.toLowerCase()) {
      case 'aggressive': return 3.0;
      case 'moderate': return 2.0;
      case 'conservative': return 1.0;
      default: return 0.0;
    }
  }

  Widget _buildRadarChartSection(RiskProfile profile) {
    if (profile.capacityCategory == 'insufficient_data' || profile.usedToleranceOnly) {
      return const SizedBox.shrink(); // Hide radar chart if no capacity data
    }

    final income = _mapCategoryToValue(profile.factorBreakdown.incomeStability);
    final debt = _mapCategoryToValue(profile.factorBreakdown.debtBurden);
    final emergency = _mapCategoryToValue(profile.factorBreakdown.emergencyFund);
    final disposable = _mapCategoryToValue(profile.factorBreakdown.disposableIncome);

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: Colors.grey.shade200),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 15,
            offset: const Offset(0, 6),
          ),
        ],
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
            height: 240,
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
                      RadarEntry(value: disposable),
                    ],
                    borderWidth: 2,
                  ),
                ],
                radarBackgroundColor: Colors.transparent,
                borderData: FlBorderData(show: false),
                radarBorderData: const BorderSide(color: Colors.transparent),
                titlePositionPercentageOffset: 0.2,
                titleTextStyle: TextStyle(color: Colors.grey.shade600, fontSize: 10, fontWeight: FontWeight.w600),
                getTitle: (index, angle) {
                  switch (index) {
                    case 0: return const RadarChartTitle(text: 'Income Stability');
                    case 1: return const RadarChartTitle(text: 'Debt Burden');
                    case 2: return const RadarChartTitle(text: 'Emergency Fund');
                    case 3: return const RadarChartTitle(text: 'Disposable Inc.');
                    default: return const RadarChartTitle(text: '');
                  }
                },
                tickCount: 3,
                ticksTextStyle: const TextStyle(color: Colors.transparent, fontSize: 10),
                tickBorderData: BorderSide(color: Colors.grey.shade200),
                gridBorderData: BorderSide(color: Colors.grey.shade200, width: 2),
              ),
              duration: const Duration(milliseconds: 150),
              curve: Curves.linear,
            ),
          ),
          const SizedBox(height: 16),
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _buildLegendItem('Conservative', 1),
              const SizedBox(width: 16),
              _buildLegendItem('Moderate', 2),
              const SizedBox(width: 16),
              _buildLegendItem('Aggressive', 3),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildLegendItem(String label, int value) {
    return Row(
      children: [
        Text(
          value.toString(),
          style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: Colors.grey.shade500),
        ),
        const SizedBox(width: 4),
        Text(
          label,
          style: TextStyle(fontSize: 10, color: Colors.grey.shade600),
        ),
      ],
    );
  }

  Widget _buildDetailedFactorBreakdown(RiskProfile profile) {
    if (profile.capacityCategory == 'insufficient_data' || profile.usedToleranceOnly) {
      return const SizedBox.shrink();
    }

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: Colors.grey.shade200),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 15,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Capacity Breakdown',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimaryLight,
            ),
          ),
          const SizedBox(height: 16),
          _buildFactorBar('Income Stability', profile.factorBreakdown.incomeStability, Icons.trending_up_rounded),
          const SizedBox(height: 16),
          _buildFactorBar('Debt Burden', profile.factorBreakdown.debtBurden, Icons.account_balance_wallet_outlined),
          const SizedBox(height: 16),
          _buildFactorBar('Emergency Buffer', profile.factorBreakdown.emergencyFund, Icons.savings_outlined),
          const SizedBox(height: 16),
          _buildFactorBar('Disposable Income', profile.factorBreakdown.disposableIncome, Icons.pie_chart_outline_rounded),
        ],
      ),
    );
  }

  Widget _buildFactorBar(String label, String factorValue, IconData icon) {
    final color = CategoryColors.forRiskCategory(factorValue);
    final value = _mapCategoryToValue(factorValue);
    final displayValue = factorValue == 'insufficient_data' ? 'Incomplete' : factorValue.toUpperCase();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Icon(icon, size: 18, color: Colors.grey.shade600),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                label,
                style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Colors.grey.shade800),
              ),
            ),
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
            backgroundColor: Colors.grey.shade100,
            color: color,
            minHeight: 8,
          ),
        ),
      ],
    );
  }

  String _getMismatchExplanation(RiskProfile profile) {
    final tol = profile.toleranceCategory.toLowerCase();
    final cap = profile.capacityCategory.toLowerCase();

    const rank = {'conservative': 1, 'moderate': 2, 'aggressive': 3};
    final tolRank = rank[tol] ?? 2;
    final capRank = rank[cap] ?? 2;

    if (tolRank > capRank) {
      return 'You indicated comfort with higher risk (${profile.toleranceCategory}), but your current financial data suggests a more cautious capacity (${profile.capacityCategory}). We use the more conservative approach to protect your funds.';
    } else {
      return 'Your financial numbers show capacity for higher risk (${profile.capacityCategory}), but your stated preference is ${profile.toleranceCategory}. We respect your stated preference and recommend conservative strategies.';
    }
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
          Icon(Icons.info_outline_rounded, color: Colors.amber.shade800, size: 20),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              _getMismatchExplanation(profile),
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w500,
                color: Colors.amber.shade900,
                height: 1.5,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildReassessmentCallout(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.warning.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.warning.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          const Icon(Icons.update_rounded, color: AppColors.warning, size: 20),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              'Your risk profile may be out of date.',
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: Colors.amber.shade900,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

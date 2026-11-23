import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../models/risk_profile.dart';
import '../providers/risk_profile_provider.dart';

class RiskProfileSummaryCard extends ConsumerStatefulWidget {
  final RiskProfile? profileOverride;

  const RiskProfileSummaryCard({
    super.key,
    this.profileOverride,
  });

  @override
  ConsumerState<RiskProfileSummaryCard> createState() =>
      _RiskProfileSummaryCardState();
}

class _RiskProfileSummaryCardState
    extends ConsumerState<RiskProfileSummaryCard> {
  bool _isExpanded = false;

  String _buildMismatchExplanation(RiskProfile profile) {
    final tol = profile.toleranceCategory.toLowerCase();
    final cap = profile.capacityCategory.toLowerCase();

    const rank = {'conservative': 1, 'moderate': 2, 'aggressive': 3};
    final tolRank = rank[tol] ?? 2;
    final capRank = rank[cap] ?? 2;

    if (tolRank > capRank || profile.bindingConstraint == 'capacity') {
      return 'You indicated comfort with higher risk (${profile.toleranceCategory}), but your current financial data suggests a more cautious capacity (${profile.capacityCategory}). We use the more conservative approach to protect your funds.';
    } else {
      return 'Your financial numbers show capacity for higher risk (${profile.capacityCategory}), but your stated preference is ${profile.toleranceCategory}. We respect your stated preference and recommend conservative strategies.';
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.profileOverride != null) {
      return _buildCard(widget.profileOverride!);
    }

    final profileState = ref.watch(riskProfileProvider);

    return profileState.when(
      loading: () => Container(
        padding: const EdgeInsets.all(24),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(24),
          border: Border.all(color: AppColors.borderLight, width: 1),
        ),
        child: const Center(
          child: CircularProgressIndicator(
            strokeWidth: 2,
            color: AppColors.primary,
          ),
        ),
      ),
      error: (err, _) => Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: AppColors.error.withValues(alpha: 0.05),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: AppColors.error.withValues(alpha: 0.2)),
        ),
        child: Row(
          children: [
            const Icon(Icons.error_outline_rounded,
                color: AppColors.error, size: 22),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'Could not load risk profile: $err',
                style: const TextStyle(
                  fontSize: 13,
                  color: AppColors.error,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ),
          ],
        ),
      ),
      data: (response) {
        if (response == null ||
            !response.hasProfile ||
            response.profile == null) {
          return _buildUnassessedCard(context);
        }
        return _buildCard(response.profile!);
      },
    );
  }

  Widget _buildUnassessedCard(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: AppColors.borderLight, width: 1),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 15,
            offset: const Offset(0, 5),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: AppColors.primary.withValues(alpha: 0.1),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Icon(
                  Icons.shield_outlined,
                  color: AppColors.primary,
                  size: 24,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Risk Profile Assessment',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w700,
                            letterSpacing: -0.3,
                          ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Calibrate loan & investment advice',
                      style: TextStyle(
                        fontSize: 12,
                        color: AppColors.textSecondaryLight,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Text(
            'Complete the 3-part questionnaire to receive tailored risk-aware financial guidance matching your psychological comfort and true capacity.',
            style: TextStyle(
              fontSize: 13,
              color: AppColors.textSecondaryLight,
              height: 1.45,
            ),
          ),
          const SizedBox(height: 18),
          SizedBox(
            width: double.infinity,
            height: 46,
            child: FilledButton.icon(
              onPressed: () async {
                await context.push('/risk-questionnaire');
                if (context.mounted) {
                  ref.read(riskProfileProvider.notifier).loadProfile();
                }
              },
              icon: const Icon(Icons.assignment_outlined, size: 18),
              label: const Text(
                'Take Assessment',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
              ),
              style: FilledButton.styleFrom(
                backgroundColor: AppColors.primary,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCard(RiskProfile profile) {
    final categoryColor = CategoryColors.forRiskCategory(profile.finalCategory);
    final confidenceColor = profile.confidence == 'high'
        ? AppColors.success
        : (profile.confidence == 'medium'
            ? Colors.orange.shade700
            : Colors.blue.shade700);

    return Container(
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(
          color: categoryColor.withValues(alpha: 0.25),
          width: 1.5,
        ),
        boxShadow: [
          BoxShadow(
            color: categoryColor.withValues(alpha: 0.06),
            blurRadius: 18,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // ── Header Row ───────────────────────────────────────────────────
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: categoryColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Icon(
                  Icons.shield_outlined,
                  color: categoryColor,
                  size: 26,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Risk Profile',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textMuted,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Wrap(
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 6,
                      runSpacing: 4,
                      children: [
                        Text(
                          profile.finalCategory,
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w800,
                            color: categoryColor,
                            letterSpacing: -0.5,
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 7, vertical: 2),
                          decoration: BoxDecoration(
                            color: confidenceColor.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(
                                color: confidenceColor.withValues(alpha: 0.3)),
                          ),
                          child: Text(
                            '${profile.confidence.toUpperCase()} CONFIDENCE',
                            style: TextStyle(
                              fontSize: 9,
                              fontWeight: FontWeight.w800,
                              color: confidenceColor,
                              letterSpacing: 0.5,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              IconButton(
                onPressed: () => setState(() => _isExpanded = !_isExpanded),
                icon: Icon(
                  _isExpanded
                      ? Icons.keyboard_arrow_up_rounded
                      : Icons.keyboard_arrow_down_rounded,
                  color: AppColors.textSecondaryLight,
                ),
                tooltip: _isExpanded ? 'Collapse' : 'Expand details',
              ),
            ],
          ),

          // ── Reassessment Due Banner ──────────────────────────────────────
          if (profile.needsReassessment || profile.isReassessmentDue) ...[
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: AppColors.warning.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                    color: AppColors.warning.withValues(alpha: 0.25)),
              ),
              child: Row(
                children: [
                  const Icon(Icons.update_rounded,
                      color: AppColors.warning, size: 18),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      profile.needsReassessment
                          ? 'Your risk profile may be out of date — please complete the updated questionnaire'
                          : 'Your risk profile may be out of date — retake the questionnaire?',
                      style: TextStyle(
                        fontSize: 12,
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
                    style: TextButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 8),
                      minimumSize: Size.zero,
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    ),
                    child: Text(
                      profile.needsReassessment ? 'Update' : 'Retake',
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: AppColors.warning,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],

          // ── Mismatch Callout ─────────────────────────────────────────────
          if (profile.mismatch) ...[
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.amber.shade50,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: Colors.amber.shade200),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.info_outline_rounded,
                      color: Colors.amber.shade800, size: 18),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _buildMismatchExplanation(profile),
                      style: TextStyle(
                        fontSize: 12,
                        color: Colors.amber.shade900,
                        height: 1.4,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],

          // ── Financial Capacity summary ───────────────────────────────────
          const SizedBox(height: 16),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.backgroundLight,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: AppColors.borderLight),
            ),
            child: Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: CategoryColors.forRiskCategory(
                      profile.capacityCategory == 'insufficient_data'
                          ? 'Not assessed'
                          : profile.capacityCategory,
                    ).withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(
                    Icons.account_balance_outlined,
                    size: 20,
                    color: CategoryColors.forRiskCategory(
                      profile.capacityCategory == 'insufficient_data'
                          ? 'Not assessed'
                          : profile.capacityCategory,
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Financial Capacity',
                        style: TextStyle(
                          fontSize: 11,
                          color: AppColors.textMuted,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        profile.capacityCategory == 'insufficient_data'
                            ? 'Not assessed'
                            : profile.capacityCategory,
                        style: TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: CategoryColors.forRiskCategory(
                            profile.capacityCategory == 'insufficient_data'
                                ? 'Not assessed'
                                : profile.capacityCategory,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                Text(
                  profile.capacityScore != null
                      ? 'Score: ${profile.capacityScore!.toStringAsFixed(1)}'
                      : 'Not assessed',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: Colors.grey.shade700,
                  ),
                ),
              ],
            ),
          ),

          // ── Expandable Factor Breakdown ──────────────────────────────────
          if (_isExpanded) ...[
            const SizedBox(height: 16),
            const Divider(),
            const SizedBox(height: 10),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Capacity Factor Breakdown',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimaryLight,
                  ),
                ),
                Text(
                  'Source',
                  style: TextStyle(fontSize: 11, color: AppColors.textMuted),
                ),
              ],
            ),
            const SizedBox(height: 10),
            _buildFactorRow(
              'Income Stability',
              profile.factorBreakdown.incomeStability,
              Icons.trending_up_rounded,
              profile.dataSource['income_stability'] ?? 'declared',
            ),
            _buildFactorRow(
              'Savings Buffer',
              profile.factorBreakdown.savingsBuffer,
              Icons.savings_outlined,
              profile.dataSource['savings_buffer'] ?? 'declared',
            ),
            _buildFactorRow(
              'Expense Ratio',
              profile.factorBreakdown.expenseRatio,
              Icons.pie_chart_outline_rounded,
              profile.dataSource['expense_ratio'] ?? 'declared',
            ),
            _buildFactorRow(
              'Debt Ratio',
              profile.factorBreakdown.debtRatio,
              Icons.account_balance_wallet_outlined,
              profile.dataSource['debt_ratio'] ?? 'declared',
            ),
            const SizedBox(height: 12),
            Center(
              child: TextButton.icon(
                onPressed: () async {
                  await context.push('/risk-questionnaire');
                  if (context.mounted) {
                    ref.read(riskProfileProvider.notifier).loadProfile();
                  }
                },
                icon: const Icon(Icons.refresh_rounded, size: 16),
                label: const Text('Retake Assessment'),
                style: TextButton.styleFrom(
                  foregroundColor: AppColors.primary,
                  textStyle: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildFactorRow(
      String label, String factorValue, IconData icon, String source) {
    final color = CategoryColors.forRiskCategory(factorValue);
    final displayValue =
        factorValue == 'insufficient_data' ? 'Incomplete' : factorValue;

    final isStatement = source.toLowerCase() == 'statements';

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          Icon(icon, size: 16, color: AppColors.textMuted),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              label,
              style: TextStyle(
                fontSize: 12,
                color: Colors.grey.shade700,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
            decoration: BoxDecoration(
              color: isStatement ? Colors.teal.shade50 : Colors.indigo.shade50,
              borderRadius: BorderRadius.circular(4),
            ),
            child: Text(
              source.toUpperCase(),
              style: TextStyle(
                fontSize: 8,
                fontWeight: FontWeight.w800,
                color:
                    isStatement ? Colors.teal.shade800 : Colors.indigo.shade800,
              ),
            ),
          ),
          const SizedBox(width: 8),
          Text(
            displayValue,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../models/loan_assessment.dart';
import '../models/loan_repayment.dart';
import '../providers/loan_recommendation_provider.dart';
import '../widgets/capacity_calculation_details.dart';
import '../widgets/loan_scenario_card.dart';
import '../widgets/loan_tenure_comparison.dart';

class LoanAssessmentScreen extends ConsumerStatefulWidget {
  const LoanAssessmentScreen({super.key, this.productTerms});

  final Map<String, dynamic>? productTerms;

  @override
  ConsumerState<LoanAssessmentScreen> createState() =>
      _LoanAssessmentScreenState();
}

class _LoanAssessmentScreenState extends ConsumerState<LoanAssessmentScreen> {
  static const _exampleTerms = LoanTerms(
    amount: 900000,
    annualRate: 10,
    months: 60,
  );

  LoanTerms? _terms;
  bool _useExample = false;
  Map<String, dynamic>? _lastParams;
  RecommendedScheme? _scheme;

  @override
  void initState() {
    super.initState();
    final terms = widget.productTerms;
    if (terms == null) return;
    final scheme = _scheme = RecommendedScheme.fromJson(terms);
    _terms = LoanTerms.fromJson({
      ...terms,
      'annual_interest_rate': scheme.assessmentRate,
    });
  }

  void _updateTerms(LoanTerms? terms) {
    setState(() {
      _terms = terms;
      _lastParams = null;
    });
  }

  void _assessAffordability() {
    final terms = _terms;
    if (terms == null) return;

    FocusScope.of(context).unfocus();
    setState(() => _lastParams = {
          ...terms.toJson(),
          if (_scheme?.hasRateRange == true)
            'annual_interest_rate_min': _scheme!.minRate,
        });
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final scheme = _scheme;

    return Scaffold(
      backgroundColor: AppColors.backgroundLight, // Clean light background
      appBar: AppBar(
        title: Text(
          'Loan Assessment',
          style: textTheme.headlineSmall?.copyWith(
            fontWeight: FontWeight.w800,
            letterSpacing: -0.5,
          ),
        ),
        centerTitle: false,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        leading: IconButton(
          tooltip: MaterialLocalizations.of(context).backButtonTooltip,
          icon: Icon(Icons.arrow_back_ios_new_rounded,
              size: 20, color: Colors.grey.shade700),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: SingleChildScrollView(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(scheme?.productName ?? 'Check Affordability',
                  style: textTheme.titleLarge),
              if (scheme != null) ...[
                Text(scheme.institution, style: textTheme.titleMedium),
                Text(scheme.rateLabel),
                Text(switch (scheme) {
                  RecommendedScheme(hasRateRange: true) =>
                    'Compare both monthly instalments. Affordability is assessed at the upper rate.',
                  RecommendedScheme(assessmentRate: null) =>
                    'Enter an illustrative annual rate. The estimate will use your assumption.',
                  RecommendedScheme(startingRate: true) =>
                    'The published starting rate gives a starting estimate. Your offered rate may be higher.',
                  _ =>
                    'Check the monthly instalment against your income and expenses.',
                }),
              ] else
                TextButton(
                  onPressed: () => setState(() {
                    _useExample = !_useExample;
                    _terms = _useExample ? _exampleTerms : null;
                    _lastParams = null;
                  }),
                  child: Text(_useExample ? 'Clear example' : 'Use example'),
                ),
              const SizedBox(height: 12),
              LoanScenarioCard(
                key: ValueKey(_useExample),
                initialTerms: _useExample ? _exampleTerms : null,
                initialAmount:
                    (widget.productTerms?['loan_amount'] as num?)?.toDouble(),
                initialRate: scheme?.assessmentRate,
                initialMonths: widget.productTerms?['tenure_months'] as int?,
                readOnlyRate: scheme?.assessmentRate != null,
                onTermsChanged: _updateTerms,
                showInstallmentBreakdown: true,
              ),
              if (_terms case final terms?) ...[
                const SizedBox(height: 12),
                LoanTenureComparison(repayment: LoanRepayment(terms)),
              ],
              const SizedBox(height: 16),
              FilledButton(
                onPressed: _terms == null ? null : _assessAffordability,
                child: const Text('Assess Affordability'),
              ),
              if (_lastParams != null) ...[
                const SizedBox(height: 24),
                _buildAssessmentResult(),
              ],
              const SizedBox(height: 40),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildAssessmentResult() {
    final resultAsync = ref.watch(loanAssessmentProvider(_lastParams!));

    return resultAsync.when(
      data: (result) {
        if (result == null) return const SizedBox.shrink();

        final emi = result.emi;
        final estimate = switch ((emi, _scheme)) {
          (null, _) => '',
          (final amount?, null) =>
            'Your estimated EMI is ${formatINR(amount)}.',
          (final amount?, final scheme?) =>
            '${scheme.emiLabel}: ${scheme.formatEmi(amount, result.emiAtMinRate)}.',
        };
        final evidence = result.evidence;
        final calculation = result.calculation;
        final figures =
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (_scheme?.hasRateRange == true)
            Text(
                'Monthly figures use the EMI at the upper published rate of ${_scheme!.maxRate}%.'),
          _buildStatRow('Total monthly EMI', evidence?.totalMonthlyEmi,
              isBold: true),
          const Text('Existing monthly EMIs + proposed EMI'),
          _buildStatRow(
              'Remaining additional EMI capacity', evidence?.remainingCapacity,
              isBold: true),
          const Text('Current additional EMI capacity − proposed EMI'),
          _buildStatRow(
              'Estimated cash left after recorded outflows and the new EMI',
              evidence?.cashAfterLoan,
              isBold: true),
          const Text(
              'Average recorded credits − all recorded debits − proposed EMI. Recorded debits already include existing EMIs.'),
          if ((evidence?.cashAfterLoan ?? 0) < 0)
            const Text(
                'Your observed cash flow would run a monthly shortfall with this loan.'),
          if (calculation != null) CapacityCalculationDetails(calculation),
          const SizedBox(height: 12),
          const Text(
              'Lender eligibility still needs a verified credit history, employment and income documents, and the lender’s product checks.'),
        ]);
        if (result.isInsufficientData) {
          return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _buildInfoCard(
                  title: 'Insufficient Data',
                  content: [
                    if (estimate.isNotEmpty) estimate,
                    result.message ?? result.disclaimer
                  ].join('\n\n'),
                  icon: Icons.info_outline_rounded,
                  color: Colors.blue.shade700,
                ),
                figures
              ]);
        }

        final isRecommended = result.verdict == 'recommended';
        final isCaution = result.verdict == 'consider_with_caution';

        final priorityColor = isRecommended
            ? const Color(0xFF27AE60) // Clean Green
            : isCaution
                ? const Color(0xFFF2994A) // Clean Orange
                : const Color(0xFFFF6B6B); // Clean Red

        final title = isRecommended
            ? 'Looks Affordable'
            : isCaution
                ? 'Proceed with Caution'
                : 'Not Recommended';

        final icon = isRecommended
            ? Icons.check_circle_rounded
            : isCaution
                ? Icons.warning_amber_rounded
                : Icons.cancel_rounded;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildInfoCard(
              title: title,
              content: estimate,
              icon: icon,
              color: priorityColor,
            ),
            const SizedBox(height: 16),
            figures,
            // ── Framing hint (subordinate tonal context) ──────────────
            if (result.framing != null) ...[
              const SizedBox(height: 12),
              _buildFramingHint(result.framing!),
            ],
            const SizedBox(height: 24),
            if (evidence != null)
              _buildEvidenceExpansion(evidence, calculation),
            const SizedBox(height: 24),

            // Modern Info Banner
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: AppColors.surfaceSubtle,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: AppColors.borderLight),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(Icons.info_outline_rounded,
                      size: 20, color: AppColors.textMuted),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      result.disclaimer,
                      style: const TextStyle(
                        fontSize: 13,
                        color: AppColors.textSecondaryLight,
                        height: 1.4,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        );
      },
      loading: () => const Center(
        child: Padding(
          padding: EdgeInsets.all(32),
          child: CircularProgressIndicator(
              strokeWidth: 3, color: AppColors.primary),
        ),
      ),
      error: (err, stack) => _buildInfoCard(
        title: 'Error',
        content: err.toString(),
        icon: Icons.error_outline_rounded,
        color: AppColors.error,
      ),
    );
  }

  Widget _buildInfoCard({
    required String title,
    required String content,
    required IconData icon,
    required Color color,
  }) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.05),
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: color.withValues(alpha: 0.2), width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: color.withValues(alpha: 0.15),
                  shape: BoxShape.circle,
                ),
                child: Icon(icon, color: color, size: 24),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Text(
                  title,
                  style: TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                    color: color,
                    letterSpacing: -0.3,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Text(
            content,
            style: TextStyle(
              fontSize: 15,
              color: Colors.grey.shade800,
              height: 1.5,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEvidenceExpansion(
      EvidenceOut evidence, CapacityCalculation? calculation) {
    return Material(
      color: Colors.white,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(24),
        side: const BorderSide(color: AppColors.surfaceSubtle, width: 1.5),
      ),
      clipBehavior: Clip.antiAlias,
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          iconColor: AppColors.primary,
          collapsedIconColor: AppColors.textMuted,
          tilePadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 8),
          title: const Text(
            'Show the Numbers',
            style: TextStyle(
              fontWeight: FontWeight.w700,
              fontSize: 16,
              color: AppColors.textPrimaryLight,
            ),
          ),
          childrenPadding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
          children: [
            if (calculation != null && evidence.cautionFoirLimit != null)
              Text(
                  'The test divides fixed obligations plus the proposed EMI by detected income. '
                  'Up to ${(100 * calculation.targetFoir).toStringAsFixed(0)}% looks affordable. '
                  'Above that, up to ${(100 * evidence.cautionFoirLimit!).toStringAsFixed(0)}% calls for caution. '
                  'A higher ratio or a shortfall after essential expenses and obligations gives an unfavourable estimate.'),
            _buildStatRow(
                'Reliable Monthly Income', evidence.monthlyReliableIncome),
            _buildStatRow('Existing Fixed Obligations',
                evidence.existingFixedObligations),
            _buildStatRow(
                'Essential Monthly Expenses', evidence.essentialExpense),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Divider(color: AppColors.surfaceSubtle, height: 1),
            ),
            _buildStatRow('Hypothetical New EMI', evidence.hypotheticalEmi,
                isBold: true),
            _buildStatRow(
              'Income after fixed obligations, essential expenses and proposed EMI',
              evidence.disposableIncomeAfterLoan,
              isBold: true,
              valueColor: evidence.disposableIncomeAfterLoan < 0
                  ? AppColors.error
                  : const Color(0xFF27AE60),
            ),
            if (evidence.foir != null) ...[
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Expanded(
                    child: Text(
                      'FOIR (Fixed Obligation to Income)',
                      style: TextStyle(
                        fontSize: 14,
                        color: AppColors.textSecondaryLight,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: AppColors.surfaceSubtle,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      '${(evidence.foir! * 100).toStringAsFixed(1)}%',
                      style: TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w800,
                        color: Colors.grey.shade800,
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
                    ),
                  ),
                ],
              ),
            ]
          ],
        ),
      ),
    );
  }

  Widget _buildStatRow(String label, double? value,
      {bool isBold = false, Color? valueColor}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Text(
              label,
              style: TextStyle(
                fontSize: 14,
                color: isBold
                    ? AppColors.textPrimaryLight
                    : AppColors.textSecondaryLight,
                fontWeight: isBold ? FontWeight.w700 : FontWeight.w500,
              ),
            ),
          ),
          const SizedBox(width: 12),
          Text(
            value == null ? 'Unavailable' : formatINR(value),
            style: TextStyle(
              fontSize: 15,
              fontWeight: isBold ? FontWeight.w800 : FontWeight.w600,
              color: valueColor ?? AppColors.textPrimaryLight,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }

  /// Renders the framing hint as subordinate supporting text below the
  /// verdict card, plus an optional prompt to complete the risk profile.
  Widget _buildFramingHint(FramingOut framing) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Framing hint — visually subordinate (smaller, muted)
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: BoxDecoration(
            color: AppColors.backgroundLight,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: AppColors.borderLight, width: 1),
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(
                Icons.tune_rounded,
                size: 16,
                color: AppColors.textMuted,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  framing.framingHint,
                  style: const TextStyle(
                    fontSize: 12.5,
                    color: AppColors.textSecondaryLight,
                    height: 1.5,
                    fontWeight: FontWeight.w400,
                    fontStyle: FontStyle.italic,
                  ),
                ),
              ),
            ],
          ),
        ),
        // Risk profile prompt — only when profile not available
        if (framing.riskProfileAvailable == false) ...[
          const SizedBox(height: 10),
          InkWell(
            onTap: () => context.push('/risk-questionnaire'),
            borderRadius: BorderRadius.circular(12),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: BoxDecoration(
                color: AppColors.accent.withValues(alpha: 0.06),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: AppColors.accent.withValues(alpha: 0.2),
                  width: 1,
                ),
              ),
              child: const Row(
                children: [
                  Icon(
                    Icons.person_outline_rounded,
                    size: 18,
                    color: AppColors.accent,
                  ),
                  SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'Complete your risk profile for more personalized guidance',
                      style: TextStyle(
                        fontSize: 13,
                        color: AppColors.accent,
                        fontWeight: FontWeight.w600,
                        height: 1.3,
                      ),
                    ),
                  ),
                  Icon(
                    Icons.chevron_right_rounded,
                    size: 20,
                    color: AppColors.accent,
                  ),
                ],
              ),
            ),
          ),
        ],
      ],
    );
  }
}

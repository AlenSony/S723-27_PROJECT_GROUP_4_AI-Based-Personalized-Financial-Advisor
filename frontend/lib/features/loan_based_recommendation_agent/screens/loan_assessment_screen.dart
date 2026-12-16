import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../providers/loan_recommendation_provider.dart';
import '../models/loan_assessment.dart';
import '../widgets/capacity_calculation_details.dart';

class LoanAssessmentScreen extends ConsumerStatefulWidget {
  const LoanAssessmentScreen({super.key, this.productTerms});

  final Map<String, dynamic>? productTerms;

  @override
  ConsumerState<LoanAssessmentScreen> createState() => _LoanAssessmentScreenState();
}

class _LoanAssessmentScreenState extends ConsumerState<LoanAssessmentScreen> {
  final _formKey = GlobalKey<FormState>();
  final _amountController = TextEditingController();
  final _rateController = TextEditingController();
  final _tenureController = TextEditingController();

  Map<String, dynamic>? _lastParams;
  RecommendedScheme? _scheme;

  @override
  void initState() {
    super.initState();
    final terms = widget.productTerms;
    if (terms == null) return;
    final scheme = _scheme = RecommendedScheme.fromJson(terms);
    _amountController.text = terms['loan_amount']?.toString() ?? '';
    _tenureController.text = terms['tenure_months']?.toString() ?? '';
    _rateController.text = scheme.assessmentRate?.toString() ?? '';
  }

  @override
  void dispose() {
    _amountController.dispose();
    _rateController.dispose();
    _tenureController.dispose();
    super.dispose();
  }

  void _submitForm() {
    if (_formKey.currentState?.validate() ?? false) {
      FocusScope.of(context).unfocus();
      setState(() {
        _lastParams = {
          'loan_amount': double.parse(_amountController.text),
          'annual_interest_rate': double.parse(_rateController.text),
          if (_scheme?.hasRateRange == true) 'annual_interest_rate_min': _scheme!.minRate,
          'tenure_months': int.parse(_tenureController.text),
        };
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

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
          icon: Icon(Icons.arrow_back_ios_new_rounded, size: 20, color: Colors.grey.shade700),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: SingleChildScrollView(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildInputForm(textTheme),
              const SizedBox(height: 32),
              if (_lastParams != null) _buildAssessmentResult(),
              const SizedBox(height: 40),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildInputForm(TextTheme textTheme) {
    final scheme = _scheme;
    // Shared input decoration
    final inputDecoration = InputDecoration(
      filled: true,
      fillColor: AppColors.backgroundLight,
      contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 18),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: BorderSide(color: AppColors.borderLight),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: BorderSide(color: AppColors.borderLight),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: const BorderSide(color: AppColors.primary, width: 1.5),
      ),
      errorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: BorderSide(color: AppColors.error.withValues(alpha: 0.5)),
      ),
      labelStyle: TextStyle(color: AppColors.textMuted, fontSize: 14),
      floatingLabelStyle: const TextStyle(
        color: AppColors.primary, 
        fontSize: 14, 
        fontWeight: FontWeight.w600,
      ),
    );

    return Container(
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
      child: Form(
        key: _formKey,
        onChanged: () {
          if (_lastParams != null) setState(() => _lastParams = null);
        },
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              scheme?.productName ?? 'Check Affordability',
              style: textTheme.titleLarge?.copyWith(
                fontWeight: FontWeight.w800,
                color: AppColors.textPrimaryLight,
                letterSpacing: -0.5,
              ),
            ),
            const SizedBox(height: 8),
            if (scheme != null) ...[
              Text(scheme.institution, style: textTheme.titleMedium),
              Text(scheme.rateLabel),
            ],
            Text(
              switch (scheme) {
                null => 'Enter loan details to see if you can comfortably afford it based on your actual income and expenses.',
                RecommendedScheme(hasRateRange: true) => 'Compare both monthly instalments. Affordability is assessed at the upper rate.',
                RecommendedScheme(assessmentRate: null) => 'Enter an illustrative annual rate. The estimate will use your assumption.',
                RecommendedScheme(startingRate: true) => 'The published starting rate gives a starting estimate. Your offered rate may be higher.',
                _ => 'Check the monthly instalment against your income and expenses.',
              },
              style: textTheme.bodyMedium?.copyWith(
                color: AppColors.textSecondaryLight,
                height: 1.4,
                fontSize: 14,
              ),
            ),
            const SizedBox(height: 28),
            
            // Loan Amount
            TextFormField(
              controller: _amountController,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              style: _inputTextStyle(),
              decoration: inputDecoration.copyWith(
                labelText: 'Loan Amount',
                prefixIcon: _buildInputIcon(Icons.currency_rupee_rounded),
              ),
              validator: (val) {
                if (val == null || val.isEmpty) return 'Required';
                if (double.tryParse(val)?.isFinite != true) return 'Invalid number';
                if (double.parse(val) <= 0) return 'Must be positive';
                return null;
              },
            ),
            const SizedBox(height: 16),
            
            // Rate and Tenure Row
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: TextFormField(
                    controller: _rateController,
                    readOnly: scheme?.assessmentRate != null,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true),
                    style: _inputTextStyle(),
                    decoration: inputDecoration.copyWith(
                      labelText: switch (scheme) {
                        null => 'Interest Rate (% p.a.)',
                        RecommendedScheme(assessmentRate: null) => 'Your illustrative rate (% p.a.)',
                        RecommendedScheme(hasRateRange: true) => 'Upper rate (% p.a.)',
                        _ => 'Published rate (% p.a.)',
                      },
                      prefixIcon: _buildInputIcon(Icons.percent_rounded),
                    ),
                    validator: (val) {
                      if (val == null || val.isEmpty) return 'Required';
                      if (double.tryParse(val)?.isFinite != true) return 'Invalid number';
                      if (double.parse(val) < 0) return 'Cannot be negative';
                      return null;
                    },
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: TextFormField(
                    controller: _tenureController,
                    keyboardType: TextInputType.number,
                    style: _inputTextStyle(),
                    decoration: inputDecoration.copyWith(
                      labelText: 'Tenure (Months)',
                      prefixIcon: _buildInputIcon(Icons.calendar_month_rounded),
                    ),
                    validator: (val) {
                      if (val == null || val.isEmpty) return 'Required';
                      if (int.tryParse(val) == null) return 'Invalid number';
                      if (int.parse(val) <= 0) return 'Must be positive';
                      return null;
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: 32),
            
            // Submit Button
            SizedBox(
              width: double.infinity,
              height: 56,
              child: FilledButton(
                onPressed: _submitForm,
                style: FilledButton.styleFrom(
                  backgroundColor: AppColors.primary,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(16),
                  ),
                ),
                child: const Text(
                  'Assess Affordability',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.3,
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  TextStyle _inputTextStyle() {
    return TextStyle(
      fontSize: 15,
      fontWeight: FontWeight.w600,
      color: WidgetStateColor.resolveWith((Set<WidgetState> states) {
        if (states.contains(WidgetState.focused)) {
          return AppColors.primary;
        }
        return AppColors.textPrimaryLight;
      }),
    );
  }

  Widget _buildInputIcon(IconData icon) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Icon(icon, size: 22, color: AppColors.textMuted),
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
          (final amount?, null) => 'Your estimated EMI is ${formatINR(amount)}.',
          (final amount?, final scheme?) =>
            '${scheme.emiLabel}: ${scheme.formatEmi(amount, result.emiAtMinRate)}.',
        };
        final evidence = result.evidence;
        final calculation = result.calculation;
        final figures = Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (_scheme?.hasRateRange == true)
            Text('Monthly figures use the EMI at the upper published rate of ${_scheme!.maxRate}%.'),
          _buildStatRow('Total monthly EMI', evidence?.totalMonthlyEmi, isBold: true),
          const Text('Existing monthly EMIs + proposed EMI'),
          _buildStatRow('Remaining additional EMI capacity', evidence?.remainingCapacity, isBold: true),
          const Text('Current additional EMI capacity − proposed EMI'),
          _buildStatRow('Estimated cash left after recorded outflows and the new EMI', evidence?.cashAfterLoan, isBold: true),
          const Text('Average recorded credits − all recorded debits − proposed EMI. Recorded debits already include existing EMIs.'),
          if ((evidence?.cashAfterLoan ?? 0) < 0)
            const Text('Your observed cash flow would run a monthly shortfall with this loan.'),
          if (calculation != null) CapacityCalculationDetails(calculation),
          const SizedBox(height: 12),
          const Text('Lender eligibility still needs a verified credit history, employment and income documents, and the lender’s product checks.'),
        ]);
        if (result.isInsufficientData) {
          return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [_buildInfoCard(
            title: 'Insufficient Data',
            content: [if (estimate.isNotEmpty) estimate, result.message ?? result.disclaimer].join('\n\n'),
            icon: Icons.info_outline_rounded,
            color: Colors.blue.shade700,
          ), figures]);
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
              title: 'Estimated affordability · $title',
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
            if (evidence != null) _buildEvidenceExpansion(evidence, calculation),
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
                  Icon(Icons.info_outline_rounded, size: 20, color: AppColors.textMuted),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      result.disclaimer,
                      style: TextStyle(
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
          child: CircularProgressIndicator(strokeWidth: 3, color: AppColors.primary),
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

  Widget _buildEvidenceExpansion(EvidenceOut evidence, CapacityCalculation? calculation) {
    return Material(
      color: Colors.white,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(24),
        side: BorderSide(color: AppColors.surfaceSubtle, width: 1.5),
      ),
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          iconColor: AppColors.primary,
          collapsedIconColor: AppColors.textMuted,
          tilePadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 8),
          title: const Text(
            'Affordability test',
            style: TextStyle(
              fontWeight: FontWeight.w700, 
              fontSize: 16,
              color: AppColors.textPrimaryLight,
            ),
          ),
          childrenPadding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
          children: [
            if (calculation != null && evidence.cautionFoirLimit != null)
              Text('The test divides fixed obligations plus the proposed EMI by detected income. '
                'Up to ${(100 * calculation.targetFoir).toStringAsFixed(0)}% looks affordable. '
                'Above that, up to ${(100 * evidence.cautionFoirLimit!).toStringAsFixed(0)}% calls for caution. '
                'A higher ratio or a shortfall after essential expenses and obligations gives an unfavourable estimate.'),
            _buildStatRow('Reliable Monthly Income', evidence.monthlyReliableIncome),
            _buildStatRow('Existing Fixed Obligations', evidence.existingFixedObligations),
            _buildStatRow('Essential Monthly Expenses', evidence.essentialExpense),
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 16),
              child: Divider(color: AppColors.surfaceSubtle, height: 1),
            ),
            _buildStatRow('Hypothetical New EMI', evidence.hypotheticalEmi, isBold: true),
            _buildStatRow(
              'Income after fixed obligations, essential expenses and proposed EMI',
              evidence.disposableIncomeAfterLoan,
              isBold: true, 
              valueColor: evidence.disposableIncomeAfterLoan < 0 ? AppColors.error : const Color(0xFF27AE60),
            ),
            if (evidence.foir != null) ...[
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(child: Text(
                    'FOIR (Fixed Obligation to Income)',
                    style: TextStyle(
                      fontSize: 14,
                      color: AppColors.textSecondaryLight,
                      fontWeight: FontWeight.w500,
                    ),
                  )),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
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

  Widget _buildStatRow(String label, double? value, {bool isBold = false, Color? valueColor}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(child: Text(
            label,
            style: TextStyle(
              fontSize: 14,
              color: isBold ? AppColors.textPrimaryLight : AppColors.textSecondaryLight,
              fontWeight: isBold ? FontWeight.w700 : FontWeight.w500,
            ),
          )),
          const SizedBox(width: 8),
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
  Widget _buildFramingHint(dynamic framing) {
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
              Icon(
                Icons.tune_rounded,
                size: 16,
                color: AppColors.textMuted,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  framing.framingHint,
                  style: TextStyle(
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

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../providers/loan_recommendation_provider.dart';

class LoanAssessmentScreen extends ConsumerStatefulWidget {
  const LoanAssessmentScreen({super.key});

  @override
  ConsumerState<LoanAssessmentScreen> createState() => _LoanAssessmentScreenState();
}

class _LoanAssessmentScreenState extends ConsumerState<LoanAssessmentScreen> {
  final _formKey = GlobalKey<FormState>();
  final _amountController = TextEditingController();
  final _rateController = TextEditingController();
  final _tenureController = TextEditingController();

  Map<String, dynamic>? _lastParams;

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
          'tenure_months': int.parse(_tenureController.text),
        };
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      appBar: AppBar(
        title: const Text('Loan Assessment'),
        backgroundColor: Theme.of(context).colorScheme.surface,
        elevation: 0,
      ),
      body: SingleChildScrollView(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildInputForm(),
              const SizedBox(height: 24),
              if (_lastParams != null) _buildAssessmentResult(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildInputForm() {
    return Card(
      elevation: 0,
      color: Theme.of(context).colorScheme.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Theme.of(context).dividerTheme.color ?? AppColors.borderLight),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Check Affordability',
                style: Theme.of(context).textTheme.titleLarge?.copyWith(
                      fontWeight: FontWeight.bold,
                    ),
              ),
              const SizedBox(height: 8),
              Text(
                'Enter loan details to see if you can comfortably afford it based on your actual income and expenses.',
                style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: Theme.of(context).textTheme.bodyMedium?.color ?? AppColors.textSecondaryLight,
                    ),
              ),
              const SizedBox(height: 20),
              TextFormField(
                controller: _amountController,
                decoration: const InputDecoration(
                  labelText: 'Loan Amount (₹)',
                  border: OutlineInputBorder(),
                  prefixIcon: Icon(Icons.currency_rupee),
                ),
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                validator: (val) {
                  if (val == null || val.isEmpty) return 'Required';
                  if (double.tryParse(val) == null) return 'Invalid number';
                  if (double.parse(val) <= 0) return 'Must be positive';
                  return null;
                },
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: TextFormField(
                      controller: _rateController,
                      decoration: const InputDecoration(
                        labelText: 'Interest Rate (% p.a.)',
                        border: OutlineInputBorder(),
                        prefixIcon: Icon(Icons.percent),
                      ),
                      keyboardType: const TextInputType.numberWithOptions(decimal: true),
                      validator: (val) {
                        if (val == null || val.isEmpty) return 'Required';
                        if (double.tryParse(val) == null) return 'Invalid number';
                        if (double.parse(val) < 0) return 'Cannot be negative';
                        return null;
                      },
                    ),
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: TextFormField(
                      controller: _tenureController,
                      decoration: const InputDecoration(
                        labelText: 'Tenure (Months)',
                        border: OutlineInputBorder(),
                        prefixIcon: Icon(Icons.calendar_month),
                      ),
                      keyboardType: TextInputType.number,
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
              const SizedBox(height: 20),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: _submitForm,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(vertical: 16),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                  child: const Text('Assess Affordability'),
                ),
              ),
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

        if (result.isInsufficientData) {
          return _buildInfoCard(
            title: 'Insufficient Data',
            content: result.disclaimer, // Holds message
            icon: Icons.info_outline,
            color: Theme.of(context).textTheme.bodyMedium?.color ?? AppColors.textSecondaryLight,
          );
        }

        final isRecommended = result.verdict == 'recommended';
        final isCaution = result.verdict == 'consider_with_caution';

        final priorityColor = isRecommended
            ? CategoryColors.forPriority('low') // Green
            : isCaution
                ? CategoryColors.forPriority('medium') // Orange
                : CategoryColors.forPriority('high'); // Red

        final title = isRecommended
            ? 'Looks Affordable'
            : isCaution
                ? 'Proceed with Caution'
                : 'Not Recommended';

        final icon = isRecommended
            ? Icons.check_circle
            : isCaution
                ? Icons.warning_amber
                : Icons.cancel;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildInfoCard(
              title: title,
              content: 'Your estimated EMI is ₹${result.emi.toStringAsFixed(0)}.\n\n'
                  'Based on your reliable income and existing obligations, this loan is $title.',
              icon: icon,
              color: priorityColor,
            ),
            const SizedBox(height: 16),
            _buildEvidenceExpansion(result.evidence!),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.surface,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: Theme.of(context).dividerTheme.color ?? AppColors.borderLight),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.info_outline, size: 20, color: Theme.of(context).textTheme.bodyMedium?.color ?? AppColors.textSecondaryLight),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      result.disclaimer,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: Theme.of(context).textTheme.bodyMedium?.color ?? AppColors.textSecondaryLight,
                          ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        );
      },
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (err, stack) => _buildInfoCard(
        title: 'Error',
        content: err.toString(),
        icon: Icons.error_outline,
        color: Theme.of(context).colorScheme.error,
      ),
    );
  }

  Widget _buildInfoCard({
    required String title,
    required String content,
    required IconData icon,
    required Color color,
  }) {
    return Card(
      elevation: 0,
      color: color.withValues(alpha: 0.1),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: color.withValues(alpha: 0.5)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, color: color),
                const SizedBox(width: 8),
                Text(
                  title,
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(
                        fontWeight: FontWeight.bold,
                        color: color,
                      ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              content,
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                    color: Theme.of(context).textTheme.bodyLarge?.color ?? AppColors.textPrimaryLight,
                    height: 1.5,
                  ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildEvidenceExpansion(dynamic evidence) {
    return Card(
      elevation: 0,
      color: Theme.of(context).colorScheme.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Theme.of(context).dividerTheme.color ?? AppColors.borderLight),
      ),
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          title: const Text(
            'Show the Numbers',
            style: TextStyle(fontWeight: FontWeight.bold),
          ),
          childrenPadding: const EdgeInsets.all(20).copyWith(top: 0),
          children: [
            _buildStatRow('Reliable Monthly Income', evidence.monthlyReliableIncome),
            _buildStatRow('Existing Fixed Obligations', evidence.existingFixedObligations),
            _buildStatRow('Essential Monthly Expenses', evidence.essentialExpense),
            const Divider(height: 24),
            _buildStatRow('Hypothetical New EMI', evidence.hypotheticalEmi, isBold: true),
            _buildStatRow('Disposable Income After Loan', evidence.disposableIncomeAfterLoan,
                isBold: true, valueColor: evidence.disposableIncomeAfterLoan < 0 ? Theme.of(context).colorScheme.error : AppColors.success),
            if (evidence.foir != null) ...[
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    'FOIR (Fixed Obligation to Income Ratio)',
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  Text(
                    '${(evidence.foir! * 100).toStringAsFixed(1)}%',
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                          fontWeight: FontWeight.bold,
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

  Widget _buildStatRow(String label, double value, {bool isBold = false, Color? valueColor}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  fontWeight: isBold ? FontWeight.bold : FontWeight.normal,
                ),
          ),
          Text(
            '₹${value.toStringAsFixed(0)}',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  fontWeight: isBold ? FontWeight.bold : FontWeight.normal,
                  color: valueColor ?? (Theme.of(context).textTheme.bodyLarge?.color ?? AppColors.textPrimaryLight),
                ),
          ),
        ],
      ),
    );
  }
}

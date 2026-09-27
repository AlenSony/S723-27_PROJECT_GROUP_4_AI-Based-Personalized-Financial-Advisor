import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../providers/loan_recommendation_provider.dart';

class LoanCapacitySummary extends ConsumerWidget {
  const LoanCapacitySummary({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final capacityAsyncValue = ref.watch(loanCapacityProvider);

    return capacityAsyncValue.when(
      data: (capacity) {
        if (capacity == null) return const SizedBox.shrink();

        if (capacity.isInsufficientData) {
          return _buildCard(
            context,
            title: 'Borrowing Capacity',
            content: Text(
              capacity.disclaimer, // Usually holds the insufficient data message here
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                    color: Theme.of(context).textTheme.bodyMedium?.color ?? AppColors.textSecondaryLight,
                  ),
            ),
            isInsufficient: true,
          );
        }

        // Find the 36-month scenario for a typical display
        final targetScenario = capacity.scenarios.firstWhere(
          (s) => s.tenureMonths == 36,
          orElse: () => capacity.scenarios.isNotEmpty ? capacity.scenarios.first : capacity.scenarios[0],
        );

        return _buildCard(
          context,
          title: 'Borrowing Capacity',
          content: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              RichText(
                text: TextSpan(
                  style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                        color: Theme.of(context).textTheme.bodyLarge?.color ?? AppColors.textPrimaryLight,
                        height: 1.5,
                      ),
                  children: [
                    const TextSpan(text: 'Based on your income and fixed obligations, you could safely take on an EMI of up to '),
                    TextSpan(
                      text: formatINR(targetScenario.maxSafeEmi),
                      style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.primary),
                    ),
                    const TextSpan(text: '.\n\nAt an illustrative rate of '),
                    TextSpan(
                      text: '${targetScenario.annualInterestRate.toStringAsFixed(1)}%',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                    TextSpan(text: ' over ${targetScenario.tenureMonths} months, this equals a safe loan amount of '),
                    TextSpan(
                      text: formatINR(targetScenario.maxSafePrincipal),
                      style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.primary),
                    ),
                    const TextSpan(text: '.'),
                  ],
                ),
              ),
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
                        capacity.disclaimer,
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              color: Theme.of(context).textTheme.bodyMedium?.color ?? AppColors.textSecondaryLight,
                            ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          isInsufficient: false,
        );
      },
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (error, stack) => _buildCard(
        context,
        title: 'Borrowing Capacity',
        content: Text('Could not load capacity: $error'),
        isInsufficient: true,
      ),
    );
  }

  Widget _buildCard(
    BuildContext context, {
    required String title,
    required Widget content,
    required bool isInsufficient,
  }) {
    return Card(
      elevation: 0,
      color: Theme.of(context).colorScheme.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Theme.of(context).dividerTheme.color ?? AppColors.borderLight),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.account_balance_wallet, color: AppColors.primary),
                const SizedBox(width: 8),
                Text(
                  title,
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(
                        fontWeight: FontWeight.bold,
                      ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            content,
            if (!isInsufficient) ...[
              const SizedBox(height: 20),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: () => context.push('/loan-assessment'),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(vertical: 16),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                  child: const Text('Assess a Specific Loan'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

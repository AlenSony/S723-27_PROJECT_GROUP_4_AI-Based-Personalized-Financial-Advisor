import '../../dashboard/widgets/dashboard_panel.dart';
import '../../../core/widgets/section_frame.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/network/api_exceptions.dart';
import '../../../core/utils/currency_format.dart';
import '../../auth/providers/auth_provider.dart';
import '../providers/loan_recommendation_provider.dart';
import '../widgets/loan_capacity_summary.dart';
import '../widgets/loan_recommendation_footer.dart';
import '../widgets/loan_tenure_warning.dart';

class LoansScreen extends ConsumerStatefulWidget {
  const LoansScreen({super.key});

  @override
  ConsumerState<LoansScreen> createState() => _LoansScreenState();
}

class _LoansScreenState extends ConsumerState<LoansScreen> {
  // Search parameters for available loans
  String _selectedLoanType = 'all';
  double? _selectedAmount;
  int? _selectedTenure;
  bool _showRecommendations = false;
  String _selectedSort = 'cost';

  @override
  Widget build(BuildContext context) {
    return SectionFrame(
      title: 'Loans',
      eyebrow: 'Borrow with clarity',
      description: 'Compare products and track your repayments.',
      actions: [
        FilledButton.icon(
          onPressed: () => context.push('/loans/mine'),
          icon: const Icon(Icons.account_balance_wallet_outlined),
          label: const Text('My Loans'),
        ),
        OutlinedButton.icon(
          onPressed: () => context.push('/loans/review'),
          icon: const Icon(Icons.fact_check_outlined),
          label: const Text('Payments to Review'),
        ),
      ],
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Browse and compare loan products across verified banks and financial institutions.',
              style: TextStyle(
                  fontSize: 14,
                  color: AppColors.textSecondaryLight,
                  height: 1.4),
            ),
            const SizedBox(height: 20),
            const LoanCapacitySummary(),
            const SizedBox(height: 24),
            _buildSortControl(),
            const SizedBox(height: 16),
            _buildFilters(),
            const SizedBox(height: 12),
            FilledButton(
              onPressed: _selectedAmount == null || _selectedTenure == null
                  ? null
                  : () => setState(() => _showRecommendations = true),
              child: const Text('Check affordability'),
            ),
            if (_showRecommendations)
              TextButton(
                onPressed: () => setState(() => _showRecommendations = false),
                child: const Text('Browse all schemes'),
              ),
            const SizedBox(height: 20),
            _buildLoansList(),
            const SizedBox(height: 32),
          ],
        ),
      ),
    );
  }

  Widget _buildFilters() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: LayoutBuilder(builder: (context, constraints) {
        final fieldWidth = constraints.maxWidth < 640
            ? constraints.maxWidth
            : (constraints.maxWidth - 32) / 3;
        return Wrap(spacing: 16, runSpacing: 12, children: [
          SizedBox(
            width: fieldWidth,
            child: DropdownButtonHideUnderline(
              child: DropdownButton<String>(
                value: _selectedLoanType,
                isExpanded: true,
                icon: const Icon(Icons.keyboard_arrow_down_rounded, size: 20),
                style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textPrimaryLight,
                ),
                items: const [
                  DropdownMenuItem(value: 'all', child: Text('All Loans')),
                  DropdownMenuItem(
                      value: 'personal', child: Text('Personal Loan')),
                  DropdownMenuItem(value: 'home', child: Text('Home Loan')),
                  DropdownMenuItem(value: 'car', child: Text('Car Loan')),
                  DropdownMenuItem(
                      value: 'vehicle_two_wheeler',
                      child: Text('Two Wheeler Loan')),
                  DropdownMenuItem(
                      value: 'consumer_durable',
                      child: Text('Consumer Durable Loan')),
                  DropdownMenuItem(value: 'gold', child: Text('Gold Loan')),
                  DropdownMenuItem(
                      value: 'education', child: Text('Education Loan')),
                ],
                onChanged: (val) {
                  if (val != null) setState(() => _selectedLoanType = val);
                },
              ),
            ),
          ),
          SizedBox(
            width: fieldWidth,
            child: DropdownButtonHideUnderline(
              child: DropdownButton<double>(
                value: _selectedAmount,
                isExpanded: true,
                icon: const Icon(Icons.keyboard_arrow_down_rounded, size: 20),
                style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textPrimaryLight,
                ),
                items: [
                  const DropdownMenuItem(
                      value: null, child: Text('Choose amount')),
                  DropdownMenuItem(
                      value: 50000.0, child: Text(formatINR(50000))),
                  DropdownMenuItem(
                      value: 100000.0, child: Text(formatINR(100000))),
                  DropdownMenuItem(
                      value: 200000.0, child: Text(formatINR(200000))),
                  DropdownMenuItem(
                      value: 500000.0, child: Text(formatINR(500000))),
                  DropdownMenuItem(
                      value: 1000000.0, child: Text(formatINR(1000000))),
                  DropdownMenuItem(
                      value: 2500000.0, child: Text(formatINR(2500000))),
                  DropdownMenuItem(
                      value: 5000000.0, child: Text(formatINR(5000000))),
                ],
                onChanged: (val) {
                  setState(() => _selectedAmount = val);
                },
              ),
            ),
          ),
          SizedBox(
            width: fieldWidth,
            child: DropdownButtonHideUnderline(
              child: DropdownButton<int>(
                value: _selectedTenure,
                isExpanded: true,
                hint: const Text('Choose tenure'),
                items: [
                  for (final months in [12, 24, 36, 48, 60, 120, 240])
                    DropdownMenuItem(
                        value: months, child: Text('$months months'))
                ],
                onChanged: (value) => setState(() => _selectedTenure = value),
              ),
            ),
          ),
        ]);
      }),
    );
  }

  Widget _buildSortControl() {
    return Wrap(
      alignment: WrapAlignment.spaceBetween,
      spacing: 16,
      runSpacing: 8,
      children: [
        const Text(
          'Loan Schemes',
          style: TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w700,
            color: AppColors.textPrimaryLight,
          ),
        ),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            const Text(
              'Sort by: ',
              style: TextStyle(
                  fontSize: 13,
                  color: AppColors.textMuted,
                  fontWeight: FontWeight.w500),
            ),
            DropdownButtonHideUnderline(
              child: DropdownButton<String>(
                value: _selectedSort,
                icon: const Icon(Icons.sort_rounded, size: 18),
                dropdownColor: AppColors.primary,
                style: const TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: AppColors
                      .primary, // For the selected item shown on the screen
                ),
                selectedItemBuilder: (BuildContext context) {
                  return ['cost', 'rate', 'emi'].map((String value) {
                    return Container(
                      alignment: Alignment.centerLeft,
                      child: Text(
                        switch (value) {
                          'rate' => 'Rate (Low to High)',
                          'emi' => 'EMI (Low to High)',
                          _ => 'Repayment cost',
                        },
                        style: const TextStyle(color: AppColors.primary),
                      ),
                    );
                  }).toList();
                },
                items: const [
                  DropdownMenuItem(
                    value: 'cost',
                    child: Text('Repayment cost',
                        style: TextStyle(color: Colors.white)),
                  ),
                  DropdownMenuItem(
                    value: 'rate',
                    child: Text('Rate (Low to High)',
                        style: TextStyle(color: Colors.white)),
                  ),
                  DropdownMenuItem(
                    value: 'emi',
                    child: Text('EMI (Low to High)',
                        style: TextStyle(color: Colors.white)),
                  ),
                ],
                onChanged: (val) {
                  if (val != null) setState(() => _selectedSort = val);
                },
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildLoansList() {
    final List<String> queryParts = ['loan_type=$_selectedLoanType'];
    if (_selectedAmount != null) {
      queryParts.add('loan_amount=$_selectedAmount');
    }
    if (_selectedTenure != null) {
      queryParts.add('tenure_months=$_selectedTenure');
    }
    final String query = queryParts.join('&');

    final schemesProvider = _showRecommendations
        ? allSchemesProvider(query)
        : schemeCatalogueProvider(
            _selectedAmount != null && _selectedTenure != null
                ? query
                : 'loan_type=$_selectedLoanType');

    return ref.watch(schemesProvider).when(
          loading: () => const Center(
            child: Padding(
              padding: EdgeInsets.all(40.0),
              child: CircularProgressIndicator(color: AppColors.primary),
            ),
          ),
          error: (err, stack) => Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: AppColors.error.withValues(alpha: 0.05),
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: AppColors.error.withValues(alpha: 0.2)),
            ),
            child: Column(
              children: [
                const Icon(Icons.error_outline_rounded,
                    color: AppColors.error, size: 32),
                const SizedBox(height: 8),
                Text(
                  err is ApiException && err.statusCode == 401
                      ? 'Your session has expired. Please sign in again.'
                      : err is ApiException
                          ? err.message
                          : 'Could not load loan schemes. Please try again.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: AppColors.error, fontSize: 13),
                ),
                const SizedBox(height: 12),
                if (err is ApiException && err.statusCode == 401)
                  OutlinedButton(
                    onPressed: () => ref.read(authProvider.notifier).logout(),
                    child: const Text('Sign in again'),
                  )
                else
                  OutlinedButton(
                    onPressed: () => ref.invalidate(schemesProvider),
                    child: const Text('Retry'),
                  ),
              ],
            ),
          ),
          data: (response) {
            // The router handles session restoration and redirects to sign-in.
            if (response == null) return const SizedBox.shrink();
            final sortedSchemes = List<RecommendedScheme>.from(
              response.availableSchemes ?? response.schemes,
            );
            // The server's default order compares known totals and places offers
            // with missing fees afterward. Rate and EMI are optional user sorts.
            if (_selectedSort != 'cost') {
              double sortValue(RecommendedScheme scheme) =>
                  (_selectedSort == 'rate'
                      ? scheme.interestRate
                      : scheme.emi) ??
                  double.infinity;
              sortedSchemes
                  .sort((a, b) => sortValue(a).compareTo(sortValue(b)));
            }

            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (sortedSchemes.isEmpty)
                  _buildEmptyLoans(response.verdict)
                else ...[
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child:
                        Text('${sortedSchemes.length} published loan products'),
                  ),
                  ...sortedSchemes.map(_buildSchemeCard),
                ],
                if (_showRecommendations)
                  LoanTenureWarning.forOffers(
                    amount: _selectedAmount,
                    months: _selectedTenure,
                    offers: [
                      for (final scheme in sortedSchemes)
                        if (scheme.emi != null)
                          (
                            label:
                                '${scheme.institution} · ${scheme.productName}',
                            rate: scheme.interestRate,
                          ),
                    ],
                  ),
                const SizedBox(height: 8),
                if (_showRecommendations)
                  LoanRecommendationFooter(
                    verdict: response.verdict,
                    message: response.synthesis,
                    disclaimer: response.disclaimer,
                    availableCount: sortedSchemes.length,
                    recommendedProducts: [
                      for (final scheme in response.schemes)
                        '${scheme.institution} · ${scheme.productName}',
                    ],
                  )
                else ...[
                  Text(response.synthesis),
                  const SizedBox(height: 8),
                  Text(
                    response.disclaimer,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ],
            );
          },
        );
  }

  Widget _buildEmptyLoans(String verdict) {
    return Container(
      padding: const EdgeInsets.all(32),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        children: [
          const Icon(Icons.search_off_rounded,
              size: 48, color: AppColors.textMuted),
          const SizedBox(height: 12),
          Text(
            switch (verdict) {
              'parameters_required' => 'Choose loan details',
              'insufficient_data' => 'More financial history needed',
              'no_matching_schemes' => 'No matching loan schemes',
              _ => _showRecommendations
                  ? 'No matching loan products'
                  : 'No loan schemes available',
            },
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimaryLight,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSchemeCard(RecommendedScheme scheme) {
    final theme = Theme.of(context);
    final repayment = scheme.totalCost ?? scheme.repaymentBeforeFees;
    return Padding(
        padding: const EdgeInsets.only(bottom: 20),
        child: DashboardPanel(
            padding: const EdgeInsets.all(24),
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(scheme.institution,
                      style: theme.textTheme.labelLarge
                          ?.copyWith(color: theme.colorScheme.primary)),
                  const SizedBox(height: 10),
                  Text(scheme.productName, style: theme.textTheme.titleLarge),
                  const SizedBox(height: 16),
                  Text(scheme.rateLabel, style: theme.textTheme.titleMedium),
                  if (scheme.emi != null) ...[
                    const SizedBox(height: 24),
                    Wrap(spacing: 40, runSpacing: 16, children: [
                      Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(scheme.emiLabel,
                                style: theme.textTheme.bodySmall),
                            const SizedBox(height: 6),
                            Text(
                                scheme.formatEmi(
                                    scheme.emi!, scheme.emiAtMinRate),
                                style: theme.textTheme.titleLarge)
                          ]),
                      if (repayment != null)
                        Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                  scheme.processingFeeMissing
                                      ? 'Repayment before fees'
                                      : 'Repayment incl. processing fee',
                                  style: theme.textTheme.bodySmall),
                              const SizedBox(height: 6),
                              Text(formatINR(repayment),
                                  style: theme.textTheme.titleLarge)
                            ]),
                    ]),
                    if (scheme.processingFeeMissing ||
                        scheme.processingFeeAmount != null) ...[
                      const SizedBox(height: 12),
                      Text(
                        scheme.processingFeeMissing
                            ? 'Processing fee unknown. Full cost unavailable.'
                            : 'Processing fee ${formatINR(scheme.processingFeeAmount!)}',
                        style: theme.textTheme.bodySmall,
                      ),
                    ],
                  ],
                  if (scheme.reasonForRecommendation.isNotEmpty) ...[
                    const SizedBox(height: 20),
                    Text(scheme.reasonForRecommendation,
                        style: theme.textTheme.bodyMedium)
                  ],
                  if (scheme.specialFeatures.isNotEmpty) ...[
                    const SizedBox(height: 16),
                    Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: scheme.specialFeatures
                            .map((feature) => Chip(
                                label: Text(feature,
                                    style: theme.textTheme.bodySmall)))
                            .toList()),
                  ],
                  const SizedBox(height: 24),
                  Wrap(spacing: 12, runSpacing: 8, children: [
                    FilledButton(
                      onPressed: () => context.push('/loan-assessment', extra: {
                        ...scheme.assessmentDetails,
                        'loan_amount': _selectedAmount,
                        'tenure_months': _selectedTenure,
                      }),
                      child: const Text('Assess this loan'),
                    ),
                    OutlinedButton.icon(
                        onPressed: scheme.sourceUrl != null
                            ? () => _launchURL(scheme.sourceUrl!)
                            : null,
                        icon: const Icon(Icons.arrow_outward_rounded, size: 16),
                        label: const Text('Lender details')),
                  ]),
                ])));
  }

  Future<void> _launchURL(String urlString) async {
    final url = Uri.parse(urlString);
    if (!await launchUrl(url, mode: LaunchMode.externalApplication)) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not launch $url')),
        );
      }
    }
  }
}

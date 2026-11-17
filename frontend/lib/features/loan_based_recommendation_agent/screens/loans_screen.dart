import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../providers/loan_recommendation_provider.dart';
import '../widgets/loan_capacity_summary.dart';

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
  String _selectedSort = 'rate'; // 'rate' or 'emi'

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      backgroundColor: Colors.grey.shade50,
      appBar: AppBar(
        title: Text(
          'Available Loans',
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
      body: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Browse and compare loan products across verified banks and financial institutions.',
              style: TextStyle(
                  fontSize: 14, color: Colors.grey.shade600, height: 1.4),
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
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.grey.shade200),
      ),
      child: Row(
        children: [
          Expanded(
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
          Container(
            width: 1,
            height: 24,
            color: Colors.grey.shade300,
            margin: const EdgeInsets.symmetric(horizontal: 12),
          ),
          Expanded(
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
          const SizedBox(width: 16),
          Expanded(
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
        ],
      ),
    );
  }

  Widget _buildSortControl() {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        const Text(
          'Loan Schemes',
          style: TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w700,
            color: AppColors.textPrimaryLight,
          ),
        ),
        Row(
          mainAxisSize: MainAxisSize.min,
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
                  return ['rate', 'emi'].map((String value) {
                    return Container(
                      alignment: Alignment.centerLeft,
                      child: Text(
                        value == 'rate'
                            ? 'Rate (Low to High)'
                            : 'EMI (Low to High)',
                        style: const TextStyle(color: AppColors.primary),
                      ),
                    );
                  }).toList();
                },
                items: const [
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

    final asyncSchemes = _showRecommendations
        ? ref.watch(allSchemesProvider(query))
        : ref.watch(schemeCatalogueProvider(_selectedLoanType));

    return asyncSchemes.when(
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
              'Could not fetch available loans: $err',
              textAlign: TextAlign.center,
              style: const TextStyle(color: AppColors.error, fontSize: 13),
            ),
            const SizedBox(height: 12),
            OutlinedButton(
              onPressed: () {
                ref.invalidate(allSchemesProvider(query));
                ref.invalidate(schemeCatalogueProvider(_selectedLoanType));
              },
              child: const Text('Retry'),
            ),
          ],
        ),
      ),
      data: (response) {
        if (response == null || response.schemes.isEmpty) {
          return Container(
            padding: const EdgeInsets.all(32),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: Colors.grey.shade200),
            ),
            child: Column(
              children: [
                Icon(Icons.search_off_rounded,
                    size: 48, color: Colors.grey.shade400),
                const SizedBox(height: 12),
                Text(
                  response?.verdict == 'parameters_required'
                      ? 'Choose loan details'
                      : _showRecommendations
                          ? 'No affordable schemes to recommend'
                          : 'No loan schemes available',
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimaryLight,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  response?.synthesis.isNotEmpty == true
                      ? response!.synthesis
                      : 'Choose an amount and tenure to check affordability.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.grey.shade500, fontSize: 13),
                ),
              ],
            ),
          );
        }

        final sortedSchemes = List<RecommendedScheme>.from(response.schemes);
        sortedSchemes.sort((a, b) {
          if (_selectedSort == 'rate') {
            return (a.interestRate ?? double.infinity)
                .compareTo(b.interestRate ?? double.infinity);
          } else {
            return (a.emi ?? double.infinity)
                .compareTo(b.emi ?? double.infinity);
          }
        });

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text(response.verdict == 'catalogue'
                  ? '${sortedSchemes.length} published loan products'
                  : '${sortedSchemes.length} affordable loan comparisons'),
            ),
            if (response.verdict == 'catalogue')
              Padding(
                padding: const EdgeInsets.only(bottom: 16),
                child: Text(response.synthesis),
              ),
            ...sortedSchemes.map((scheme) => _buildSchemeCard(scheme)),
            const SizedBox(height: 8),
            Text(
              response.disclaimer,
              style: TextStyle(
                fontSize: 11,
                color: Colors.grey.shade500,
                fontStyle: FontStyle.italic,
              ),
              textAlign: TextAlign.center,
            ),
          ],
        );
      },
    );
  }

  Widget _buildSchemeCard(RecommendedScheme scheme) {
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: Colors.grey.shade200, width: 1.5),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 15,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Header
          Padding(
            padding: const EdgeInsets.all(20),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(
                    color: AppColors.primary.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Icon(
                    Icons.account_balance_rounded,
                    color: AppColors.primary,
                    size: 24,
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        scheme.institution,
                        style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textMuted,
                          letterSpacing: 0.5,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        scheme.productName,
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                          color: AppColors.textPrimaryLight,
                          letterSpacing: -0.3,
                        ),
                      ),
                    ],
                  ),
                ),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  decoration: BoxDecoration(
                    color: AppColors.success.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    scheme.interestRate == null
                        ? 'Rate not published'
                        : '${scheme.interestRate}% p.a.',
                    style: const TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w800,
                      color: AppColors.success,
                    ),
                  ),
                ),
              ],
            ),
          ),

          const Divider(height: 1, color: Color(0xFFEEEEEE)),

          // Stats
          if (scheme.emi != null && scheme.totalCost != null)
            Padding(
              padding: const EdgeInsets.all(20),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Estimated EMI',
                          style: TextStyle(
                              fontSize: 12,
                              color: AppColors.textMuted,
                              fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          formatINR(scheme.emi!),
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimaryLight,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Total Cost',
                          style: TextStyle(
                              fontSize: 12,
                              color: AppColors.textMuted,
                              fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          formatINR(scheme.totalCost!),
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimaryLight,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),

          // Reasoning (if present)
          if (scheme.reasonForRecommendation.isNotEmpty)
            Container(
              margin: const EdgeInsets.symmetric(horizontal: 20),
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.amber.shade50,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.amber.shade200),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.lightbulb_outline_rounded,
                      size: 18, color: Colors.amber.shade800),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      scheme.reasonForRecommendation,
                      style: TextStyle(
                        fontSize: 13,
                        color: Colors.amber.shade900,
                        fontWeight: FontWeight.w500,
                        height: 1.4,
                      ),
                    ),
                  ),
                ],
              ),
            ),

          if (scheme.reasonForRecommendation.isNotEmpty)
            const SizedBox(height: 20),

          // Footer / CTA
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
            child: Row(
              children: [
                Expanded(
                  child: Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: scheme.specialFeatures
                        .map((f) => Container(
                              padding: const EdgeInsets.symmetric(
                                  horizontal: 10, vertical: 4),
                              decoration: BoxDecoration(
                                color: Colors.grey.shade100,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: Text(
                                f,
                                style: TextStyle(
                                    fontSize: 11,
                                    color: Colors.grey.shade700,
                                    fontWeight: FontWeight.w500),
                              ),
                            ))
                        .toList(),
                  ),
                ),
                const SizedBox(width: 16),
                FilledButton.icon(
                  onPressed: scheme.sourceUrl != null
                      ? () => _launchURL(scheme.sourceUrl!)
                      : null,
                  icon: const Icon(Icons.arrow_forward_rounded, size: 16),
                  label: const Text('Lender details',
                      style: TextStyle(fontWeight: FontWeight.w700)),
                  style: FilledButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12)),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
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

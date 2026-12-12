import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';

class LoanSchemeCard extends StatelessWidget {
  const LoanSchemeCard({
    super.key,
    required this.scheme,
    this.isCatalogue = false,
  });

  final Map<String, dynamic> scheme;
  final bool isCatalogue;

  void _launchUrl(BuildContext context, String urlString) async {
    final messenger = ScaffoldMessenger.of(context);
    final url = Uri.tryParse(urlString);
    if (url != null &&
        (url.scheme == 'https' || url.scheme == 'http') &&
        url.host.isNotEmpty &&
        await canLaunchUrl(url)) {
      await launchUrl(url, mode: LaunchMode.externalApplication);
    } else {
      if (!context.mounted) return;
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not open the official page.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (isCatalogue) return _buildCatalogue(context);

    final institution =
        scheme['institution']?.toString() ?? 'Unknown Institution';
    final productName = scheme['product_name']?.toString() ?? 'Loan Scheme';
    final rate = scheme['interest_rate']?.toString() ?? '-';
    final emi = scheme['emi']?.toString() ?? '-';
    final feeAmount = (scheme['processing_fee_amount'] as num?)?.toDouble();
    final feeMissing = scheme['processing_fee_missing'] == true;
    final repayment =
        (scheme['total_cost'] ?? scheme['repayment_before_fees']) as num?;
    final processingFee = feeMissing
        ? 'Unknown'
        : feeAmount != null
            ? formatINR(feeAmount)
            : scheme['processing_fee']?.toString() ?? 'Unknown';
    final prepaymentCharges = scheme['prepayment_charges']?.toString() ?? 'N/A';
    final minCreditScore = scheme['min_credit_score']?.toString();
    final sourceUrl = scheme['source_url']?.toString();
    final lastVerifiedStr = scheme['last_verified_date']?.toString();

    bool isStale = false;
    if (lastVerifiedStr != null) {
      final date = DateTime.tryParse(lastVerifiedStr);
      if (date != null && DateTime.now().difference(date).inDays > 90) {
        isStale = true;
      }
    }

    return Container(
      margin: const EdgeInsets.only(top: 12),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: const BoxDecoration(
              color: AppColors.surfaceSubtle,
              borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
            ),
            child: Row(
              children: [
                const Icon(Icons.account_balance_rounded,
                    size: 20, color: AppColors.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        institution,
                        style: const TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textPrimaryLight,
                        ),
                      ),
                      Text(
                        productName,
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w500,
                          color: AppColors.primary,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),

          // Body
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Highlight: EMI
                Wrap(
                  spacing: 24,
                  runSpacing: 12,
                  children: [
                    Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Estimated EMI',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textSecondaryLight,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '₹$emi',
                          style: const TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w800,
                            color: AppColors.textPrimaryLight,
                          ),
                        ),
                      ],
                    ),
                    Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Interest Rate',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textSecondaryLight,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '$rate%',
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: AppColors.primary,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),

                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 12),
                  child: Divider(height: 1),
                ),

                // Details
                _buildDetailRow('Processing Fee', processingFee),
                if (repayment != null)
                  _buildDetailRow(
                    feeMissing
                        ? 'Repayment before fees'
                        : 'Repayment incl. processing fee',
                    formatINR(repayment.toDouble()),
                  ),
                _buildDetailRow('Prepayment', prepaymentCharges),
                if (minCreditScore != null)
                  _buildDetailRow('Min Credit Score', minCreditScore),

                const SizedBox(height: 16),

                // Footer
                Wrap(
                  spacing: 10,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    // Last verified
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          isStale
                              ? Icons.warning_amber_rounded
                              : Icons.check_circle_outline_rounded,
                          size: 14,
                          color: isStale
                              ? Colors.orange.shade700
                              : Colors.green.shade600,
                        ),
                        const SizedBox(width: 4),
                        Flexible(
                          child: Text(
                            lastVerifiedStr != null
                                ? 'Verified: $lastVerifiedStr'
                                : 'Unverified data',
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w500,
                              color: AppColors.textSecondaryLight,
                            ),
                          ),
                        ),
                      ],
                    ),

                    // Action button
                    if (sourceUrl != null && sourceUrl.isNotEmpty)
                      TextButton.icon(
                        onPressed: () => _launchUrl(context, sourceUrl),
                        style: TextButton.styleFrom(
                          foregroundColor: AppColors.primary,
                          padding: const EdgeInsets.symmetric(horizontal: 8),
                          textStyle: Theme.of(context).textTheme.labelLarge,
                        ),
                        icon: const Icon(Icons.open_in_new_rounded, size: 14),
                        label: const Text('View official page'),
                      )
                    else
                      const Text(
                        'No URL provided',
                        style: TextStyle(
                          fontSize: 11,
                          fontStyle: FontStyle.italic,
                          color: Colors.grey,
                        ),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCatalogue(BuildContext context) {
    final lower = scheme['interest_rate_min'] as num?;
    final upper = scheme['interest_rate_max'] as num?;
    final published = (scheme['interest_rate'] as num?) ?? lower ?? upper;
    final rate = lower != null && upper != null && lower < upper
        ? '$lower–$upper% p.a.'
        : published == null
            ? 'Rate not published'
            : '$published% p.a.';
    final verified = scheme['last_verified_date'] as String?;
    final link = scheme['source_url'] as String?;
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(top: 8),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(scheme['institution']?.toString() ?? 'Lender',
              style: Theme.of(context).textTheme.titleSmall),
          Text(scheme['product_name']?.toString() ?? 'Loan product'),
          const SizedBox(height: 4),
          Text(rate, style: const TextStyle(color: AppColors.textSecondary)),
          if (verified != null && verified.isNotEmpty)
            Text('Verified $verified',
                style: Theme.of(context).textTheme.bodySmall),
          if (link != null && link.isNotEmpty)
            TextButton(
              onPressed: () => _launchUrl(context, link),
              child: const Text('View official page'),
            ),
        ],
      ),
    );
  }

  Widget _buildDetailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Text(
              label,
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: AppColors.textSecondaryLight,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: AppColors.textPrimaryLight,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

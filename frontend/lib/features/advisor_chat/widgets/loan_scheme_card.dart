import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/currency_format.dart';

class LoanSchemeCard extends StatelessWidget {
  const LoanSchemeCard({
    super.key,
    required this.scheme,
  });

  final Map<String, dynamic> scheme;

  void _launchUrl(BuildContext context, String urlString) async {
    final messenger = ScaffoldMessenger.of(context);
    final url = Uri.tryParse(urlString);
    if (url != null && await canLaunchUrl(url)) {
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
    final institution = scheme['institution']?.toString() ?? 'Unknown Institution';
    final productName = scheme['product_name']?.toString() ?? 'Loan Scheme';
    final rate = scheme['interest_rate']?.toString() ?? '-';
    final emi = scheme['emi']?.toString() ?? '-';
    final feeAmount = (scheme['processing_fee_amount'] as num?)?.toDouble();
    final feeMissing = scheme['processing_fee_missing'] == true;
    final repayment = (scheme['total_cost'] ?? scheme['repayment_before_fees']) as num?;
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
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.04),
            blurRadius: 8,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              color: AppColors.primary.withValues(alpha: 0.05),
              borderRadius: const BorderRadius.vertical(top: Radius.circular(16)),
            ),
            child: Row(
              children: [
                const Icon(Icons.account_balance_rounded, size: 20, color: AppColors.primary),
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
                          color: AppColors.textPrimaryDark,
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
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Column(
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
                      crossAxisAlignment: CrossAxisAlignment.end,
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
                    feeMissing ? 'Repayment before fees' : 'Repayment incl. processing fee',
                    formatINR(repayment.toDouble()),
                  ),
                _buildDetailRow('Prepayment', prepaymentCharges),
                if (minCreditScore != null)
                  _buildDetailRow('Min Credit Score', minCreditScore),
                  
                const SizedBox(height: 16),
                
                // Footer
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    // Last verified
                    Row(
                      children: [
                        Icon(
                          isStale ? Icons.warning_amber_rounded : Icons.check_circle_outline_rounded,
                          size: 14,
                          color: isStale ? Colors.orange.shade700 : Colors.green.shade600,
                        ),
                        const SizedBox(width: 4),
                        Text(
                          lastVerifiedStr != null ? 'Verified: $lastVerifiedStr' : 'Unverified data',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w500,
                            color: isStale ? Colors.orange.shade700 : AppColors.textMuted,
                          ),
                        ),
                      ],
                    ),
                    
                    // Action button
                    if (sourceUrl != null && sourceUrl.isNotEmpty)
                      InkWell(
                        onTap: () => _launchUrl(context, sourceUrl),
                        borderRadius: BorderRadius.circular(6),
                        child: const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                'View official page',
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  color: AppColors.primary,
                                ),
                              ),
                              SizedBox(width: 4),
                              Icon(Icons.open_in_new_rounded, size: 12, color: AppColors.primary),
                            ],
                          ),
                        ),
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

  Widget _buildDetailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 110,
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

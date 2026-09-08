/// Data model for a matched bank loan product returned by Phase 7 product matching.
class MatchedLoanProduct {
  const MatchedLoanProduct({
    required this.loanId,
    required this.bankName,
    required this.loanName,
    required this.loanType,
    required this.interestRate,
    required this.processingFee,
    required this.minIncome,
    required this.maxTenure,
    required this.eligibility,
    required this.requiredDocuments,
    required this.prepaymentRules,
    required this.sourceUrl,
    required this.lastUpdated,
    required this.matchScore,
  });

  final String loanId;
  final String bankName;
  final String loanName;
  final String loanType;
  final String interestRate;
  final String processingFee;
  final double minIncome;
  final String maxTenure;
  final String eligibility;
  final String requiredDocuments;
  final String prepaymentRules;
  final String sourceUrl;
  final String lastUpdated;
  final double matchScore;

  factory MatchedLoanProduct.fromJson(Map<String, dynamic> json) {
    return MatchedLoanProduct(
      loanId: json['loan_id'] as String? ?? '',
      bankName: json['bank_name'] as String? ?? '',
      loanName: json['loan_name'] as String? ?? '',
      loanType: json['loan_type'] as String? ?? '',
      interestRate: json['interest_rate'] as String? ?? 'N/A',
      processingFee: json['processing_fee'] as String? ?? 'N/A',
      minIncome: (json['min_income'] as num?)?.toDouble() ?? 0.0,
      maxTenure: json['max_tenure'] as String? ?? 'N/A',
      eligibility: json['eligibility'] as String? ?? '',
      requiredDocuments: json['required_documents'] as String? ?? '',
      prepaymentRules: json['prepayment_rules'] as String? ?? '',
      sourceUrl: json['source_url'] as String? ?? '',
      lastUpdated: json['last_updated'] as String? ?? '',
      matchScore: (json['match_score'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

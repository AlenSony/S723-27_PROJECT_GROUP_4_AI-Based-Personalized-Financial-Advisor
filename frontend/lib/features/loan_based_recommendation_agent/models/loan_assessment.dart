class CapacityCalculation {
  CapacityCalculation.fromJson(Map<String, dynamic> json)
      : months = (json['months'] as List).cast<String>(),
        income = (json['income'] as num?)?.toDouble(),
        existingEmi = (json['existing_emi'] as num?)?.toDouble(),
        fixedObligations = (json['fixed_obligations'] as num?)?.toDouble(),
        essentialExpense = (json['essential_expense'] as num?)?.toDouble(),
        recordedCredits = (json['recorded_credits'] as num?)?.toDouble(),
        recordedDebits = (json['recorded_debits'] as num?)?.toDouble(),
        spendingDebits = (json['spending_debits'] as num?)?.toDouble(),
        ownTransferCredits = (json['own_transfer_credits'] as num?)?.toDouble(),
        ownTransferDebits = (json['own_transfer_debits'] as num?)?.toDouble(),
        targetFoir = (json['target_foir'] as num).toDouble(),
        additionalCapacity = (json['additional_capacity'] as num?)?.toDouble();

  final List<String> months;
  final double targetFoir;
  final double? income, existingEmi, fixedObligations, essentialExpense,
      recordedCredits, recordedDebits, spendingDebits, ownTransferCredits, ownTransferDebits,
      additionalCapacity;
}

class EvidenceOut {
  const EvidenceOut({
    required this.monthlyReliableIncome,
    required this.existingFixedObligations,
    required this.hypotheticalEmi,
    required this.essentialExpense,
    this.totalMonthlyEmi,
    this.cautionFoirLimit,
    this.remainingCapacity,
    this.cashAfterLoan,
    this.foir,
    required this.disposableIncomeAfterLoan,
  });

  final double monthlyReliableIncome;
  final double existingFixedObligations;
  final double hypotheticalEmi;
  final double essentialExpense;
  final double? totalMonthlyEmi, remainingCapacity, cashAfterLoan;
  final double? cautionFoirLimit;
  final double? foir;
  final double disposableIncomeAfterLoan;

  factory EvidenceOut.fromJson(Map<String, dynamic> json) {
    return EvidenceOut(
      cautionFoirLimit: (json['caution_foir_limit'] as num?)?.toDouble(),
      totalMonthlyEmi: (json['total_monthly_emi'] as num?)?.toDouble(),
      remainingCapacity: (json['remaining_additional_capacity'] as num?)?.toDouble(),
      cashAfterLoan: (json['cash_after_recorded_outflows_and_emi'] as num?)?.toDouble(),
      monthlyReliableIncome: (json['monthly_reliable_income'] as num?)?.toDouble() ?? 0.0,
      existingFixedObligations: (json['existing_fixed_obligations'] as num?)?.toDouble() ?? 0.0,
      hypotheticalEmi: (json['hypothetical_emi'] as num?)?.toDouble() ?? 0.0,
      essentialExpense: (json['essential_expense'] as num?)?.toDouble() ?? 0.0,
      foir: (json['foir'] as num?)?.toDouble(),
      disposableIncomeAfterLoan: (json['disposable_income_after_loan'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

/// Risk-aware tonal framing for a loan verdict.
///
/// Controls HOW a verdict is communicated (tone), never
/// WHAT the verdict is (numbers/outcome).
class FramingOut {
  const FramingOut({
    required this.framingHint,
    required this.riskCategoryUsed,
    required this.riskProfileAvailable,
  });

  final String framingHint;
  final String riskCategoryUsed;
  final bool riskProfileAvailable;

  factory FramingOut.fromJson(Map<String, dynamic> json) {
    return FramingOut(
      framingHint: json['framing_hint'] as String? ?? '',
      riskCategoryUsed: json['risk_category_used'] as String? ?? 'Moderate',
      riskProfileAvailable: json['risk_profile_available'] as bool? ?? false,
    );
  }
}

class LoanAssessResponse {
  const LoanAssessResponse({
    this.calculation,
    required this.emi,
    this.emiAtMinRate,
    this.foir,
    required this.disposableIncomeAfterLoan,
    required this.verdict,
    this.evidence,
    required this.disclaimer,
    required this.isInsufficientData,
    this.framing,
    this.message,
  });

  final double? emi;
  final CapacityCalculation? calculation;
  final double? emiAtMinRate;
  final double? foir;
  final double disposableIncomeAfterLoan;
  final String verdict;
  final EvidenceOut? evidence;
  final String disclaimer;
  final bool isInsufficientData;
  final FramingOut? framing;
  final String? message;

  factory LoanAssessResponse.fromJson(Map<String, dynamic> json) {
    final verdict = json['verdict'] as String? ?? '';
    final isInsufficient = verdict == 'insufficient_data';
    
    return LoanAssessResponse(
      calculation: json['calculation'] == null ? null : CapacityCalculation.fromJson(json['calculation']),
      emi: (json['emi'] as num?)?.toDouble(),
      emiAtMinRate: (json['emi_at_min_rate'] as num?)?.toDouble(),
      foir: (json['foir'] as num?)?.toDouble(),
      disposableIncomeAfterLoan: (json['disposable_income_after_loan'] as num?)?.toDouble() ?? 0.0,
      verdict: verdict,
      evidence: json['evidence'] != null ? EvidenceOut.fromJson(json['evidence'] as Map<String, dynamic>) : null,
      disclaimer: json['disclaimer'] as String? ?? '',
      isInsufficientData: isInsufficient,
      message: json['message'] as String?,
      framing: json['framing'] != null ? FramingOut.fromJson(json['framing'] as Map<String, dynamic>) : null,
    );
  }
}

class CapacityScenario {
  const CapacityScenario({
    required this.tenureMonths,
    required this.annualInterestRate,
    required this.maxSafeEmi,
    required this.maxSafePrincipal,
    this.foirAtThisLevel,
    required this.rateLabel,
  });

  final int tenureMonths;
  final double annualInterestRate;
  final double maxSafeEmi;
  final double maxSafePrincipal;
  final double? foirAtThisLevel;
  final String rateLabel;

  factory CapacityScenario.fromJson(Map<String, dynamic> json) {
    return CapacityScenario(
      tenureMonths: json['tenure_months'] as int? ?? 0,
      annualInterestRate: (json['annual_interest_rate'] as num?)?.toDouble() ?? 0.0,
      maxSafeEmi: (json['max_safe_emi'] as num?)?.toDouble() ?? 0.0,
      maxSafePrincipal: (json['max_safe_principal'] as num?)?.toDouble() ?? 0.0,
      foirAtThisLevel: (json['foir_at_this_level'] as num?)?.toDouble(),
      rateLabel: json['rate_label'] as String? ?? '',
    );
  }
}

class LoanCapacityResponse {
  const LoanCapacityResponse({
    this.calculation,
    this.scenarios = const [],
    required this.disclaimer,
    required this.isInsufficientData,
    this.message,
  });

  final List<CapacityScenario> scenarios;
  final CapacityCalculation? calculation;
  final String disclaimer;
  final bool isInsufficientData;
  final String? message;

  factory LoanCapacityResponse.fromJson(Map<String, dynamic> json) {
    final verdict = json['verdict'] as String?;
    final isInsufficient = verdict == 'insufficient_data' || (json['insufficient_data'] as bool? ?? false);
    
    return LoanCapacityResponse(
      calculation: json['calculation'] == null ? null : CapacityCalculation.fromJson(json['calculation']),
      scenarios: (json['scenarios'] as List<dynamic>?)
              ?.map((e) => CapacityScenario.fromJson(e as Map<String, dynamic>))
              .toList() ??
          const [],
      disclaimer: json['disclaimer'] as String? ?? '',
      isInsufficientData: isInsufficient,
      message: json['message'] as String?,
    );
  }
}

/// Editable terms shared by the loan simulator and affordability request.
class LoanTerms {
  const LoanTerms({
    required this.amount,
    required this.annualRate,
    required this.months,
  });

  static const maxAmount = 10000000000.0;
  static const maxRate = 100.0;
  static const maxMonths = 480;

  final double amount;
  final double annualRate;
  final int months;

  static LoanTerms? fromJson(Map<dynamic, dynamic> json) {
    final amount = json['loan_amount'];
    final rate = json['annual_interest_rate'];
    final months = json['tenure_months'];
    if (amount is! num ||
        !amount.isFinite ||
        amount < 1 ||
        amount > maxAmount ||
        rate is! num ||
        !rate.isFinite ||
        rate < 0 ||
        rate > maxRate ||
        months is! int ||
        months < 1 ||
        months > maxMonths) {
      return null;
    }
    return LoanTerms(
      amount: amount.toDouble(),
      annualRate: rate.toDouble(),
      months: months,
    );
  }

  Map<String, dynamic> toJson() => {
        'loan_amount': amount,
        'annual_interest_rate': annualRate,
        'tenure_months': months,
      };
}

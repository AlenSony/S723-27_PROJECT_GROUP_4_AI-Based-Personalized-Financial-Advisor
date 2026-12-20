import 'dart:math' as math;

import 'loan_assessment.dart';

typedef LoanTenureRisk = ({
  double firstInterestShare,
  double balanceAfterTenYears,
  double extraInterest,
});

class LoanRepayment {
  static const _fiveYears = 60;
  static const _tenYears = 120;

  LoanRepayment(this.terms) {
    _discount = 1 / (1 + terms.annualRate / 1200);
    // Sum the present values to avoid cancellation at small interest rates.
    var paymentFactor = 0.0;
    for (var month = 0; month < terms.months; month++) {
      paymentFactor = (paymentFactor + 1) * _discount;
    }
    emi = terms.amount / paymentFactor;
    totalInterest = terms.annualRate == 0
        ? 0
        : math.max(0, emi * terms.months - terms.amount);
  }

  final LoanTerms terms;
  late final double emi;
  late final double totalInterest;
  late final double _discount;

  double principalInInstallment(int month) {
    // Discount backward from payoff to preserve very small principal payments.
    return emi * math.pow(_discount, terms.months - month + 1);
  }

  LoanRepayment? get fiveYearsShorter {
    if (terms.months <= _fiveYears) return null;
    return LoanRepayment(LoanTerms(
      amount: terms.amount,
      annualRate: terms.annualRate,
      months: terms.months - _fiveYears,
    ));
  }

  double get balanceAfterTenYears {
    if (terms.months <= _tenYears) return 0;
    var repaid = 0.0;
    for (var month = 1; month <= _tenYears; month++) {
      repaid += principalInInstallment(month);
    }
    return math.max(0, terms.amount - repaid);
  }

  LoanTenureRisk? get tenureRisk {
    if (terms.months <= _tenYears || terms.annualRate == 0) return null;

    final interestShare = (emi - principalInInstallment(1)) / emi;
    if (interestShare < 0.80) return null;

    final balance = balanceAfterTenYears;
    if (balance < terms.amount * 2 / 3) return null;

    return (
      firstInterestShare: interestShare,
      balanceAfterTenYears: balance,
      extraInterest: totalInterest - fiveYearsShorter!.totalInterest,
    );
  }
}

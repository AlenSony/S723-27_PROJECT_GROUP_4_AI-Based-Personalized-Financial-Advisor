import 'dart:math' as math;

import 'loan_assessment.dart';

typedef LoanTenureRisk = ({
  double firstInterestShare,
  double balanceAfterTenYears,
  double extraInterest,
});

class LoanRepayment {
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

  LoanTenureRisk? get tenureRisk {
    const decadeMonths = 120;
    if (terms.months <= decadeMonths || terms.annualRate == 0) return null;

    final interestShare = (emi - principalInInstallment(1)) / emi;
    if (interestShare < 0.80) return null;

    var repaid = 0.0;
    for (var month = 1; month <= decadeMonths; month++) {
      repaid += principalInInstallment(month);
    }
    final balance = terms.amount - repaid;
    if (balance < terms.amount * 2 / 3) return null;

    final shorter = LoanRepayment(LoanTerms(
      amount: terms.amount,
      annualRate: terms.annualRate,
      months: terms.months - 60,
    ));
    return (
      firstInterestShare: interestShare,
      balanceAfterTenYears: balance,
      extraInterest: totalInterest - shorter.totalInterest,
    );
  }
}

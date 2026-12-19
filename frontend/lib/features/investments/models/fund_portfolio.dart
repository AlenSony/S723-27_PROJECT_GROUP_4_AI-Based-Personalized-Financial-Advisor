import 'investment_plan.dart';

class FundPortfolio {
  FundPortfolio.fromJson(Map<String, dynamic> json)
      : status = json['status'] as String,
        holdingsStatus = json['holdings_status'] as String?,
        scenario = json['scenario'] == null
            ? null
            : InvestmentPlan.fromJson(json['scenario'] as Map<String, dynamic>),
        warnings = List<String>.from(json['warnings']),
        updated = json['updated'] as String?,
        profile = json['profile'] as String?,
        goal = json['goal'] as String?,
        months = json['months'] as int?,
        riskLimit = json['risk_limit'] as String?,
        budget = json['budget'] as int,
        allocated = json['allocated'] as int,
        remaining = json['remaining'] as int,
        coverage = json['coverage'] as int,
        catalogue = json['catalogue'] as int,
        funds = (json['funds'] as List)
            .map((f) => FundPick.fromJson(f as Map<String, dynamic>))
            .toList();
  final String status;
  final InvestmentPlan? scenario;
  final String? updated, profile, goal, riskLimit, holdingsStatus;
  final int? months;
  final int budget, allocated, remaining, coverage, catalogue;
  final List<String> warnings;
  final List<FundPick> funds;
}

class FundPick {
  FundPick.fromJson(Map<String, dynamic> json)
      : code = json['code'] as int,
        name = json['name'] as String,
        category = json['category'] as String,
        reason = json['reason'] as String,
        risk = json['risk'] as String,
        benchmark = json['benchmark'] as String?,
        date = json['nav_date'] as String,
        expenseDate = json['expense_date'] as String,
        riskDate = json['disclosure_date'] as String,
        sip = json['monthly_amount'] as int,
        weight = json['weight_pct'] as int,
        minimum = json['min_sip'] as int,
        peerCount = json['peer_count'] as int,
        nav = json['nav'] as num,
        score = json['score'] as num,
        expense = json['expense_pct'] as num,
        drawdown = json['drawdown_pct'] as num,
        oneYear = json['return_1y'] as num,
        threeYears = json['cagr_3y'] as num,
        fiveYears = json['cagr_5y'] as num?,
        points = Map<String, num>.from(json['points']);
  final int code, sip, weight, minimum, peerCount;
  final String name, category, reason, risk, date, expenseDate, riskDate;
  final String? benchmark;
  final num nav, score, expense, drawdown, oneYear, threeYears;
  final num? fiveYears;
  final Map<String, num> points;
}

List<double> _numbers(List values) =>
    values.map((v) => (v as num).toDouble()).toList();

class ResearchFund {
  ResearchFund.fromJson(Map<String, dynamic> data)
      : code = data['code'] as int,
        name = data['name'] as String,
        category = data['category'] as String,
        risk = data['risk'] as String,
        expense = data['expense_pct'] as num,
        nav = data['nav'] as num,
        navDate = DateTime.parse(data['nav_date'] as String);
  final int code;
  final String name, category, risk;
  final num expense, nav;
  final DateTime navDate;
}

class SipResult {
  SipResult.fromJson(Map<String, dynamic> data)
      : invested = (data['invested'] as num).toDouble(),
        value = (data['value'] as num).toDouble(),
        gain = (data['gain'] as num).toDouble(),
        xirr = data['xirr'] as num?,
        values = _numbers(data['values'] as List);
  final double invested, value, gain;
  final num? xirr;
  final List<double> values;
}

class HistoricalFund extends SipResult {
  HistoricalFund.fromJson(super.data)
      : code = data['code'] as int,
        navs = _numbers(data['navs'] as List),
        returns = _numbers(data['returns'] as List),
        purchases = (data['purchases'] as List)
            .map((p) => (
                  amount: (p['amount'] as num).toDouble(),
                  nav: p['nav'] as num,
                  units: p['units'] as num,
                ))
            .toList(),
        super.fromJson();
  final int code;
  final List<double> navs, returns;
  final List<({double amount, num nav, num units})> purchases;
}

class FundHistory {
  FundHistory.fromJson(Map<String, dynamic> data)
      : dates =
            (data['dates'] as List).cast<String>().map(DateTime.parse).toList(),
        buys = (data['buy_dates'] as List)
            .cast<String>()
            .map(DateTime.parse)
            .toList(),
        invested = _numbers(data['invested'] as List),
        funds = (data['funds'] as List)
            .map((v) => HistoricalFund.fromJson(v))
            .toList(),
        portfolio = data['portfolio'] == null
            ? null
            : SipResult.fromJson(data['portfolio']);
  final List<DateTime> dates, buys;
  final List<double> invested;
  final List<HistoricalFund> funds;
  final SipResult? portfolio;
}

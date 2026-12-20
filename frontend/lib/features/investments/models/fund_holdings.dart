class FundHolding {
  FundHolding.fromJson(Map<String, dynamic> data)
      : code = data['code'] as int,
        name = data['name'] as String,
        units = data['units'] as num,
        cost = data['cost'] as num?,
        nav = data['nav'] as num?,
        navDate = data['nav_date'] as String?,
        value = data['value'] as num?,
        gain = data['gain'] as num?,
        flagged = data['risk_flag'] == true;
  final String name;
  final String? navDate;
  final int code;
  final num units;
  final num? cost, nav, value, gain;
  final bool flagged;
}

class FundWeight {
  FundWeight.fromJson(Map<String, dynamic> data)
      : category = data['category'] as String,
        name = data['name'] as String?,
        actual = data['actual_pct'] as num,
        target = data['target_pct'] as num,
        drift = data['drift'] as num,
        amount = data['amount'] as int;
  final String category;
  final String? name;
  final num actual, target, drift;
  final int amount;
}

class FundHoldings {
  FundHoldings.fromJson(Map<String, dynamic> data)
      : holdings = (data['holdings'] as List)
            .map((v) => FundHolding.fromJson(v))
            .toList(),
        categories = (data['categories'] as List)
            .map((v) => FundWeight.fromJson(v))
            .toList(),
        notes = List<String>.from(data['notes']),
        status = data['status'] as String,
        updated = data['updated'] as String?,
        profile = data['profile'] as String?,
        unallocated = data['unallocated'] as int?,
        total = data['total'] as num?,
        cost = data['cost'] as num?,
        gain = data['gain'] as num?,
        budget = data['budget'] as int?;
  final List<FundHolding> holdings;
  final List<FundWeight> categories;
  final List<String> notes;
  final String status;
  final String? updated, profile;
  final int? budget, unallocated;
  final num? total, cost, gain;
}

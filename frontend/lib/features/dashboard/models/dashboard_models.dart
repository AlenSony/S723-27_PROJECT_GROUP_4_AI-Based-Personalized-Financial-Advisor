class SankeyNode {
  final String id;

  SankeyNode({required this.id});

  factory SankeyNode.fromJson(Map<String, dynamic> json) {
    return SankeyNode(id: json['id'] as String);
  }
}

class SankeyLink {
  final String source;
  final String target;
  final double value;

  SankeyLink({
    required this.source,
    required this.target,
    required this.value,
  });

  factory SankeyLink.fromJson(Map<String, dynamic> json) {
    return SankeyLink(
      source: json['source'] as String,
      target: json['target'] as String,
      value: (json['value'] as num).toDouble(),
    );
  }
}

class SankeyData {
  final List<SankeyNode> nodes;
  final List<SankeyLink> links;

  SankeyData({required this.nodes, required this.links});

  factory SankeyData.fromJson(Map<String, dynamic> json) {
    return SankeyData(
      nodes: (json['nodes'] as List).map((e) => SankeyNode.fromJson(e)).toList(),
      links: (json['links'] as List).map((e) => SankeyLink.fromJson(e)).toList(),
    );
  }
}

class RunwayData {
  final double monthlyBurnRate;
  final double? cashReserves;
  final dynamic runwayMonths; // double or String 'stable'

  RunwayData({
    required this.monthlyBurnRate,
    this.cashReserves,
    required this.runwayMonths,
  });

  factory RunwayData.fromJson(Map<String, dynamic> json) {
    return RunwayData(
      monthlyBurnRate: (json['monthly_burn_rate'] as num).toDouble(),
      cashReserves: json['cash_reserves'] != null ? (json['cash_reserves'] as num).toDouble() : null,
      runwayMonths: json['runway_months'],
    );
  }
}

class SpendTypeBreakdown {
  final double discretionary;
  final double nonDiscretionary;
  final double total;

  SpendTypeBreakdown({
    required this.discretionary,
    required this.nonDiscretionary,
    required this.total,
  });

  factory SpendTypeBreakdown.fromJson(Map<String, dynamic> json) {
    return SpendTypeBreakdown(
      discretionary: (json['discretionary'] as num).toDouble(),
      nonDiscretionary: (json['non_discretionary'] as num).toDouble(),
      total: (json['total'] as num).toDouble(),
    );
  }
}

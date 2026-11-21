enum PriceAlertDirection { above, below }

class StockPriceAlert {
  const StockPriceAlert({
    required this.id,
    required this.symbol,
    required this.direction,
    required this.targetPrice,
    required this.currency,
    this.triggeredPrice,
    this.triggeredAt,
    this.seen = false,
  });

  final String id, symbol, currency;
  final PriceAlertDirection direction;
  final double targetPrice;
  final double? triggeredPrice;
  final DateTime? triggeredAt;
  final bool seen;

  bool get triggered => triggeredAt != null;

  factory StockPriceAlert.fromJson(Map<String, dynamic> json) {
    return StockPriceAlert(
      id: json['id'] as String,
      symbol: json['symbol'] as String,
      direction: PriceAlertDirection.values.byName(json['direction'] as String),
      targetPrice: (json['target_price'] as num).toDouble(),
      currency: json['currency'] as String,
      triggeredPrice: (json['triggered_price'] as num?)?.toDouble(),
      triggeredAt: DateTime.tryParse(json['triggered_at'] as String? ?? ''),
      seen: json['seen'] as bool? ?? false,
    );
  }
}

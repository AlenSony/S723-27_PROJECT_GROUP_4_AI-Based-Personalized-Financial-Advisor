/// Data models for the Investment Analysis / Stock Discovery module.
///
/// All optional fields use Dart's nullable types (T?) — never substitute
/// null with zero, empty string, or fabricated values.
///
/// Mirrors the backend Pydantic models in app/models/market_analysis.py.

// ignore_for_file: non_constant_identifier_names

class MarketOverview {
  final BenchmarkInfo? benchmark;
  final String? marketRegime;
  final bool marketRegimeAvailable;
  final int candidatesAnalyzed;
  final int candidatesWithScores;
  final DateTime? lastScanAt;
  final String scanStatus;
  final String dataFreshness;
  final List<String> warnings;
  final bool isDemoMode;

  const MarketOverview({
    this.benchmark,
    this.marketRegime,
    required this.marketRegimeAvailable,
    required this.candidatesAnalyzed,
    required this.candidatesWithScores,
    this.lastScanAt,
    required this.scanStatus,
    required this.dataFreshness,
    required this.warnings,
    required this.isDemoMode,
  });

  factory MarketOverview.fromJson(Map<String, dynamic> json) {
    return MarketOverview(
      benchmark: json['benchmark'] != null
          ? BenchmarkInfo.fromJson(json['benchmark'] as Map<String, dynamic>)
          : null,
      marketRegime: json['market_regime'] as String?,
      marketRegimeAvailable: json['market_regime_available'] as bool? ?? false,
      candidatesAnalyzed: json['candidates_analyzed'] as int? ?? 0,
      candidatesWithScores: json['candidates_with_scores'] as int? ?? 0,
      lastScanAt: json['last_scan_at'] != null
          ? DateTime.tryParse(json['last_scan_at'] as String)
          : null,
      scanStatus: json['scan_status'] as String? ?? 'idle',
      dataFreshness: json['data_freshness'] as String? ?? 'unavailable',
      warnings: (json['warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      isDemoMode: json['is_demo_mode'] as bool? ?? false,
    );
  }
}

class BenchmarkInfo {
  final String symbol;
  final String name;
  final double? latestValue;
  final double? changePct;
  final String? changePeriod;
  final DateTime? dataTimestamp;
  final String currency;

  const BenchmarkInfo({
    required this.symbol,
    required this.name,
    this.latestValue,
    this.changePct,
    this.changePeriod,
    this.dataTimestamp,
    required this.currency,
  });

  factory BenchmarkInfo.fromJson(Map<String, dynamic> json) {
    return BenchmarkInfo(
      symbol: json['symbol'] as String? ?? '',
      name: json['name'] as String? ?? '',
      latestValue: (json['latest_value'] as num?)?.toDouble(),
      changePct: (json['change_pct'] as num?)?.toDouble(),
      changePeriod: json['change_period'] as String?,
      dataTimestamp: json['data_timestamp'] != null
          ? DateTime.tryParse(json['data_timestamp'] as String)
          : null,
      currency: json['currency'] as String? ?? 'INR',
    );
  }
}

class CandidateSummary {
  final String symbol;
  final String name;
  final String exchange;
  final String currency;
  final double? latestPrice;
  final double? priceChangePct;
  final String? priceChangePeriod;
  final double? opportunityScore;
  final String riskLevel;
  final String? sector;
  final List<String> keySignals;
  final List<String> warnings;
  final String dataQuality;
  final DateTime? lastUpdated;
  final DateTime? dataTimestamp;

  const CandidateSummary({
    required this.symbol,
    required this.name,
    required this.exchange,
    required this.currency,
    this.latestPrice,
    this.priceChangePct,
    this.priceChangePeriod,
    this.opportunityScore,
    required this.riskLevel,
    this.sector,
    required this.keySignals,
    required this.warnings,
    required this.dataQuality,
    this.lastUpdated,
    this.dataTimestamp,
  });

  factory CandidateSummary.fromJson(Map<String, dynamic> json) {
    return CandidateSummary(
      symbol: json['symbol'] as String? ?? '',
      name: json['name'] as String? ?? '',
      exchange: json['exchange'] as String? ?? '',
      currency: json['currency'] as String? ?? 'INR',
      latestPrice: (json['latest_price'] as num?)?.toDouble(),
      priceChangePct: (json['price_change_pct'] as num?)?.toDouble(),
      priceChangePeriod: json['price_change_period'] as String?,
      opportunityScore: (json['opportunity_score'] as num?)?.toDouble(),
      riskLevel: json['risk_level'] as String? ?? 'unavailable',
      sector: json['sector'] as String?,
      keySignals: (json['key_signals'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      warnings: (json['warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      dataQuality: json['data_quality'] as String? ?? 'unavailable',
      lastUpdated: json['last_updated'] != null
          ? DateTime.tryParse(json['last_updated'] as String)
          : null,
      dataTimestamp: json['data_timestamp'] != null
          ? DateTime.tryParse(json['data_timestamp'] as String)
          : null,
    );
  }
}

class WatchlistResponse {
  const WatchlistResponse({this.stocks = const [], this.isDemoMode = false});

  final List<CandidateSummary> stocks;
  final bool isDemoMode;

  factory WatchlistResponse.fromJson(Map<String, dynamic> json) =>
      WatchlistResponse(
        stocks: (json['stocks'] as List<dynamic>)
            .map((item) =>
                CandidateSummary.fromJson(item as Map<String, dynamic>))
            .toList(),
        isDemoMode: json['is_demo_mode'] as bool? ?? false,
      );
}

class CandidateListResponse {
  final List<CandidateSummary> candidates;
  final int total;
  final int offset;
  final int limit;
  final String? scanId;
  final DateTime? generatedAt;
  final List<String> warnings;
  final bool isDemoMode;

  const CandidateListResponse({
    required this.candidates,
    required this.total,
    required this.offset,
    required this.limit,
    this.scanId,
    this.generatedAt,
    required this.warnings,
    required this.isDemoMode,
  });

  factory CandidateListResponse.fromJson(Map<String, dynamic> json) {
    return CandidateListResponse(
      candidates: (json['candidates'] as List<dynamic>?)
              ?.map((e) => CandidateSummary.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      total: json['total'] as int? ?? 0,
      offset: json['offset'] as int? ?? 0,
      limit: json['limit'] as int? ?? 20,
      scanId: json['scan_id'] as String?,
      generatedAt: json['generated_at'] != null
          ? DateTime.tryParse(json['generated_at'] as String)
          : null,
      warnings: (json['warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      isDemoMode: json['is_demo_mode'] as bool? ?? false,
    );
  }
}

class TechnicalIndicators {
  final double? sma20;
  final double? sma50;
  final double? sma200;
  final double? rsi14;
  final double? priceChange1mPct;
  final double? priceChange3mPct;
  final double? priceChange6mPct;
  final double? priceChange1yPct;
  final double? volatility30dAnnualised;
  final bool? aboveSma20;
  final bool? aboveSma50;
  final bool? aboveSma200;
  final int observationsUsed;
  final DateTime? computedAt;

  const TechnicalIndicators({
    this.sma20,
    this.sma50,
    this.sma200,
    this.rsi14,
    this.priceChange1mPct,
    this.priceChange3mPct,
    this.priceChange6mPct,
    this.priceChange1yPct,
    this.volatility30dAnnualised,
    this.aboveSma20,
    this.aboveSma50,
    this.aboveSma200,
    required this.observationsUsed,
    this.computedAt,
  });

  factory TechnicalIndicators.fromJson(Map<String, dynamic> json) {
    return TechnicalIndicators(
      sma20: (json['sma_20'] as num?)?.toDouble(),
      sma50: (json['sma_50'] as num?)?.toDouble(),
      sma200: (json['sma_200'] as num?)?.toDouble(),
      rsi14: (json['rsi_14'] as num?)?.toDouble(),
      priceChange1mPct: (json['price_change_1m_pct'] as num?)?.toDouble(),
      priceChange3mPct: (json['price_change_3m_pct'] as num?)?.toDouble(),
      priceChange6mPct: (json['price_change_6m_pct'] as num?)?.toDouble(),
      priceChange1yPct: (json['price_change_1y_pct'] as num?)?.toDouble(),
      volatility30dAnnualised:
          (json['volatility_30d_annualised'] as num?)?.toDouble(),
      aboveSma20: json['above_sma_20'] as bool?,
      aboveSma50: json['above_sma_50'] as bool?,
      aboveSma200: json['above_sma_200'] as bool?,
      observationsUsed: json['observations_used'] as int? ?? 0,
      computedAt: json['computed_at'] != null
          ? DateTime.tryParse(json['computed_at'] as String)
          : null,
    );
  }
}

class FundamentalsData {
  final double? peRatio;
  final double? pbRatio;
  final double? dividendYield;
  final double? debtToEquity;
  final double? marketCap;
  final double? revenueGrowthYoy;
  final double? earningsGrowthYoy;
  final String? sector;
  final String? industry;
  final String? dataDate;
  final String? source;

  const FundamentalsData({
    this.peRatio,
    this.pbRatio,
    this.dividendYield,
    this.debtToEquity,
    this.marketCap,
    this.revenueGrowthYoy,
    this.earningsGrowthYoy,
    this.sector,
    this.industry,
    this.dataDate,
    this.source,
  });

  factory FundamentalsData.fromJson(Map<String, dynamic> json) {
    return FundamentalsData(
      peRatio: (json['pe_ratio'] as num?)?.toDouble(),
      pbRatio: (json['pb_ratio'] as num?)?.toDouble(),
      dividendYield: (json['dividend_yield'] as num?)?.toDouble(),
      debtToEquity: (json['debt_to_equity'] as num?)?.toDouble(),
      marketCap: (json['market_cap'] as num?)?.toDouble(),
      revenueGrowthYoy: (json['revenue_growth_yoy'] as num?)?.toDouble(),
      earningsGrowthYoy: (json['earnings_growth_yoy'] as num?)?.toDouble(),
      sector: json['sector'] as String?,
      industry: json['industry'] as String?,
      dataDate: json['data_date'] as String?,
      source: json['source'] as String?,
    );
  }
}

class ScoreComponent {
  final String name;
  final double? value;
  final double? rawValue;
  final double weight;
  final String direction;
  final String description;

  const ScoreComponent({
    required this.name,
    this.value,
    this.rawValue,
    required this.weight,
    required this.direction,
    required this.description,
  });

  factory ScoreComponent.fromJson(Map<String, dynamic> json) {
    return ScoreComponent(
      name: json['name'] as String? ?? '',
      value: (json['value'] as num?)?.toDouble(),
      rawValue: (json['raw_value'] as num?)?.toDouble(),
      weight: (json['weight'] as num?)?.toDouble() ?? 0,
      direction: json['direction'] as String? ?? '',
      description: json['description'] as String? ?? '',
    );
  }
}

class ScoreBreakdown {
  final double? totalScore;
  final List<ScoreComponent> components;
  final String modelVersion;
  final bool sufficientData;
  final List<String> missingInputs;
  final DateTime? computedAt;

  const ScoreBreakdown({
    this.totalScore,
    required this.components,
    required this.modelVersion,
    required this.sufficientData,
    required this.missingInputs,
    this.computedAt,
  });

  factory ScoreBreakdown.fromJson(Map<String, dynamic> json) {
    return ScoreBreakdown(
      totalScore: (json['total_score'] as num?)?.toDouble(),
      components: (json['components'] as List<dynamic>?)
              ?.map((e) => ScoreComponent.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      modelVersion: json['model_version'] as String? ?? 'v1.0',
      sufficientData: json['sufficient_data'] as bool? ?? false,
      missingInputs: (json['missing_inputs'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      computedAt: json['computed_at'] != null
          ? DateTime.tryParse(json['computed_at'] as String)
          : null,
    );
  }
}

class TickerAnalysis {
  final String symbol;
  final String name;
  final String exchange;
  final String currency;
  final double? latestPrice;
  final double? priceChangeAbs;
  final double? priceChangePct;
  final String? priceChangePeriod;
  final DateTime? dataTimestamp;
  final String? dataSource;
  final TechnicalIndicators? technicals;
  final FundamentalsData? fundamentals;
  final ScoreBreakdown score;
  final String? opportunitySummary;
  final List<String> supportingEvidence;
  final List<String> counterEvidence;
  final List<String> keyRisks;
  final List<String> dataQualityWarnings;
  final String suitabilityStatus;
  final List<String> suitabilityNotes;
  final String dataQuality;
  final String? scanId;
  final DateTime? analysisTimestamp;

  const TickerAnalysis({
    required this.symbol,
    required this.name,
    required this.exchange,
    required this.currency,
    this.latestPrice,
    this.priceChangeAbs,
    this.priceChangePct,
    this.priceChangePeriod,
    this.dataTimestamp,
    this.dataSource,
    this.technicals,
    this.fundamentals,
    required this.score,
    this.opportunitySummary,
    required this.supportingEvidence,
    required this.counterEvidence,
    required this.keyRisks,
    required this.dataQualityWarnings,
    required this.suitabilityStatus,
    required this.suitabilityNotes,
    required this.dataQuality,
    this.scanId,
    this.analysisTimestamp,
  });

  factory TickerAnalysis.fromJson(Map<String, dynamic> json) {
    return TickerAnalysis(
      symbol: json['symbol'] as String? ?? '',
      name: json['name'] as String? ?? '',
      exchange: json['exchange'] as String? ?? '',
      currency: json['currency'] as String? ?? 'INR',
      latestPrice: (json['latest_price'] as num?)?.toDouble(),
      priceChangeAbs: (json['price_change_abs'] as num?)?.toDouble(),
      priceChangePct: (json['price_change_pct'] as num?)?.toDouble(),
      priceChangePeriod: json['price_change_period'] as String?,
      dataTimestamp: json['data_timestamp'] != null
          ? DateTime.tryParse(json['data_timestamp'] as String)
          : null,
      dataSource: json['data_source'] as String?,
      technicals: json['technicals'] != null
          ? TechnicalIndicators.fromJson(
              json['technicals'] as Map<String, dynamic>)
          : null,
      fundamentals: json['fundamentals'] != null
          ? FundamentalsData.fromJson(
              json['fundamentals'] as Map<String, dynamic>)
          : null,
      score: ScoreBreakdown.fromJson(
          json['score'] as Map<String, dynamic>? ?? {}),
      opportunitySummary: json['opportunity_summary'] as String?,
      supportingEvidence: (json['supporting_evidence'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      counterEvidence: (json['counter_evidence'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      keyRisks: (json['key_risks'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      dataQualityWarnings: (json['data_quality_warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      suitabilityStatus:
          json['suitability_status'] as String? ?? 'unavailable',
      suitabilityNotes: (json['suitability_notes'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      dataQuality: json['data_quality'] as String? ?? 'unavailable',
      scanId: json['scan_id'] as String?,
      analysisTimestamp: json['analysis_timestamp'] != null
          ? DateTime.tryParse(json['analysis_timestamp'] as String)
          : null,
    );
  }
}

class PriceObservation {
  final String date;
  final double? open;
  final double? high;
  final double? low;
  final double close;
  final int? volume;
  final double? adjustedClose;

  const PriceObservation({
    required this.date,
    this.open,
    this.high,
    this.low,
    required this.close,
    this.volume,
    this.adjustedClose,
  });

  factory PriceObservation.fromJson(Map<String, dynamic> json) {
    return PriceObservation(
      date: json['date'] as String? ?? '',
      open: (json['open'] as num?)?.toDouble(),
      high: (json['high'] as num?)?.toDouble(),
      low: (json['low'] as num?)?.toDouble(),
      close: (json['close'] as num?)?.toDouble() ?? 0,
      volume: json['volume'] as int?,
      adjustedClose: (json['adjusted_close'] as num?)?.toDouble(),
    );
  }
}

class PriceHistoryResponse {
  final String symbol;
  final String currency;
  final String period;
  final String? startDate;
  final String? endDate;
  final List<PriceObservation> observations;
  final String? dataSource;
  final bool isAdjusted;
  final String dataQuality;
  final List<String> warnings;
  final DateTime? fetchedAt;

  const PriceHistoryResponse({
    required this.symbol,
    required this.currency,
    required this.period,
    this.startDate,
    this.endDate,
    required this.observations,
    this.dataSource,
    required this.isAdjusted,
    required this.dataQuality,
    required this.warnings,
    this.fetchedAt,
  });

  factory PriceHistoryResponse.fromJson(Map<String, dynamic> json) {
    return PriceHistoryResponse(
      symbol: json['symbol'] as String? ?? '',
      currency: json['currency'] as String? ?? 'INR',
      period: json['period'] as String? ?? '1y',
      startDate: json['start_date'] as String?,
      endDate: json['end_date'] as String?,
      observations: (json['observations'] as List<dynamic>?)
              ?.map((e) =>
                  PriceObservation.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      dataSource: json['data_source'] as String?,
      isAdjusted: json['is_adjusted'] as bool? ?? false,
      dataQuality: json['data_quality'] as String? ?? 'unavailable',
      warnings: (json['warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      fetchedAt: json['fetched_at'] != null
          ? DateTime.tryParse(json['fetched_at'] as String)
          : null,
    );
  }
}

class ComparisonField {
  final String fieldName;
  final String label;
  final String? unit;
  final Map<String, dynamic> values; // symbol → value (null = unavailable)

  const ComparisonField({
    required this.fieldName,
    required this.label,
    this.unit,
    required this.values,
  });

  factory ComparisonField.fromJson(Map<String, dynamic> json) {
    return ComparisonField(
      fieldName: json['field_name'] as String? ?? '',
      label: json['label'] as String? ?? '',
      unit: json['unit'] as String?,
      values: (json['values'] as Map<String, dynamic>?) ?? {},
    );
  }
}

class CompareResponse {
  final List<String> symbols;
  final String period;
  final List<ComparisonField> fields;
  final List<String> warnings;
  final DateTime? generatedAt;

  const CompareResponse({
    required this.symbols,
    required this.period,
    required this.fields,
    required this.warnings,
    this.generatedAt,
  });

  factory CompareResponse.fromJson(Map<String, dynamic> json) {
    return CompareResponse(
      symbols: (json['symbols'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      period: json['period'] as String? ?? '',
      fields: (json['fields'] as List<dynamic>?)
              ?.map((e) =>
                  ComparisonField.fromJson(e as Map<String, dynamic>))
              .toList() ??
          [],
      warnings: (json['warnings'] as List<dynamic>?)
              ?.map((e) => e as String)
              .toList() ??
          [],
      generatedAt: json['generated_at'] != null
          ? DateTime.tryParse(json['generated_at'] as String)
          : null,
    );
  }
}

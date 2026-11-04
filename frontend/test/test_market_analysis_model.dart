import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/market_analysis.dart';

void main() {
  group('MarketAnalysis Models Serialization Tests', () {
    test('CandidateSummary parses correctly with null score', () {
      final json = {
        'symbol': 'TCS',
        'name': 'Tata Consultancy Services',
        'exchange': 'NSE',
        'currency': 'INR',
        'sector': 'Technology',
        'latest_price': 3850.50,
        'price_change_pct': 1.25,
        'opportunity_score': null,
        'risk_level': 'low',
        'key_signals': ['Strong balance sheet'],
        'warnings': [],
        'data_quality': 'fresh',
        'last_updated': '2026-10-17T12:00:00Z',
      };

      final candidate = CandidateSummary.fromJson(json);
      expect(candidate.symbol, 'TCS');
      expect(candidate.name, 'Tata Consultancy Services');
      expect(candidate.opportunityScore, isNull);
      expect(candidate.riskLevel, 'low');
      expect(candidate.latestPrice, 3850.50);
      expect(candidate.priceChangePct, 1.25);
    });

    test('CandidateSummary handles missing optional numeric fields without defaulting to zero', () {
      final json = {
        'symbol': 'RELIANCE',
        'name': 'Reliance Industries',
        'exchange': 'NSE',
      };

      final candidate = CandidateSummary.fromJson(json);
      expect(candidate.latestPrice, isNull);
      expect(candidate.priceChangePct, isNull);
      expect(candidate.opportunityScore, isNull);
      expect(candidate.riskLevel, 'unavailable');
    });

    test('TechnicalIndicators preserves nulls when indicators cannot be computed', () {
      final json = {
        'rsi_14': null,
        'sma_20': null,
        'sma_50': 2500.0,
        'sma_200': null,
        'above_sma_50': true,
        'above_sma_200': null,
        'volatility_30d_annualised': 0.22,
        'observations_used': 60,
      };

      final technicals = TechnicalIndicators.fromJson(json);
      expect(technicals.rsi14, isNull);
      expect(technicals.sma20, isNull);
      expect(technicals.sma50, 2500.0);
      expect(technicals.aboveSma50, isTrue);
      expect(technicals.aboveSma200, isNull);
      expect(technicals.observationsUsed, 60);
    });

    test('TickerAnalysis parses supporting and counter evidence and suitability', () {
      final json = {
        'symbol': 'INFY',
        'name': 'Infosys Ltd',
        'exchange': 'NSE',
        'currency': 'INR',
        'latest_price': 1650.0,
        'score': {
          'total_score': 74.5,
          'model_version': 'opportunity_v1',
          'sufficient_data': true,
          'components': [
            {
              'name': 'Valuation',
              'weight': 0.3,
              'raw_value': 22.5,
              'value': 70.0,
              'direction': 'neutral',
              'description': 'Reasonable valuation',
            }
          ],
          'missing_inputs': [],
          'computed_at': '2026-10-17T12:00:00Z',
        },
        'technicals': {
          'rsi_14': 52.0,
          'observations_used': 100,
        },
        'fundamentals': {
          'pe_ratio': 24.5,
        },
        'supporting_evidence': ['RSI in balanced zone (52.0)'],
        'counter_evidence': ['P/E is slightly elevated'],
        'key_risks': ['Tech sector slowdown'],
        'suitability_status': 'suitable',
        'suitability_notes': ['Suitable for Moderate risk tolerance'],
        'data_quality_warnings': ['Using demo market data'],
        'data_quality': 'fresh',
      };

      final analysis = TickerAnalysis.fromJson(json);
      expect(analysis.symbol, 'INFY');
      expect(analysis.score.totalScore, 74.5);
      expect(analysis.score.sufficientData, isTrue);
      expect(analysis.supportingEvidence.length, 1);
      expect(analysis.counterEvidence.length, 1);
      expect(analysis.dataQualityWarnings.length, 1);
      expect(analysis.suitabilityNotes.first, contains('Moderate'));
    });

    test('CompareResponse correctly maps fields list', () {
      final json = {
        'symbols': ['TCS', 'INFY'],
        'period': '1y',
        'fields': [
          {
            'field_name': 'pe_ratio',
            'label': 'P/E Ratio',
            'values': {
              'TCS': 28.5,
              'INFY': 24.2,
            },
          },
          {
            'field_name': 'rsi_14',
            'label': 'RSI (14)',
            'values': {
              'TCS': 55.0,
              'INFY': null,
            },
          }
        ],
        'warnings': ['Demo mode active'],
        'generated_at': '2026-10-17T12:00:00Z',
      };

      final compare = CompareResponse.fromJson(json);
      expect(compare.symbols, ['TCS', 'INFY']);
      expect(compare.fields.length, 2);
      expect(compare.fields[0].values['TCS'], 28.5);
      expect(compare.fields[1].values['INFY'], isNull);
    });
  });
}

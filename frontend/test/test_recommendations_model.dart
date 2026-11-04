import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/recommendations.dart';

void main() {
  group('PersonalizedRecommendationResponse model serialization', () {
    test('parses complete recommendation response json', () {
      final json = {
        'user_id': 'user_123',
        'has_risk_profile': true,
        'risk_category_used': 'Moderate',
        'generated_at': '2026-11-02T12:00:00Z',
        'surplus': {
          'monthly_surplus': 25000.0,
          'emergency_fund_status': 'adequate',
          'emergency_months_covered': 4.5,
          'sufficient_data': true,
          'constraints_applied': ['Preserved 10% discretionary floor.'],
        },
        'regime': {
          'regime': 'Bull',
          'confidence': 'high',
          'description': 'Price above SMA-200 with positive return.',
        },
        'allocation': {
          'total_monthly': 25000.0,
          'regime_used': 'Bull',
          'risk_category_used': 'Moderate',
          'constraints': ['Adjusted for Bull market regime.'],
          'allocations': [
            {
              'asset_class': 'Large-Cap Equity',
              'weight_pct': 45.0,
              'monthly_amount': 11250.0,
              'rationale': 'Core holdings.',
              'description': 'Large cap stocks.',
            },
            {
              'asset_class': 'Debt/Fixed Income',
              'weight_pct': 25.0,
              'monthly_amount': 6250.0,
              'rationale': 'Defensive baseline.',
              'description': 'Fixed deposits and bonds.',
            },
          ],
        },
        'recommendations': [
          {
            'rank': 1,
            'symbol': 'TCS',
            'name': 'Tata Consultancy Services',
            'personalized_score': 88.5,
            'opportunity_score': 82.0,
            'suitability_status': 'suitable',
            'suitability_notes': ['Low volatility matches risk profile.'],
            'asset_class_bucket': 'Large-Cap Equity',
            'allocation_for_bucket_pct': 45.0,
            'key_signals': ['Above SMA-200', 'RSI Neutral'],
            'risk_level': 'low',
            'sector': 'Technology',
            'latest_price': 3850.0,
            'price_change_pct': 1.8,
          },
        ],
        'non_equity_guidance': [
          {
            'asset_class': 'Debt/Fixed Income',
            'monthly_amount': 6250.0,
            'weight_pct': 25.0,
            'description': 'Allocate to liquid mutual funds or fixed deposits.',
            'rationale': 'Capital preservation.',
          },
        ],
        'framing': {
          'framing_hint': 'Growth-oriented with capital protection.',
          'risk_category_used': 'Moderate',
          'risk_profile_available': true,
        },
        'narrative': 'Your monthly investable surplus is ₹25,000.',
        'disclaimer': 'For informational purposes only.',
        'warnings': [],
      };

      final response = PersonalizedRecommendationResponse.fromJson(json);

      expect(response.userId, 'user_123');
      expect(response.hasRiskProfile, true);
      expect(response.riskCategoryUsed, 'Moderate');
      expect(response.surplus.monthlySurplus, 25000.0);
      expect(response.surplus.emergencyFundStatus, 'adequate');
      expect(response.surplus.emergencyMonthsCovered, 4.5);
      expect(response.surplus.sufficientData, true);
      expect(response.regime.regime, 'Bull');
      expect(response.allocation.allocations.length, 2);
      expect(response.allocation.allocations[0].assetClass, 'Large-Cap Equity');
      expect(response.allocation.allocations[0].weightPct, 45.0);
      expect(response.allocation.allocations[0].monthlyAmount, 11250.0);
      expect(response.recommendations.length, 1);
      expect(response.recommendations[0].rank, 1);
      expect(response.recommendations[0].symbol, 'TCS');
      expect(response.recommendations[0].personalizedScore, 88.5);
      expect(response.recommendations[0].suitabilityStatus, 'suitable');
      expect(response.nonEquityGuidance.length, 1);
      expect(response.nonEquityGuidance[0].assetClass, 'Debt/Fixed Income');
      expect(response.nonEquityGuidance[0].monthlyAmount, 6250.0);
    });

    test('handles missing or null optional fields gracefully without defaulting to zero', () {
      final json = {
        'user_id': 'user_456',
        'has_risk_profile': false,
        'risk_category_used': 'Moderate',
        'surplus': {
          'monthly_surplus': 0.0,
          'emergency_fund_status': 'unknown',
          'emergency_months_covered': null,
          'sufficient_data': false,
          'constraints_applied': [],
        },
        'regime': {
          'regime': 'Uncertain',
          'confidence': 'none',
          'description': 'Insufficient price data.',
        },
        'allocation': {
          'total_monthly': 0.0,
          'regime_used': 'Uncertain',
          'risk_category_used': 'Moderate',
          'constraints': [],
          'allocations': [],
        },
        'recommendations': [
          {
            'rank': 1,
            'symbol': 'UNKNOWN',
            'name': 'Unknown Corp',
            'personalized_score': 50.0,
            'opportunity_score': null,
            'suitability_status': 'unavailable',
            'suitability_notes': [],
            'asset_class_bucket': 'Large-Cap Equity',
            'allocation_for_bucket_pct': 0.0,
            'key_signals': [],
            'risk_level': 'unavailable',
            'sector': null,
            'latest_price': null,
            'price_change_pct': null,
          },
        ],
        'non_equity_guidance': [],
        'framing': {
          'framing_hint': '',
          'risk_category_used': 'Moderate',
          'risk_profile_available': false,
        },
        'narrative': '',
        'disclaimer': '',
        'warnings': ['Insufficient data.'],
      };

      final response = PersonalizedRecommendationResponse.fromJson(json);

      expect(response.surplus.emergencyMonthsCovered, isNull);
      expect(response.recommendations[0].opportunityScore, isNull);
      expect(response.recommendations[0].sector, isNull);
      expect(response.recommendations[0].latestPrice, isNull);
      expect(response.recommendations[0].priceChangePct, isNull);
    });
  });
}

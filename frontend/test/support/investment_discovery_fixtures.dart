import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/data/models/recommendations.dart';

final discoveryOverview = MarketOverview.fromJson({
  'benchmark': {
    'name': 'NIFTY 50',
    'latest_value': 24520.65,
    'change_pct': 0.84,
    'change_period': '1d'
  },
  'candidates_analyzed': 54,
  'candidates_with_scores': 48,
  'market_regime_available': true,
  'market_regime': 'Bull',
  'last_scan_at': '2026-11-20T12:00:00Z',
  'data_freshness': 'fresh',
});

final discoveryStocks = [
  for (final (symbol, name, sector, price, score) in [
    ('INFY.NS', 'Infosys Limited', 'Information technology', 1842.50, 84.0),
    ('HDFCBANK.NS', 'HDFC Bank Limited', 'Financial services', 1724.80, 79.0),
    (
      'TITAN.NS',
      'Titan Company Limited',
      'Consumer discretionary',
      3250.0,
      76.0
    ),
    ('RELIANCE.NS', 'Reliance Industries Limited', 'Diversified', 2945.0, 72.0),
  ])
    CandidateSummary.fromJson({
      'symbol': symbol,
      'name': name,
      'sector': sector,
      'exchange': 'NSE',
      'currency': 'INR',
      'latest_price': price,
      'opportunity_score': score,
      'price_change_pct': 1.24,
      'price_change_period': '1d',
      'risk_level': 'moderate',
      'data_quality': 'good',
      'key_signals': [
        'Positive earnings momentum',
        'Above the 200-day average'
      ],
    }),
];

final discoveryRecommendations = PersonalizedRecommendationResponse.fromJson({
  'has_risk_profile': true,
  'risk_category_used': 'Moderate',
  'scan_completed_at': '2026-11-20T12:00:00Z',
  'surplus': {
    'monthly_surplus': 18500,
    'sufficient_data': true,
    'emergency_fund_status': 'adequate',
    'emergency_months_covered': 6.2
  },
  'regime': {
    'regime': 'Bull',
    'description':
        'Positive market momentum. Keep your allocation aligned with your risk profile.'
  },
  'allocation': {
    'total_monthly': 18500,
    'risk_category_used': 'Moderate',
    'regime_used': 'Bull',
    'allocations': [
      {
        'asset_class': 'Large-Cap Equity',
        'weight_pct': 50,
        'monthly_amount': 9250
      },
      {
        'asset_class': 'Mid/Small-Cap Equity',
        'weight_pct': 15,
        'monthly_amount': 2775
      },
      {
        'asset_class': 'Debt/Fixed Income',
        'weight_pct': 25,
        'monthly_amount': 4625
      },
      {
        'asset_class': 'Gold/Commodity',
        'weight_pct': 10,
        'monthly_amount': 1850
      },
    ]
  },
  'recommendations': [
    for (var i = 0; i < 3; i++)
      {
        'rank': i + 1,
        'symbol': discoveryStocks[i].symbol,
        'name': discoveryStocks[i].name,
        'sector': discoveryStocks[i].sector,
        'asset_class_bucket': 'Large-Cap Equity',
        'personalized_score': 88 - i * 4,
        'opportunity_score': discoveryStocks[i].opportunityScore,
        'latest_price': discoveryStocks[i].latestPrice,
        'price_change_pct': 1.24,
        'suitability_status': i == 2 ? 'caution' : 'suitable',
        'risk_level': 'moderate',
        'key_signals': discoveryStocks[i].keySignals,
        'suitability_notes':
            i == 2 ? ['Review concentration before increasing exposure.'] : [],
      }
  ],
  'non_equity_guidance': [
    {
      'asset_class': 'Debt/Fixed Income',
      'monthly_amount': 4625,
      'weight_pct': 25,
      'description':
          'Use high-quality debt instruments for the stability portion of your plan.',
      'rationale':
          'Balances equity exposure with a lower-volatility allocation.'
    }
  ],
  'narrative':
      'Your plan balances growth with stability. Review your emergency reserves before committing to a recurring investment.',
  'disclaimer':
      'Illustrative research, not financial advice. Investment returns are not guaranteed.',
});

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/investments/models/investment_plan.dart';
import 'package:frontend/features/investments/providers/investment_plan_provider.dart';
import 'package:frontend/features/risk_profile/models/risk_profile.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';

class MemoryPlanRepository extends InvestmentPlanRepository {
  MemoryPlanRepository() : super(ApiClient.instance);
  InvestmentPlan? saved;
  bool fail = false;
  int saves = 0;
  @override
  Future<InvestmentPlan?> load() async => saved;
  @override
  Future<InvestmentPlan> save(InvestmentPlan plan) async {
    saves++;
    if (fail) throw StateError('offline');
    saved = InvestmentPlan.fromJson(
        {...plan.toJson(), 'updated_at': '2026-11-20T12:00:00Z'});
    return saved!;
  }
}

class PlanRisk extends RiskProfileNotifier {
  PlanRisk(super.ref);
  @override
  Future<void> loadProfile() async {
    state = AsyncValue.data(RiskProfileMeResponse.fromJson({
      'has_profile': true,
      'profile': {
        'final_category': 'Moderate',
        'goals': [
          {
            'goal_type': 'education',
            'target_amount': 600000,
            'horizon_years': 5,
            'effective_category': 'Moderate'
          },
          {
            'goal_type': 'home_purchase',
            'target_amount': 1000000,
            'horizon_years': 3,
            'effective_category': 'Conservative',
            'may_need_early_withdrawal': true
          },
        ]
      },
    }));
  }
}

PersonalizedRecommendationResponse planRecommendations(
        {double surplus = 10000,
        bool ready = true,
        bool stale = false,
        bool demo = false}) =>
    PersonalizedRecommendationResponse.fromJson({
      'has_risk_profile': ready,
      'risk_category_used': 'Moderate',
      'is_stale': stale,
      'is_demo_mode': demo,
      'scan_completed_at': '2026-11-20T12:00:00Z',
      'surplus': {
        'monthly_surplus': surplus,
        'sufficient_data': ready,
        'emergency_fund_status': 'adequate'
      },
      'allocation': {
        'risk_category_used': 'Moderate',
        'allocations': [
          {
            'asset_class': 'Large-Cap Equity',
            'weight_pct': 50,
            'rationale': 'Long-term growth'
          },
          {
            'asset_class': 'Debt/Fixed Income',
            'weight_pct': 30,
            'rationale': 'Stability'
          },
          {
            'asset_class': 'Gold/Commodity',
            'weight_pct': 20,
            'rationale': 'Diversification'
          },
        ]
      },
    });

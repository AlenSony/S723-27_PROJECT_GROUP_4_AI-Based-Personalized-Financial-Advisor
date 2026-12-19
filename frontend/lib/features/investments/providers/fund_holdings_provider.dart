import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../risk_profile/providers/risk_profile_provider.dart';
import '../models/fund_holdings.dart';
import 'investment_plan_provider.dart';

const holdingsPath = '/mutual-funds/holdings';

final fundHoldingsProvider =
    FutureProvider.autoDispose<FundHoldings>((ref) async {
  if (ref.watch(financialDataVersionProvider).token == null) {
    throw StateError('Sign in to monitor your funds.');
  }
  ref.watch(investmentPlanProvider);
  ref.watch(riskProfileProvider);
  return FundHoldings.fromJson(
      await ref.watch(apiClientProvider).get(holdingsPath));
});

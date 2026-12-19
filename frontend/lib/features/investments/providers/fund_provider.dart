import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../risk_profile/providers/risk_profile_provider.dart';
import '../models/fund_portfolio.dart';
import 'investment_plan_provider.dart';

final fundPortfolioProvider =
    FutureProvider.autoDispose<FundPortfolio>((ref) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) throw StateError('Sign in to view mutual funds.');
  ref.watch(investmentPlanProvider);
  ref.watch(riskProfileProvider);
  final json =
      await ref.watch(apiClientProvider).get('/mutual-funds/recommendations');
  return FundPortfolio.fromJson(json);
});

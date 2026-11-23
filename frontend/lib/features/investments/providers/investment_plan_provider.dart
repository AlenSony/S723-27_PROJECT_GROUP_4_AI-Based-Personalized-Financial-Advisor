import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/investment_plan.dart';

final investmentPlanRepositoryProvider =
    Provider((ref) => InvestmentPlanRepository(ref.watch(apiClientProvider)));

class InvestmentPlanRepository {
  InvestmentPlanRepository(this.client);
  final ApiClient client;
  Future<InvestmentPlan?> load() async {
    final data = await client.get('/investment-plan');
    return data['plan'] == null
        ? null
        : InvestmentPlan.fromJson(data['plan'] as Map<String, dynamic>);
  }

  Future<InvestmentPlan> save(InvestmentPlan plan) async {
    final data = await client.post('/investment-plan', data: plan.toJson());
    return InvestmentPlan.fromJson(data['plan'] as Map<String, dynamic>);
  }
}

final investmentPlanProvider = StateNotifierProvider.autoDispose<
    InvestmentPlanNotifier, AsyncValue<InvestmentPlan?>>((ref) {
  final token = ref.watch(authSessionTokenProvider);
  return InvestmentPlanNotifier(ref.watch(investmentPlanRepositoryProvider),
      signedIn: token != null);
});

class InvestmentPlanNotifier
    extends StateNotifier<AsyncValue<InvestmentPlan?>> {
  InvestmentPlanNotifier(this.repository, {required this.signedIn})
      : super(const AsyncValue.loading()) {
    load();
  }
  final InvestmentPlanRepository repository;
  final bool signedIn;
  Future<void> load() async {
    state = const AsyncValue.loading();
    try {
      final plan = signedIn ? await repository.load() : null;
      if (mounted) state = AsyncValue.data(plan);
    } catch (error, stack) {
      if (mounted) state = AsyncValue.error(error, stack);
    }
  }

  Future<void> save(InvestmentPlan plan) async {
    if (!signedIn) throw StateError('Sign in to save your plan.');
    final saved = await repository.save(plan);
    if (mounted) state = AsyncValue.data(saved);
  }
}

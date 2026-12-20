import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/fund_history.dart';

final fundCatalogueProvider =
    FutureProvider.autoDispose<List<ResearchFund>>((ref) async {
  if (ref.watch(authSessionTokenProvider) == null) return [];
  final data =
      await ref.watch(apiClientProvider).get('/mutual-funds/catalogue');
  return (data['funds'] as List).map((f) => ResearchFund.fromJson(f)).toList();
});

// Immutable arguments keep an older response from replacing a newer selection.
final historyProvider =
    FutureProvider.autoDispose.family<FundHistory, String>((ref, body) async {
  if (ref.watch(authSessionTokenProvider) == null) {
    throw StateError('Sign in to compare funds.');
  }
  final data = await ref.watch(apiClientProvider).post('/mutual-funds/history',
      data: jsonDecode(body) as Map<String, dynamic>);
  return FundHistory.fromJson(data);
});

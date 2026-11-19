import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';

/// Current monthly totals across all uploaded statements.
final monthlySummariesProvider =
    FutureProvider.autoDispose<List<MonthlySummary>>((ref) async {
  if (ref.watch(financialDataVersionProvider).token == null) return [];
  final response =
      await ref.watch(apiClientProvider).get('/auth/me/financial-overview');
  return (response['monthly'] as List? ?? [])
      .whereType<Map<String, dynamic>>()
      .map(MonthlySummary.fromJson)
      .toList();
});

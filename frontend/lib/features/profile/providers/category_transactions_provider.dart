import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';

final transactionCategoriesProvider =
    FutureProvider.autoDispose<Map<String, dynamic>>((ref) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) return {'categories': [], 'total': 0};
  return ref.watch(apiClientProvider).get('/transactions/categories');
});

final monthlyCategoriesProvider = FutureProvider.autoDispose
    .family<Map<String, dynamic>, String>((ref, month) async {
  if (ref.watch(financialDataVersionProvider).token == null) return {};
  return ref.watch(apiClientProvider).get(Uri(
        path: '/transactions/categories',
        queryParameters: {'month': month},
      ).toString());
});

typedef CategoryPage = ({String? category, int offset, String? month});
final categoryTransactionsProvider = FutureProvider.autoDispose
    .family<Map<String, dynamic>, CategoryPage>((ref, page) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) return {'transactions': [], 'total': 0};
  final uri = Uri(path: '/transactions', queryParameters: {
    if (page.category != null)
      'category': page.category!
    else
      'loan_evidence': 'true',
    if (page.month != null) 'month': page.month!,
    'offset': '${page.offset}',
    'limit': '50',
  });
  return ref.watch(apiClientProvider).get(uri.toString());
});

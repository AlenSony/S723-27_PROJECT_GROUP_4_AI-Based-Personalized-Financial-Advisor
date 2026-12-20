import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exceptions.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../models/repayment_tracker.dart';

final trackerClientProvider = Provider.autoDispose<ApiClient>((ref) {
  if (ref.watch(financialDataVersionProvider).token == null) {
    throw const ServerException('Sign in again', statusCode: 401);
  }
  return ref.watch(apiClientProvider);
});

final loanBookProvider = FutureProvider.autoDispose<LoanBook>((ref) async {
  ref.watch(financialDataVersionProvider);
  final api = ref.watch(trackerClientProvider);
  final result = await Future.wait([
    api.getList('${ApiEndpoints.loans}?include_progress=true'),
    api.getList('${ApiEndpoints.loanMatches}?status=all'),
  ]);
  return LoanBook(result.first, result.last);
});

final repaymentScheduleProvider = FutureProvider.autoDispose
    .family<List<Instalment>, String>((ref, loanId) async {
  ref.watch(financialDataVersionProvider);
  final rows = await ref
      .watch(trackerClientProvider)
      .getList(ApiEndpoints.loanSchedule(loanId));
  return rows.map(Instalment.fromJson).toList();
});

void refreshRepayments(WidgetRef ref) {
  ref.invalidate(loanBookProvider);
  // Each schedule row embeds its full payment and reversal history.
  ref.invalidate(repaymentScheduleProvider);
}

// Keep the write alive if the owner leaves the review card before HTTP returns.
// Never invalidate a later user's data on completion of a previous session.
final repaymentWriterProvider = Provider((ref) {
  var disposed = false;
  ref.onDispose(() => disposed = true);
  return (String path, Json body) async {
    final session = ref.read(financialDataVersionProvider).token;
    await ref.read(trackerClientProvider).post(path, data: body);
    if (!disposed && ref.read(financialDataVersionProvider).token == session) {
      ref.invalidate(loanBookProvider);
      ref.invalidate(repaymentScheduleProvider);
    }
  };
});

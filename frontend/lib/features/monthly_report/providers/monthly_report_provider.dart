import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';
import '../models/monthly_report_model.dart';

final monthlyReportProvider = Provider<MonthlyReport?>((ref) {
  final uploadState = ref.watch(statementUploadProvider);
  if (uploadState is Success) {
    return uploadState.result.monthlyReport;
  }
  return null;
});

final monthlyReportJobProvider = FutureProvider.autoDispose
    .family<StatementResult?, String>((ref, jobId) async {
  if (ref.watch(financialDataVersionProvider).token == null) return null;
  final result =
      await ref.watch(apiClientProvider).get('/statements/result/$jobId');
  return StatementResult.fromJson(result);
});

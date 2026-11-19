import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../auth/providers/auth_provider.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';
import '../models/monthly_report_model.dart';

final monthlyReportProvider = Provider<MonthlyReport?>((ref) {
  final uploadState = ref.watch(statementUploadProvider);
  if (uploadState is Success) {
    return uploadState.result.monthlyReport;
  }
  return null;
});

final monthlyReportJobProvider =
    FutureProvider.family<MonthlyReport?, String>((ref, jobId) async {
  if (ref.watch(authSessionTokenProvider) == null) return null;
  final result =
      await ref.watch(apiClientProvider).get('/statements/result/$jobId');
  if (result['monthly_report'] != null) {
    return MonthlyReport.fromJson(
        result['monthly_report'] as Map<String, dynamic>);
  }
  return null;
});

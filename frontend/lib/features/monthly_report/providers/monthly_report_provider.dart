import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';
import '../models/monthly_report_model.dart';

final monthlyReportProvider = Provider<MonthlyReport?>((ref) {
  final uploadState = ref.watch(statementUploadProvider);
  if (uploadState is Success) {
    return uploadState.result.monthlyReport;
  }
  return null;
});

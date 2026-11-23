import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/dashboard_models.dart';
import '../../monthly_report/models/monthly_report_model.dart';

/// One all-history report, independent of the selected month on detail screens.
final cumulativeReportProvider =
    FutureProvider.autoDispose<MonthlyReport>((ref) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) return MonthlyReport.fromJson({});
  final data = await ref.watch(apiClientProvider).get('/statements/summary');
  return MonthlyReport.fromJson(data);
});

/// Currently active statement month in YYYY-MM format.
final dashboardMonthProvider = StateProvider<String>((ref) {
  ref.watch(authSessionTokenProvider);
  final now = DateTime.now();
  return '${now.year}-${now.month.toString().padLeft(2, '0')}';
});

/// Fetches comprehensive 10-widget decision-focused summary for the selected month.
final dashboardSummaryProvider =
    FutureProvider.autoDispose<DashboardSummaryData>((ref) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) return DashboardSummaryData.fromJson({});
  final month = ref.watch(dashboardMonthProvider);
  final endpoint = ApiEndpoints.dashboardSummary(month);
  final result = await ref.watch(apiClientProvider).get(endpoint);
  return DashboardSummaryData.fromJson(result);
});

/// Fetches balanced Cash Flow Sankey network for the selected month.
final dashboardCashflowProvider =
    FutureProvider.autoDispose<DashboardCashflowData>((ref) async {
  final version = ref.watch(financialDataVersionProvider);
  if (version.token == null) return DashboardCashflowData.fromJson({});
  final month = ref.watch(dashboardMonthProvider);
  final endpoint = ApiEndpoints.dashboardCashflow(month);
  final result = await ref.watch(apiClientProvider).get(endpoint);
  return DashboardCashflowData.fromJson(result);
});

/// Alias provider for existing Sankey callers.
final sankeyDataProvider = dashboardCashflowProvider;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../models/dashboard_models.dart';

/// Currently active statement month in YYYY-MM format.
final dashboardMonthProvider = StateProvider<String>((ref) {
  final now = DateTime.now();
  return '${now.year}-${now.month.toString().padLeft(2, '0')}';
});

/// Fetches comprehensive 10-widget decision-focused summary for the selected month.
final dashboardSummaryProvider =
    FutureProvider.autoDispose<DashboardSummaryData>((ref) async {
  final month = ref.watch(dashboardMonthProvider);
  final endpoint = ApiEndpoints.dashboardSummary(month);
  final result = await ApiClient.instance.get(endpoint);
  return DashboardSummaryData.fromJson(result);
});

/// Fetches balanced Cash Flow Sankey network for the selected month.
final dashboardCashflowProvider =
    FutureProvider.autoDispose<DashboardCashflowData>((ref) async {
  final month = ref.watch(dashboardMonthProvider);
  final endpoint = ApiEndpoints.dashboardCashflow(month);
  final result = await ApiClient.instance.get(endpoint);
  return DashboardCashflowData.fromJson(result);
});

/// Alias provider for existing Sankey callers.
final sankeyDataProvider = dashboardCashflowProvider;

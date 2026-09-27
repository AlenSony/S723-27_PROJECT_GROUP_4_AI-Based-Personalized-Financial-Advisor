import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../models/dashboard_models.dart';

final dashboardMonthProvider = StateProvider<String>((ref) {
  final now = DateTime.now();
  return '${now.year}-${now.month.toString().padLeft(2, '0')}';
});

final sankeyDataProvider = FutureProvider.autoDispose<SankeyData>((ref) async {
  final month = ref.watch(dashboardMonthProvider);
  final result = await ApiClient.instance.get('/analytics/sankey?month=$month');
  return SankeyData.fromJson(result);
});

final spendTypeBreakdownProvider = FutureProvider.autoDispose<SpendTypeBreakdown>((ref) async {
  final month = ref.watch(dashboardMonthProvider);
  final result = await ApiClient.instance.get('/analytics/spend-type-breakdown?month=$month');
  return SpendTypeBreakdown.fromJson(result);
});

final runwayDataProvider = FutureProvider.autoDispose<RunwayData>((ref) async {
  final result = await ApiClient.instance.get('/analytics/runway?n_months=3');
  return RunwayData.fromJson(result);
});

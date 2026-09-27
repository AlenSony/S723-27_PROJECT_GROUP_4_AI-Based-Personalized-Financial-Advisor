import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../monthly_report/models/monthly_report_model.dart';

// ── Models ───────────────────────────────────────────────────────────────────

class HistoryItem {
  final String jobId;
  final String status;
  final String filename;
  final DateTime createdAt;
  final String? error;

  HistoryItem({
    required this.jobId,
    required this.status,
    required this.filename,
    required this.createdAt,
    this.error,
  });

  factory HistoryItem.fromJson(Map<String, dynamic> json) {
    return HistoryItem(
      jobId: json['job_id'] as String? ?? json['id'] as String? ?? '',
      status: json['status'] as String? ?? 'processing',
      filename: json['filename'] as String? ?? 'statement.csv',
      createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime.now(),
      error: json['error'] as String?,
    );
  }
}

// ── State ────────────────────────────────────────────────────────────────────

class ProfileState {
  final bool isLoading;
  final bool isAggregating;
  final bool hasFetched;
  final List<HistoryItem> history;
  final String? errorMessage;
  final List<MonthlyIncomeExpense> cumulativeMonthly;
  final int overlappingMonthsCount;

  ProfileState({
    this.isLoading = false,
    this.isAggregating = false,
    this.hasFetched = false,
    this.history = const [],
    this.errorMessage,
    this.cumulativeMonthly = const [],
    this.overlappingMonthsCount = 0,
  });

  ProfileState copyWith({
    bool? isLoading,
    bool? isAggregating,
    bool? hasFetched,
    List<HistoryItem>? history,
    String? errorMessage,
    List<MonthlyIncomeExpense>? cumulativeMonthly,
    int? overlappingMonthsCount,
  }) {
    return ProfileState(
      isLoading: isLoading ?? this.isLoading,
      isAggregating: isAggregating ?? this.isAggregating,
      hasFetched: hasFetched ?? this.hasFetched,
      history: history ?? this.history,
      errorMessage: errorMessage ?? this.errorMessage,
      cumulativeMonthly: cumulativeMonthly ?? this.cumulativeMonthly,
      overlappingMonthsCount: overlappingMonthsCount ?? this.overlappingMonthsCount,
    );
  }
}

// ── Provider ─────────────────────────────────────────────────────────────────

final profileProvider = StateNotifierProvider<ProfileNotifier, ProfileState>((ref) {
  return ProfileNotifier(ApiClient.instance);
});

class ProfileNotifier extends StateNotifier<ProfileState> {
  final ApiClient _apiClient;

  ProfileNotifier(this._apiClient) : super(ProfileState());

  Future<void> refresh() async {
    try {
      state = state.copyWith(isLoading: true, errorMessage: null);
      
      final historyResponse = await _apiClient.get('/statements/history?limit=50');
      final items = (historyResponse['items'] as List<dynamic>? ?? [])
          .map((e) => HistoryItem.fromJson(e as Map<String, dynamic>))
          .toList();
          
      state = state.copyWith(isLoading: false, hasFetched: true, history: items, isAggregating: true);
      
      // Fetch results for completed jobs to build cumulative analysis
      await _aggregateResults(items);
      
    } catch (e) {
      state = state.copyWith(
        isLoading: false, 
        isAggregating: false,
        hasFetched: true,
        errorMessage: 'Failed to load profile data: $e',
      );
    }
  }

  Future<void> _aggregateResults(List<HistoryItem> items) async {
    try {
      final doneItems = items.where((i) => i.status == 'done').toList();
      
      final Map<String, MonthlyIncomeExpense> mergedMonths = {};
      int overlaps = 0;
      
      for (final item in doneItems) {
        try {
          final result = await _apiClient.get('/statements/result/${item.jobId}');
          
          if (result['monthly_report'] != null) {
            final report = MonthlyReport.fromJson(result['monthly_report'] as Map<String, dynamic>);
            
            for (final monthData in report.monthly) {
              if (mergedMonths.containsKey(monthData.month)) {
                overlaps++;
                final existing = mergedMonths[monthData.month]!;
                
                // Simple merge for the fallback logic
                final mergedCats = Map<String, double>.from(existing.expenditureByCategory);
                monthData.expenditureByCategory.forEach((k, v) {
                  mergedCats[k] = (mergedCats[k] ?? 0) + v;
                });
                
                mergedMonths[monthData.month] = MonthlyIncomeExpense(
                  month: monthData.month,
                  isPartialMonth: existing.isPartialMonth && monthData.isPartialMonth,
                  totalIncome: existing.totalIncome + monthData.totalIncome,
                  salaryIncome: existing.salaryIncome + monthData.salaryIncome,
                  otherIncome: existing.otherIncome + monthData.otherIncome,
                  totalExpenditure: existing.totalExpenditure + monthData.totalExpenditure,
                  expenditureByCategory: mergedCats,
                  net: existing.net + monthData.net,
                );
              } else {
                mergedMonths[monthData.month] = monthData;
              }
            }
          }
        } catch (_) {
          // Ignore individual fetch failures, just skip this job
        }
      }
      
      final sortedMonthly = mergedMonths.values.toList()
        ..sort((a, b) => a.month.compareTo(b.month)); // Sort chronologically e.g. "2026-04"
        
      state = state.copyWith(
        isAggregating: false,
        cumulativeMonthly: sortedMonthly,
        overlappingMonthsCount: overlaps,
      );
    } catch (e) {
      state = state.copyWith(isAggregating: false);
    }
  }
}

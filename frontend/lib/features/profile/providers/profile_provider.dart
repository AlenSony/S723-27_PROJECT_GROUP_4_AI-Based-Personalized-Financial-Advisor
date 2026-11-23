import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../../core/providers/financial_data_provider.dart';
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
      createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ??
          DateTime.now(),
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

  ProfileState({
    this.isLoading = false,
    this.isAggregating = false,
    this.hasFetched = false,
    this.history = const [],
    this.errorMessage,
    this.cumulativeMonthly = const [],
  });

  ProfileState copyWith({
    bool? isLoading,
    bool? isAggregating,
    bool? hasFetched,
    List<HistoryItem>? history,
    String? errorMessage,
    List<MonthlyIncomeExpense>? cumulativeMonthly,
    bool clearError = false,
  }) {
    return ProfileState(
      isLoading: isLoading ?? this.isLoading,
      isAggregating: isAggregating ?? this.isAggregating,
      hasFetched: hasFetched ?? this.hasFetched,
      history: history ?? this.history,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
      cumulativeMonthly: cumulativeMonthly ?? this.cumulativeMonthly,
    );
  }
}

// ── Provider ─────────────────────────────────────────────────────────────────

final profileProvider =
    StateNotifierProvider<ProfileNotifier, ProfileState>((ref) {
  final version = ref.watch(financialDataVersionProvider);
  final notifier = ProfileNotifier(ref.watch(apiClientProvider).get);
  if (version.token != null) {
    Future.microtask(() {
      if (notifier.mounted) notifier.refresh();
    });
  }
  return notifier;
});

class ProfileNotifier extends StateNotifier<ProfileState> {
  final Future<Map<String, dynamic>> Function(String) _get;

  ProfileNotifier(this._get) : super(ProfileState());

  Future<void> refresh() async {
    try {
      state = state.copyWith(
        isLoading: true,
        isAggregating: true,
        clearError: true,
        cumulativeMonthly: [],
      );

      final historyResponse = await _get('/statements/history?limit=50');
      if (!mounted) return;
      final items = (historyResponse['items'] as List<dynamic>? ?? [])
          .map((e) => HistoryItem.fromJson(e as Map<String, dynamic>))
          .toList();

      state = state.copyWith(
          isLoading: false,
          hasFetched: true,
          history: items,
          isAggregating: true);

      // Totals come from the shared transaction store, independently of this
      // paginated upload list. Never add per-statement totals together.
      final response = await _get('/statements/summary');
      if (!mounted) return;
      final report = MonthlyReport.fromJson(response);
      state = state.copyWith(
        isAggregating: false,
        cumulativeMonthly: report.monthly,
      );
    } catch (e) {
      if (!mounted) return;
      state = state.copyWith(
        isLoading: false,
        isAggregating: false,
        hasFetched: true,
        errorMessage: 'Failed to load profile data: $e',
      );
    }
  }
}

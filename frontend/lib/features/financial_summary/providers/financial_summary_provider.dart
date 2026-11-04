/// Riverpod provider that derives the financial summary from the existing
/// statement upload result state.
///
/// This does NOT make a separate network call — the financial_summary data
/// arrives as part of the same /statements/result response that the
/// statement_upload feature already fetches.
library;
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../statement_upload/providers/statement_upload_provider.dart';

/// Exposes the [FinancialSummary] from the current statement upload result.
///
/// Returns `null` when the upload hasn't completed or when the backend
/// didn't return a financial_summary (e.g. older backend versions).
final financialSummaryProvider = Provider<FinancialSummary?>((ref) {
  final uploadState = ref.watch(statementUploadProvider);
  if (uploadState is Success) {
    return uploadState.result.financialSummary;
  }
  return null;
});

/// Convenience: just the monthly summaries list, or empty.
final monthlySummariesProvider = Provider<List<MonthlySummary>>((ref) {
  return ref.watch(financialSummaryProvider)?.monthly ?? [];
});

/// Convenience: only complete (non-partial) months.
final completeMonthsProvider = Provider<List<MonthlySummary>>((ref) {
  return ref
      .watch(monthlySummariesProvider)
      .where((m) => !m.isPartialMonth)
      .toList();
});

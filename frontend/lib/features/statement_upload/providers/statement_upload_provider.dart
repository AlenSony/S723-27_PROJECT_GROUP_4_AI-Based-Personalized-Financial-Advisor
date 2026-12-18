/// State management for the Statement Upload feature.
///
/// State machine:
///   Idle → FileSelected → Uploading → Processing → Success
///                                             └──→ Failure
///                   (any error at any step) ──→ Failure
library;

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exceptions.dart';
import '../../../core/providers/financial_data_provider.dart';
import '../../auth/providers/auth_provider.dart';
import '../../monthly_report/models/monthly_report_model.dart';

// ── Models ────────────────────────────────────────────────────────────────────

class StatementTransaction {
  const StatementTransaction({
    required this.date,
    required this.description,
    this.payee = '',
    this.merchantType = '',
    required this.amount,
    required this.category,
    required this.isExpense,
  });

  final String date;
  final String description;
  final String payee;
  final String merchantType;
  String get title => payee.isNotEmpty
      ? payee
      : (merchantType.isNotEmpty ? merchantType : description);
  final double amount;
  final String category;
  final bool isExpense;

  factory StatementTransaction.fromJson(Map<String, dynamic> json) {
    final address = json['payee_address'] as String? ?? '';
    final name =
        json['merchant_name'] as String? ?? json['payee_name'] as String? ?? '';
    return StatementTransaction(
      payee: name.isNotEmpty
          ? name
          : (address.isNotEmpty && json['payee_address_partial'] == true
              ? '$address…'
              : address),
      merchantType: json['merchant_type'] as String? ?? '',
      date: json['date'] as String? ?? '',
      description: json['description'] as String? ?? '',
      amount: (json['amount'] as num? ?? 0).toDouble(),
      category: json['category'] as String? ?? 'Uncategorized',
      isExpense: json['is_expense'] as bool? ?? false,
    );
  }
}

class CategoryTotal {
  const CategoryTotal({
    required this.category,
    required this.total,
    required this.percentage,
  });

  final String category;
  final double total;
  final double percentage;

  factory CategoryTotal.fromJson(Map<String, dynamic> json) {
    return CategoryTotal(
      category: json['category'] as String? ?? '',
      total: (json['total'] as num? ?? 0).toDouble(),
      percentage: (json['percentage'] as num? ?? 0).toDouble(),
    );
  }
}

class MonthlySummary {
  const MonthlySummary({
    required this.month,
    required this.isPartialMonth,
    required this.totalIncome,
    required this.totalSavings,
    required this.totalEssential,
    required this.totalDiscretionary,
    required this.totalRecurringObligation,
    required this.totalSocialTransfer,
    required this.totalUnclassifiedCash,
    required this.totalUnclassified,
    required this.netExpense,
    this.savingsRate,
  });

  final String month;
  final bool isPartialMonth;
  final double totalIncome;
  final double totalSavings;
  final double totalEssential;
  final double totalDiscretionary;
  final double totalRecurringObligation;
  final double totalSocialTransfer;
  final double totalUnclassifiedCash;
  final double totalUnclassified;
  final double netExpense;
  final double? savingsRate;

  factory MonthlySummary.fromJson(Map<String, dynamic> json) {
    return MonthlySummary(
      month: json['month'] as String? ?? '',
      isPartialMonth: json['is_partial_month'] as bool? ?? false,
      totalIncome: (json['total_income'] as num? ?? 0).toDouble(),
      totalSavings: (json['total_savings'] as num? ?? 0).toDouble(),
      totalEssential: (json['total_essential'] as num? ?? 0).toDouble(),
      totalDiscretionary: (json['total_discretionary'] as num? ?? 0).toDouble(),
      totalRecurringObligation:
          (json['total_recurring_obligation'] as num? ?? 0).toDouble(),
      totalSocialTransfer:
          (json['total_social_transfer'] as num? ?? 0).toDouble(),
      totalUnclassifiedCash:
          (json['total_unclassified_cash'] as num? ?? 0).toDouble(),
      totalUnclassified: (json['total_unclassified'] as num? ?? 0).toDouble(),
      netExpense:
          ((json['net_expense'] ?? json['net']) as num? ?? 0).toDouble(),
      savingsRate: (json['savings_rate'] as num?)?.toDouble(),
    );
  }
}

class FinancialSummary {
  const FinancialSummary({
    required this.monthly,
    required this.transferPayeeLabels,
  });

  final List<MonthlySummary> monthly;
  final Map<String, String> transferPayeeLabels;

  factory FinancialSummary.fromJson(Map<String, dynamic> json) {
    final monthlyList = (json['monthly'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .map(MonthlySummary.fromJson)
        .toList();

    final labels =
        (json['transfer_payee_labels'] as Map<String, dynamic>? ?? {})
            .map((k, v) => MapEntry(k, v.toString()));

    return FinancialSummary(
      monthly: monthlyList,
      transferPayeeLabels: labels,
    );
  }
}

class StatementResult {
  const StatementResult({
    required this.transactions,
    required this.categoryTotals,
    required this.totalSpend,
    required this.totalIncome,
    this.financialSummary,
    this.monthlyReport,
  });

  final List<StatementTransaction> transactions;
  final List<CategoryTotal> categoryTotals;
  final double totalSpend;
  final double totalIncome;
  final FinancialSummary? financialSummary;
  final MonthlyReport? monthlyReport;

  factory StatementResult.fromJson(Map<String, dynamic> json) {
    final txList = (json['transactions'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .map(StatementTransaction.fromJson)
        .toList();

    final catList = (json['category_totals'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .map(CategoryTotal.fromJson)
        .toList()
      ..sort((a, b) => b.total.compareTo(a.total)); // ensure descending

    final financialJson = json['financial_summary'] as Map<String, dynamic>?;

    return StatementResult(
      transactions: txList,
      categoryTotals: catList,
      totalSpend: (json['total_spend'] as num? ?? 0).toDouble(),
      totalIncome: (json['total_income'] as num? ?? 0).toDouble(),
      financialSummary: financialJson != null
          ? FinancialSummary.fromJson(financialJson)
          : null,
      monthlyReport: json['monthly_report'] != null
          ? MonthlyReport.fromJson(
              json['monthly_report'] as Map<String, dynamic>)
          : null,
    );
  }
}

// ── State ─────────────────────────────────────────────────────────────────────

sealed class StatementUploadState {
  const StatementUploadState();
}

class Idle extends StatementUploadState {
  const Idle();
}

class FileSelected extends StatementUploadState {
  const FileSelected(this.file);
  final PlatformFile file;
}

class Uploading extends StatementUploadState {
  const Uploading(this.file);
  final PlatformFile file;
}

class Processing extends StatementUploadState {
  const Processing(this.jobId);
  final String jobId;
}

class Success extends StatementUploadState {
  const Success(this.result);
  final StatementResult result;
}

class Failure extends StatementUploadState {
  const Failure(this.message);
  final String message;
}

// ── Constants ─────────────────────────────────────────────────────────────────

const int _maxFileSizeBytes = 15 * 1024 * 1024; // 15 MB client-side guard
const Duration _pollInterval = Duration(seconds: 2);
const Duration _pollTimeout = Duration(minutes: 5);

// ── Notifier ──────────────────────────────────────────────────────────────────

class StatementUploadNotifier extends Notifier<StatementUploadState> {
  String accountLabel = '';
  Timer? _pollTimer;
  DateTime? _pollStartTime;
  int _operationId = 0;
  String? _operationToken;
  bool _pollInFlight = false;

  @override
  StatementUploadState build() {
    ref.onDispose(() {
      _operationId++;
      _cancelPolling();
    });
    ref.listen(authSessionTokenProvider, (_, __) {
      accountLabel = '';
      reset();
    });
    return const Idle();
  }

  // ── Public actions ─────────────────────────────────────────────────────────

  /// Pick a file using the system file picker.
  /// Validates extension and size client-side before accepting.
  Future<void> pickFile() async {
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['pdf', 'csv', 'xlsx'],
      withData: true, // required for Web support
    );

    if (result == null || result.files.isEmpty) return; // User cancelled

    final file = result.files.first;

    // Extension guard (FilePicker already filters, but double-check)
    final ext = file.extension?.toLowerCase() ?? '';
    if (ext != 'pdf' && ext != 'csv' && ext != 'xlsx') {
      state = const Failure(
        'Unsupported file type. Please select a PDF, Excel or CSV bank statement.',
      );
      return;
    }

    // Client-side size guard (backend also enforces 15 MB)
    final size = file.size;
    if (size > _maxFileSizeBytes) {
      final mb = (size / (1024 * 1024)).toStringAsFixed(1);
      state = Failure(
        'File too large ($mb MB). Please select a file smaller than 15 MB.',
      );
      return;
    }

    state = FileSelected(file);
  }

  /// Begin the upload → poll cycle.
  /// Requires state to be [FileSelected].
  Future<void> upload() async {
    final current = state;
    if (current is! FileSelected) return;

    final file = current.file;
    final operationId = ++_operationId;
    _operationToken = ref.read(authSessionTokenProvider);
    state = Uploading(file);

    try {
      final jobId = await _uploadFile(file);
      if (!_isCurrentOperation(operationId)) return;
      state = Processing(jobId);
      _startPolling(jobId, operationId);
    } on ApiException catch (e) {
      if (!_isCurrentOperation(operationId)) return;
      debugPrint('API Exception during upload: ${e.message}');
      state = Failure(_friendlyError(e));
    } catch (e, st) {
      if (!_isCurrentOperation(operationId)) return;
      debugPrint('Unknown error during upload: $e\n$st');
      state = Failure(
        'Something went wrong: $e\nPlease try again.',
      );
    }
  }

  /// Accept a [PlatformFile] built from a drag-dropped [XFile].
  ///
  /// Used by [DropZone] on desktop/web where the file comes from [DropTarget]
  /// rather than [FilePicker].  Applies the same size and extension guards.
  void selectDroppedFile(PlatformFile file) {
    final ext = file.extension?.toLowerCase() ?? '';
    if (ext != 'pdf' && ext != 'csv' && ext != 'xlsx') {
      state = const Failure(
        'Unsupported file type. Please drop a PDF, Excel or CSV bank statement.',
      );
      return;
    }

    if (file.size > _maxFileSizeBytes) {
      final mb = (file.size / (1024 * 1024)).toStringAsFixed(1);
      state = Failure(
        'File too large ($mb MB). Please select a file smaller than 15 MB.',
      );
      return;
    }

    state = FileSelected(file);
  }

  /// Surface a failure message — used by widgets that detect errors before
  /// delegating to the notifier (e.g. drag-drop extension mismatch).
  void setFailure(String message) => state = Failure(message);

  /// Reset back to Idle and cancel any in-flight polling.
  void reset() {
    _operationId++;
    _pollInFlight = false;
    _cancelPolling();
    state = const Idle();
  }

  // ── Internals ──────────────────────────────────────────────────────────────

  Future<String> _uploadFile(PlatformFile file) async {
    MultipartFile multipart;

    if (file.bytes != null) {
      multipart = MultipartFile.fromBytes(
        file.bytes!,
        filename: file.name,
      );
    } else if (file.path != null) {
      multipart = await MultipartFile.fromFile(
        file.path!,
        filename: file.name,
      );
    } else {
      throw const ApiException('Cannot read file data. Please try again.');
    }

    final response = await ref.read(apiClientProvider).postMultipart(
      ApiEndpoints.statementsUpload,
      multipart,
      fields: {'account_id': accountLabel.trim()},
    );

    final jobId = response['job_id'] as String?;
    if (jobId == null || jobId.isEmpty) {
      throw const ApiException('Server returned an unexpected response.');
    }
    return jobId;
  }

  void _startPolling(String jobId, int operationId) {
    _cancelPolling(); // Safety: ensure no prior timer leaks
    _pollStartTime = DateTime.now();

    _pollTimer = Timer.periodic(_pollInterval, (_) async {
      if (_pollInFlight || !_isCurrentOperation(operationId)) return;
      // Timeout guard
      if (DateTime.now().difference(_pollStartTime!) >= _pollTimeout) {
        _cancelPolling();
        state = const Failure(
          'This is taking longer than expected. Please try again.',
        );
        return;
      }

      try {
        _pollInFlight = true;
        final statusData = await ref.read(apiClientProvider).get(
              ApiEndpoints.statementsStatus(jobId),
            );
        if (!_isCurrentOperation(operationId)) return;
        final status = statusData['status'] as String?;

        switch (status) {
          case 'done':
            _cancelPolling();
            await _fetchResult(jobId, operationId);
          case 'failed':
            _cancelPolling();
            final error = statusData['error'] as String?;
            state = Failure(
              error ??
                  'The statement could not be processed. Please try again.',
            );
          case 'processing':
            // Still working — keep polling; state stays Processing
            break;
          default:
            _cancelPolling();
            state = const Failure(
              'Received an unexpected response from the server.',
            );
        }
      } on ApiException catch (e) {
        if (!_isCurrentOperation(operationId)) return;
        _cancelPolling();
        state = Failure(_friendlyError(e));
      } catch (_) {
        if (!_isCurrentOperation(operationId)) return;
        _cancelPolling();
        state = const Failure(
          'Lost connection while waiting for results. Please try again.',
        );
      } finally {
        if (operationId == _operationId) _pollInFlight = false;
      }
    });
  }

  Future<void> _fetchResult(String jobId, int operationId) async {
    try {
      final data = await ref.read(apiClientProvider).get(
            ApiEndpoints.statementsResult(jobId),
          );
      if (!_isCurrentOperation(operationId)) return;
      final result = StatementResult.fromJson(data);
      state = Success(result);
      ref.read(financialDataRevisionProvider.notifier).state++;
    } on ApiException catch (e) {
      if (!_isCurrentOperation(operationId)) return;
      state = Failure(_friendlyError(e));
    } catch (_) {
      if (!_isCurrentOperation(operationId)) return;
      state = const Failure(
        'Failed to retrieve results. Please try again.',
      );
    }
  }

  bool _isCurrentOperation(int operationId) {
    if (operationId != _operationId) return false;
    final token = ref.read(authSessionTokenProvider);
    return operationId == _operationId && token == _operationToken;
  }

  void _cancelPolling() {
    _pollTimer?.cancel();
    _pollTimer = null;
    _pollStartTime = null;
  }

  /// Map technical API errors to friendly user-facing copy.
  String _friendlyError(ApiException e) {
    if (e is NetworkException) {
      return 'No internet connection. Please check your network and try again.';
    }
    if (e is RequestTimeoutException) {
      return 'The request timed out. Please check your connection and try again.';
    }
    if (e is ServerException) {
      final code = e.statusCode;
      if (code == 413) {
        return 'The file is too large. Please use a file smaller than 15 MB.';
      }
      if (code == 400) return e.message;
      if (code != null && code >= 500) {
        return 'The server encountered an error. Please try again in a moment.';
      }
      return e.message;
    }
    return e.message;
  }
}

// ── Provider ──────────────────────────────────────────────────────────────────

final statementUploadProvider =
    NotifierProvider<StatementUploadNotifier, StatementUploadState>(
  StatementUploadNotifier.new,
);

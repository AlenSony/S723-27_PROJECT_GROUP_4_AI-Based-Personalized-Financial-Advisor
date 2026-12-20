import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/network/api_exceptions.dart';
import '../../auth/providers/auth_provider.dart';
import '../../dashboard/widgets/dashboard_panel.dart';
import '../models/repayment_tracker.dart';
import '../providers/repayment_tracker_provider.dart';

class TrackerData<T> extends ConsumerWidget {
  const TrackerData(this.state, this.builder, {super.key});
  final AsyncValue<T> state;
  final Widget Function(T) builder;

  @override
  Widget build(BuildContext context, WidgetRef ref) => state.when(
        skipLoadingOnRefresh: false,
        loading: () => const Center(child: CircularProgressIndicator()),
        data: builder,
        error: (error, _) => Center(
            child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: TrackerError(error, retry: () => refreshRepayments(ref)),
        )),
      );
}

class TrackerError extends ConsumerWidget {
  const TrackerError(this.error, {super.key, this.retry});
  final Object error;
  final VoidCallback? retry;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final failure = error is ApiException ? error as ApiException : null;
    final expired = failure?.statusCode == 401;
    return Column(mainAxisSize: MainAxisSize.min, children: [
      Text(
          expired
              ? 'Your session has expired. Please sign in again.'
              : failure?.message ??
                  'Could not load repayments. Please try again.',
          textAlign: TextAlign.center,
          style: const TextStyle(color: AppColors.error)),
      if (expired || retry != null)
        OutlinedButton(
            onPressed: expired
                ? () => ref.read(authProvider.notifier).logout()
                : retry,
            child: Text(expired ? 'Sign in again' : 'Retry')),
    ]);
  }
}

class TrackerEmpty extends StatelessWidget {
  const TrackerEmpty(this.title, this.message, {super.key});
  final String title, message;
  @override
  Widget build(BuildContext context) => DashboardPanel(
          child: Column(children: [
        const Icon(Icons.event_available_outlined,
            color: AppColors.primary, size: 34),
        const SizedBox(height: 12),
        Text(title, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        Text(message, textAlign: TextAlign.center),
      ]));
}

class RepaymentMetric extends StatelessWidget {
  const RepaymentMetric(this.label, this.value, {super.key});
  final String label, value;
  @override
  Widget build(BuildContext context) =>
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 4),
        Text(value,
            style: Theme.of(context).textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w600,
                fontFeatures: AppColors.tabularFigures)),
      ]);
}

class TransactionDetail extends StatelessWidget {
  const TransactionDetail(this.match, {super.key, this.allocationReason});
  final LoanMatch match;
  final String? allocationReason;
  @override
  Widget build(BuildContext context) {
    final bankId = match.transaction['bank_transaction_id'];
    final reference = match.transaction['bank_reference'];
    // The same debit can be undone and allocated to another instalment.
    // Preserve the explanation associated with this particular entry.
    final reason = allocationReason ?? match.reason;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(match.narration, style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 4),
      Text(match.details),
      if (bankId is String && bankId.isNotEmpty) Text('Bank ID · $bankId'),
      if (reference is String && reference.isNotEmpty)
        Text('Bank reference · $reference'),
      if (match.account.isNotEmpty) Text('Account · ${match.account}'),
      const SizedBox(height: 12),
      if (match.reviewReason != null && match.reviewReason != reason)
        Text(match.reviewReason!),
      Text(reason, style: const TextStyle(color: AppColors.textSecondary)),
    ]);
  }
}

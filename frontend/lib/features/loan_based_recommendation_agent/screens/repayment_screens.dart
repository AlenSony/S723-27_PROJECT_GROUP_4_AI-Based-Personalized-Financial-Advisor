import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/dashboard/bottom_sheet_panel.dart';
import '../../../core/widgets/section_frame.dart';
import '../../dashboard/widgets/dashboard_panel.dart';
import '../models/repayment_tracker.dart';
import '../providers/repayment_tracker_provider.dart';
import '../widgets/add_loan_sheet.dart';
import '../widgets/repayment_widgets.dart';

class MyLoansScreen extends ConsumerWidget {
  const MyLoansScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(loanBookProvider);
    return SectionFrame(
        title: 'My Loans',
        showBack: true,
        actions: [
          IconButton(
              tooltip: 'Refresh',
              icon: const Icon(Icons.refresh),
              onPressed: () => refreshRepayments(ref)),
          OutlinedButton.icon(
              onPressed: () => context.push('/statement-upload'),
              icon: const Icon(Icons.upload_file_outlined),
              label: const Text('Upload statement')),
          FilledButton.icon(
              onPressed: () => BottomSheetPanel.show<void>(
                  context: context,
                  title: 'Add a loan',
                  child: const AddLoanSheet()),
              icon: const Icon(Icons.add),
              label: const Text('Add loan')),
        ],
        child: TrackerData(state, (book) {
          final loans = book.loans.values.toList();
          return ListView.separated(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 96),
              itemCount: loans.isEmpty ? 2 : loans.length + 1,
              separatorBuilder: (_, __) => const SizedBox(height: 16),
              itemBuilder: (context, index) {
                if (index == 0) {
                  return DashboardPanel(
                      tint: true,
                      padding: const EdgeInsets.all(8),
                      child: Material(
                          type: MaterialType.transparency,
                          child: ListTile(
                            leading: const Icon(Icons.fact_check_outlined,
                                color: AppColors.primary),
                            title: const Text('Payments to Review'),
                            subtitle: Text(
                                '${book.pending.length} awaiting a decision'),
                            trailing: const Icon(Icons.chevron_right),
                            onTap: () => context.push('/loans/review'),
                          )));
                }
                if (loans.isEmpty) {
                  return const TrackerEmpty('No loans yet',
                      'Add a loan to track instalments against your bank statements.');
                }
                final loan = loans[index - 1];
                final next = loan.nextDue != null
                    ? shortDate(loan.nextDue)
                    : loan.months > 0 && loan.paid == loan.months
                        ? 'Complete'
                        : '—';
                return DashboardPanel(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Material(
                            type: MaterialType.transparency,
                            child: ListTile(
                                contentPadding: EdgeInsets.zero,
                                title: Text(loan.label,
                                    style:
                                        Theme.of(context).textTheme.titleLarge),
                                subtitle: Text(loan.lender),
                                trailing:
                                    const Icon(Icons.chevron_right_rounded),
                                onTap: () => context.push(
                                    '/loans/mine/${Uri.encodeComponent(loan.id)}'))),
                        const SizedBox(height: 12),
                        Wrap(spacing: 36, runSpacing: 12, children: [
                          RepaymentMetric('Monthly EMI', money(loan.emi)),
                          RepaymentMetric('Next due', next),
                          if (loan.principal != null)
                            RepaymentMetric(
                                'Outstanding principal', money(loan.principal)),
                        ]),
                        if (loan.months > 0) ...[
                          const SizedBox(height: 22),
                          LinearProgressIndicator(
                              value: loan.paid / loan.months,
                              minHeight: 7,
                              borderRadius: BorderRadius.circular(8),
                              backgroundColor: AppColors.surfaceAlt),
                          const SizedBox(height: 8),
                          Text(
                              '${loan.paid} of ${loan.months} instalments paid'),
                        ],
                      ],
                    ));
              });
        }));
  }
}

class RepaymentScheduleScreen extends ConsumerWidget {
  const RepaymentScheduleScreen({super.key, required this.loanId});
  final String loanId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final schedule = ref.watch(repaymentScheduleProvider(loanId));
    return SectionFrame(
        title: 'Repayment Schedule',
        showBack: true,
        actions: [
          IconButton(
              onPressed: () => refreshRepayments(ref),
              tooltip: 'Refresh',
              icon: const Icon(Icons.refresh)),
          OutlinedButton(
              onPressed: () => context.push('/loans/review'),
              child: const Text('Payments to Review')),
        ],
        child: TrackerData(
            ref.watch(loanBookProvider),
            (book) => TrackerData(schedule, (rows) {
                  final loan = book.loans[loanId];
                  if (rows.isEmpty) {
                    return const TrackerEmpty('No instalments',
                        'A repayment schedule is unavailable for this loan.');
                  }
                  final end = rows.first.coverage;
                  return ListView.separated(
                      padding: const EdgeInsets.fromLTRB(20, 0, 20, 96),
                      itemCount: rows.length + 1,
                      separatorBuilder: (_, __) => const SizedBox(height: 14),
                      itemBuilder: (context, index) {
                        if (index == 0) {
                          return DashboardPanel(
                              tint: true,
                              padding: const EdgeInsets.all(20),
                              child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    if (loan != null)
                                      Text('${loan.label} · ${loan.lender}',
                                          style: Theme.of(context)
                                              .textTheme
                                              .titleMedium),
                                    const SizedBox(height: 6),
                                    Text(end == null
                                        ? 'Statement coverage unavailable'
                                        : 'Statement coverage through ${shortDate(end)}'),
                                    if (loan != null && loan.account.isNotEmpty)
                                      Text('Account · ${loan.account}'),
                                  ]));
                        }
                        return _InstalmentCard(rows[index - 1], book);
                      });
                })));
  }
}

class _InstalmentCard extends StatelessWidget {
  const _InstalmentCard(this.row, this.book);
  final Instalment row;
  final LoanBook book;

  @override
  Widget build(BuildContext context) {
    final paid = row.status == 'paid';
    return DashboardPanel(
        padding: const EdgeInsets.all(20),
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              runSpacing: 6,
              children: [
                Text('Due ${shortDate(row.due)}',
                    style: Theme.of(context).textTheme.titleMedium),
                DecoratedBox(
                    decoration: BoxDecoration(
                        color: paid
                            ? AppColors.successSubtle
                            : AppColors.surfaceAlt,
                        borderRadius: BorderRadius.circular(24)),
                    child: Padding(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 12, vertical: 6),
                        child: Text(row.statusLabel,
                            style: TextStyle(
                                fontWeight: FontWeight.w600,
                                color: paid
                                    ? const Color(0xff056449)
                                    : AppColors.primary)))),
              ]),
          const SizedBox(height: 16),
          Wrap(spacing: 28, runSpacing: 14, children: [
            RepaymentMetric('Expected', money(row.expected)),
            RepaymentMetric('Confirmed', money(row.paid)),
            RepaymentMetric('Remaining', money(row.remaining)),
            RepaymentMetric('Payment date', shortDate(row.paymentDate)),
          ]),
          if (row.overdue)
            const Padding(
                padding: EdgeInsets.only(top: 12),
                child:
                    Text('Past due', style: TextStyle(color: AppColors.error))),
          if (row.message != null)
            Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(row.message!,
                    style: const TextStyle(color: AppColors.textSecondary))),
          if (row.history.isNotEmpty) ...[
            const Divider(height: 30),
            Text('Payment history',
                style: Theme.of(context).textTheme.titleSmall),
            for (final entry in row.history) _history(context, entry),
          ],
        ]));
  }

  Widget _history(BuildContext context, RepaymentEntry entry) {
    final match = book.matches[entry.transactionId];
    final date = match?.transaction['date'] ?? entry.date;
    return Material(
        type: MaterialType.transparency,
        child: ListTile(
            contentPadding: EdgeInsets.zero,
            leading: Icon(entry.kind == 'reversal'
                ? Icons.undo
                : Icons.receipt_long_outlined),
            title: Text('${entry.title} · ${money(entry.amount)}'),
            subtitle: Text([
              shortDate(date),
              if (match == null && entry.reason != null) entry.reason!,
              if (match == null && entry.transactionId != null)
                'Linked transaction unavailable',
            ].join(' · ')),
            trailing: match == null ? null : const Icon(Icons.chevron_right),
            onTap: match == null
                ? null
                : () => BottomSheetPanel.show<void>(
                    context: context,
                    title: 'Linked transaction',
                    child: TransactionDetail(match,
                        allocationReason: entry.reason))));
  }
}

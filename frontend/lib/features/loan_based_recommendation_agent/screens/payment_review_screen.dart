import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/api_endpoints.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/dashboard/bottom_sheet_panel.dart';
import '../../../core/widgets/section_frame.dart';
import '../../dashboard/widgets/dashboard_panel.dart';
import '../models/repayment_tracker.dart';
import '../providers/repayment_tracker_provider.dart';
import '../widgets/repayment_widgets.dart';

class PaymentReviewScreen extends ConsumerStatefulWidget {
  const PaymentReviewScreen({super.key});
  @override
  ConsumerState<PaymentReviewScreen> createState() =>
      _PaymentReviewScreenState();
}

class _PaymentReviewScreenState extends ConsumerState<PaymentReviewScreen> {
  bool history = false;

  @override
  Widget build(BuildContext context) => SectionFrame(
      title: 'Payments to Review',
      showBack: true,
      actions: [
        IconButton(
            onPressed: () => refreshRepayments(ref),
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh)),
        OutlinedButton.icon(
            onPressed: () => setState(() => history = !history),
            icon: const Icon(Icons.history),
            label: Text(history ? 'Show pending' : 'Decision history')),
      ],
      child: TrackerData(ref.watch(loanBookProvider), (book) {
        final items = history
            ? book.matches.values.where((m) => m.status != 'review').toList()
            : book.pending;
        return ListView.separated(
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 96),
            itemCount: items.isEmpty ? 1 : items.length,
            separatorBuilder: (_, __) => const SizedBox(height: 16),
            itemBuilder: (context, index) {
              if (items.isEmpty) {
                return history
                    ? const TrackerEmpty('No decisions yet',
                        'Resolved payments will appear here.')
                    : const TrackerEmpty(
                        'All caught up', 'No payments need your review.');
              }
              return _ReviewCard(
                  key: ValueKey(items[index].id),
                  item: items[index],
                  book: book);
            });
      }));
}

class _ReviewCard extends ConsumerStatefulWidget {
  const _ReviewCard({super.key, required this.item, required this.book});
  final LoanMatch item;
  final LoanBook book;
  @override
  ConsumerState<_ReviewCard> createState() => _ReviewCardState();
}

class _ReviewCardState extends ConsumerState<_ReviewCard> {
  Object? error;
  bool saving = false;
  LoanMatch get item => widget.item;

  Future<void> decide(String action, [Json fields = const {}]) async {
    if (saving) return;
    setState(() {
      saving = true;
      error = null;
    });
    final reason = switch (action) {
      'confirm' => 'You confirmed this debit for the selected instalment.',
      'link' => 'You linked this debit to an existing manual payment.',
      'confirm_reversal' =>
        'You confirmed this credit returned the original debit.',
      'reject' => 'You rejected this match.',
      'undo' => 'You undid the previous decision.',
      _ => null,
    };
    try {
      await ref.read(repaymentWriterProvider)(ApiEndpoints.loanMatch(item.id), {
        'action': action,
        if (reason != null) 'reason': reason,
        ...fields,
      });
    } catch (e) {
      if (mounted) {
        setState(() {
          error = e;
          saving = false;
        });
      }
    }
  }

  Future<void> correct() async {
    final result = await BottomSheetPanel.show<Json>(
        context: context,
        title: 'Correct match',
        subtitle: item.details,
        child: _Correction(item: item, book: widget.book));
    if (mounted && result != null) await decide('allocate', result);
  }

  Widget candidate(Json option) {
    final loan = widget.book.loans[option['loan_id']];
    final target = {
      'loan_id': option['loan_id'],
      'payment_id': option['payment_id']
    };
    final debitId = option['debit_transaction_id'];
    final original = widget.book.matches[debitId];
    final manual = (option['manual_allocations'] as List? ?? const [])
        .cast<Json>()
        .where((m) => m['amount'] == item.amount)
        .toList();
    return Padding(
        padding: const EdgeInsets.only(top: 12),
        child: DashboardPanel(
            tint: true,
            padding: const EdgeInsets.all(16),
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(loan?.label ?? option['bank_name'],
                      style: Theme.of(context).textTheme.titleMedium),
                  Text(
                      '${option["bank_name"]} · Due ${shortDate(option["due_date"])}'),
                  if (item.debit)
                    Text(
                        'Remaining at review · ${money(option["remaining_amount"])}'),
                  if (original != null) ...[
                    const SizedBox(height: 8),
                    Text('Original debit · ${original.narration}'),
                    Text(original.details),
                  ],
                  const SizedBox(height: 10),
                  if (!item.debit && debitId != null)
                    FilledButton(
                        onPressed: saving
                            ? null
                            : () => decide('confirm_reversal',
                                {'debit_transaction_id': debitId}),
                        child: const Text('Confirm reversal'))
                  else if (item.debit && manual.isNotEmpty)
                    for (final entry in manual)
                      FilledButton(
                          onPressed: saving
                              ? null
                              : () => decide('link', {
                                    ...target,
                                    'allocation_id': entry['allocation_id'],
                                  }),
                          child: const Text('Link manual payment'))
                  else if (item.debit &&
                      item.amount != null &&
                      item.amount! <= option['remaining_amount'])
                    FilledButton(
                        onPressed:
                            saving ? null : () => decide('confirm', target),
                        child: const Text('Confirm match')),
                ])));
  }

  @override
  Widget build(BuildContext context) {
    final reviewing = item.status == 'review';
    final loan = widget.book.loans[item.loanId];
    return DashboardPanel(
        padding: const EdgeInsets.all(20),
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (!reviewing)
            Text(
                [item.status.toUpperCase(), if (loan != null) loan.label]
                    .join(' · '),
                style: const TextStyle(
                    color: AppColors.primary, fontWeight: FontWeight.w600)),
          TransactionDetail(item),
          if (reviewing) ...[
            for (final option in item.candidates) candidate(option),
            if (item.candidates.isEmpty)
              const Text('No compatible instalments found.'),
          ],
          if (error != null) TrackerError(error!),
          if (saving) const LinearProgressIndicator(),
          const SizedBox(height: 12),
          Wrap(spacing: 10, runSpacing: 8, children: [
            if (item.debit && (reviewing || item.status == 'undone'))
              OutlinedButton(
                  onPressed: saving ? null : correct,
                  child: const Text('Correct match')),
            if (reviewing)
              TextButton(
                  onPressed: saving ? null : () => decide('reject'),
                  child: const Text('Reject'))
            else if (widget.book.returnedDebits.contains(item.id))
              const Text('Undo the bank return before changing this payment.')
            else if (item.status != 'undone')
              OutlinedButton(
                  onPressed: saving ? null : () => decide('undo'),
                  child: const Text('Undo decision')),
          ]),
        ]));
  }
}

class _Correction extends ConsumerStatefulWidget {
  const _Correction({required this.item, required this.book});
  final LoanMatch item;
  final LoanBook book;
  @override
  ConsumerState<_Correction> createState() => _CorrectionState();
}

class _CorrectionState extends ConsumerState<_Correction> {
  String? loanId;
  Instalment? selected;
  final amount = TextEditingController();

  @override
  void dispose() {
    amount.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final loans = widget.book.loans.values
        .where((l) => l.account == widget.item.account)
        .toList();
    if (loans.isEmpty) {
      return const Text('No loans use this repayment account.');
    }
    final value = num.tryParse(amount.text);
    final valid = selected != null &&
        value != null &&
        value > 0 &&
        value <= selected!.remaining &&
        value <= (widget.item.amount ?? 0) &&
        RegExp(r'^\d+(\.\d{1,2})?$').hasMatch(amount.text);
    return Padding(
        padding:
            EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          DropdownButton<String>(
              isExpanded: true,
              hint: const Text('Select loan'),
              value: loanId,
              items: [
                for (final loan in loans)
                  DropdownMenuItem(value: loan.id, child: Text(loan.label))
              ],
              onChanged: (id) => setState(() {
                    loanId = id;
                    selected = null;
                    amount.clear();
                  })),
          if (loanId != null)
            TrackerData(ref.watch(repaymentScheduleProvider(loanId!)), (rows) {
              final open = rows.where((row) => row.remaining > 0);
              if (open.isEmpty) {
                return const Text('This loan has no unpaid instalments.');
              }
              return DropdownButton<String>(
                  isExpanded: true,
                  hint: const Text('Select instalment'),
                  value: selected?.id,
                  items: [
                    for (final row in open)
                      DropdownMenuItem(
                          value: row.id,
                          child: Text(
                              '${shortDate(row.due)} · ${money(row.remaining)} remaining'))
                  ],
                  onChanged: (id) => setState(() {
                        selected = open.firstWhere((row) => row.id == id);
                        final debit = widget.item.amount ?? 0;
                        amount.text = (debit < selected!.remaining
                                ? debit
                                : selected!.remaining)
                            .toStringAsFixed(2);
                      }));
            }),
          if (selected != null)
            TextField(
                controller: amount,
                onChanged: (_) => setState(() {}),
                keyboardType:
                    const TextInputType.numberWithOptions(decimal: true),
                decoration:
                    const InputDecoration(labelText: 'Amount to allocate (₹)')),
          const SizedBox(height: 16),
          FilledButton(
              onPressed: !valid
                  ? null
                  : () => Navigator.pop(context, <String, dynamic>{
                        'loan_id': loanId,
                        'payment_id': selected!.id,
                        'amount': amount.text,
                        'reason':
                            'Owner selected the corrected loan and instalment',
                      }),
              child: const Text('Save correction')),
        ]));
  }
}

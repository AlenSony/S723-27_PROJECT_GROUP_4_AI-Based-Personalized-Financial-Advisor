import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/api_endpoints.dart';
import '../models/repayment_tracker.dart';
import '../providers/repayment_tracker_provider.dart';
import 'repayment_widgets.dart';

class AddLoanSheet extends ConsumerStatefulWidget {
  const AddLoanSheet({super.key});
  @override
  ConsumerState<AddLoanSheet> createState() => _AddLoanSheetState();
}

class _AddLoanSheetState extends ConsumerState<AddLoanSheet> {
  final form = GlobalKey<FormState>();
  final Json body = {};
  DateTime? start;
  Object? error;
  bool saving = false;

  Future<void> submit() async {
    if (!form.currentState!.validate()) return;
    form.currentState!.save();
    setState(() {
      saving = true;
      error = null;
    });
    try {
      await ref.read(repaymentWriterProvider)(ApiEndpoints.loans, {
        ...body,
        'start_date': start!.toIso8601String().split('T').first,
      });
      if (mounted) Navigator.pop(context);
    } catch (e) {
      if (mounted) {
        setState(() {
          saving = false;
          error = e;
        });
      }
    }
  }

  Widget field(String key, String label,
          {bool numeric = false,
          bool optional = false,
          String? hint,
          int? limit}) =>
      Padding(
          padding: const EdgeInsets.only(bottom: 14),
          child: TextFormField(
              decoration: InputDecoration(
                  labelText: label, helperText: hint, helperMaxLines: 2),
              enabled: !saving,
              maxLength: limit,
              keyboardType: numeric
                  ? const TextInputType.numberWithOptions(decimal: true)
                  : null,
              validator: (input) {
                final value = input!.trim();
                if (value.isEmpty) return optional ? null : 'Required';
                if (key == 'loan_reference' && value.length < 3) {
                  return 'Enter at least three characters';
                }
                if (!numeric) return null;
                final n = num.tryParse(value);
                if (key == 'tenure_months') {
                  return n is int && n > 0 && n <= 480
                      ? null
                      : 'Use 1 to 480 months';
                }
                if (n == null ||
                    !n.isFinite ||
                    n < 0 ||
                    (key != 'interest_rate' && n == 0)) {
                  return 'Enter a valid number';
                }
                return null;
              },
              onSaved: (input) {
                body.remove(key);
                if (input!.trim().isNotEmpty) body[key] = input.trim();
              }));

  @override
  Widget build(BuildContext context) => Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: Form(
          key: form,
          child:
              Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            field('nickname', 'Nickname', limit: 80),
            field('bank_name', 'Lender'),
            field('loan_type', 'Loan type'),
            field('loan_reference', 'Loan reference (optional)',
                optional: true,
                hint:
                    'Use the statement reference or a masked value such as ****8842.'),
            field('repayment_account_id', 'Repayment account (optional)',
                optional: true,
                hint: 'Use the same account label as your statement upload.'),
            field('principal_amount', 'Original principal (₹)', numeric: true),
            field('interest_rate', 'Annual interest (%)', numeric: true),
            field('tenure_months', 'Tenure in months', numeric: true),
            field('emi_amount', 'Monthly EMI (₹, optional)',
                numeric: true,
                optional: true,
                hint: 'Leave blank to calculate the EMI.'),
            FormField<DateTime>(
                validator: (_) => start == null ? 'Choose a start date' : null,
                builder: (state) => Column(children: [
                      OutlinedButton.icon(
                          icon: const Icon(Icons.calendar_month_outlined),
                          label: Text(start == null
                              ? 'Choose loan start date'
                              : shortDate(start!.toIso8601String())),
                          onPressed: saving
                              ? null
                              : () async {
                                  final picked = await showDatePicker(
                                      context: context,
                                      initialDate: start ?? DateTime.now(),
                                      firstDate: DateTime(1970),
                                      lastDate:
                                          DateTime(DateTime.now().year + 5));
                                  if (mounted && picked != null) {
                                    setState(() => start = picked);
                                    state.didChange(picked);
                                  }
                                }),
                      Text(state.errorText ??
                          'First instalment falls one month later.'),
                    ])),
            if (error != null) TrackerError(error!),
            const SizedBox(height: 16),
            FilledButton(
                onPressed: saving ? null : submit,
                child: Text(saving ? 'Saving…' : 'Save loan')),
          ])));
}

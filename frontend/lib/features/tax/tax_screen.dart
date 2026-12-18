import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/network/api_client.dart';
import '../../core/network/api_exceptions.dart';
import '../../core/providers/financial_data_provider.dart';
import '../auth/providers/auth_provider.dart';
import 'save_report.dart' if (dart.library.js_interop) 'save_report_web.dart';
import 'tax_results.dart';
import 'tax_review.dart';

class TaxScreen extends ConsumerStatefulWidget {
  const TaxScreen({super.key});
  @override
  ConsumerState<TaxScreen> createState() => _TaxScreenState();
}

class _TaxScreenState extends ConsumerState<TaxScreen> {
  static const years = {
    2026: 'FY 2026–27 · Tax year 2026–27',
    2025: 'FY 2025–26 · AY 2026–27',
    2024: 'FY 2024–25 · AY 2025–26',
  };
  static const incomeFields = {
    'salary': 'Salary',
    'interest': 'Bank and deposit interest',
    'other_income': 'Other ordinary income',
  };
  static const fields = {
    'profit': 'Taxable business profit',
    'old_exemptions': 'Salary exemptions · old regime',
    'old_deductions': 'Eligible deductions · old regime',
    'new_deductions': 'Eligible deductions · new regime',
    'tds': 'TDS from Form 26AS',
    'prepaid': 'Advance and self-assessment tax',
  };
  final amounts = {
    for (final k in [...incomeFields.keys, ...fields.keys])
      k: TextEditingController()
  };
  final edited = <String>{};
  Map<String, dynamic>? statement;
  bool loadingIncome = false, incomeFailed = false;
  int incomeRequest = 0;
  final form = GlobalKey<FormState>();
  int year = 2026;
  String? occupation;
  String age = 'Under 60';
  bool ordinary = false, busy = false;
  Map<String, String> overrides = {};
  Map<String, dynamic>? report;
  String? error;
  final scroll = ScrollController();

  @override
  void initState() {
    super.initState();
    ref.listenManual(financialDataVersionProvider, (previous, next) {
      if (previous != null && previous.token != next.token) {
        setState(() {
          clearInputs();
          occupation = null;
          age = 'Under 60';
        });
      }
      if (next.token != null) loadIncome();
    }, fireImmediately: true);
  }

  void clearInputs() {
    incomeRequest++;
    edited.clear();
    statement = null;
    loadingIncome = incomeFailed = false;
    report = null;
    overrides = {};
    error = null;
    ordinary = false;
    for (final c in amounts.values) {
      c.clear();
    }
  }

  String detected(String key) {
    final value = statement?[key] as num?;
    if (value == null || value == 0) return '';
    return value.toStringAsFixed(value % 1 == 0 ? 0 : 2);
  }

  void applyIncome(Map<String, dynamic> data) {
    statement = data;
    loadingIncome = incomeFailed = false;
    for (final key in incomeFields.keys) {
      if (!edited.contains(key)) amounts[key]!.text = detected(key);
    }
  }

  Future<void> loadIncome() async {
    final request = ++incomeRequest;
    setState(() {
      loadingIncome = true;
      incomeFailed = false;
    });
    try {
      final result = await ref.read(apiClientProvider).post(
          '/tax/statement-income',
          data: {'year': year, 'overrides': overrides});
      if (!mounted || request != incomeRequest) return;
      setState(() => applyIncome(result));
    } catch (_) {
      if (!mounted || request != incomeRequest) return;
      setState(() {
        applyIncome({});
        incomeFailed = true;
      });
    }
  }

  @override
  void dispose() {
    for (final c in amounts.values) {
      c.dispose();
    }
    scroll.dispose();
    super.dispose();
  }

  Future<void> run({String? export, Map<String, String>? adjustments}) async {
    if (busy || (report == null && !(form.currentState?.validate() ?? false))) {
      return;
    }
    final session = ref.read(authSessionTokenProvider);
    final body = <String, dynamic>{
      'year': year,
      'age': age,
      'occupation': occupation,
      'ordinary_resident': ordinary,
      'overrides': adjustments ?? overrides,
      // Omit untouched defaults so receipt edits and exports use current ledger data.
      for (final e in amounts.entries)
        if (e.value.text.trim().isNotEmpty &&
            (!incomeFields.containsKey(e.key) || edited.contains(e.key)))
          e.key: e.value.text.trim()
    };
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final result = await ref.read(apiClientProvider).post(
          '/tax/analysis${export == null ? '' : '?export=$export'}',
          data: body,
          receiveTimeout: const Duration(seconds: 90));
      if (!mounted || session != ref.read(authSessionTokenProvider)) return;
      if (export != null) {
        final saved = await saveReport(
            base64Decode(result['content'] as String),
            'tax-$year-${year + 1}.$export');
        if (mounted && saved) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
              content: Text('Report sent to your selected destination.')));
        }
      } else {
        setState(() {
          report = result;
          overrides = adjustments ?? overrides;
          if (result['statement_income'] != null) {
            incomeRequest++;
            applyIncome(result['statement_income']);
          }
        });
        scroll.jumpTo(0);
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => error = e is ApiException && e.statusCode != 422
          ? e.message
          : export != null
              ? 'Could not save the report. Choose a writable folder and try again.'
              : 'Check your annual amounts and selected transactions, then try again.');
      scroll.jumpTo(0);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> review() async {
    final changes = await Navigator.of(context).push<Map<String, String>>(
        MaterialPageRoute(
            builder: (_) => TaxReview(report: report!, overrides: overrides)));
    if (mounted && changes != null) await run(adjustments: changes);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final r = report;
    return Scaffold(
        appBar: AppBar(title: const Text('Tax analysis'), actions: [
          if (r != null)
            PopupMenuButton<String>(
                tooltip: 'Download report',
                enabled: !busy,
                icon: const Icon(Icons.file_download_outlined),
                onSelected: (type) => run(export: type),
                itemBuilder: (_) => const [
                      PopupMenuItem(value: 'pdf', child: Text('Download PDF')),
                      PopupMenuItem(
                          value: 'xlsx', child: Text('Download Excel'))
                    ])
        ]),
        body: SafeArea(
            child: Align(
                alignment: Alignment.topCenter,
                child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 900),
                    child: Column(children: [
                      if (busy) const LinearProgressIndicator(),
                      Expanded(
                          child: IgnorePointer(
                              ignoring: busy,
                              child: ListView(
                                  controller: scroll,
                                  padding:
                                      const EdgeInsets.fromLTRB(16, 16, 16, 48),
                                  children: [
                                    if (error != null)
                                      Padding(
                                          padding:
                                              const EdgeInsets.only(bottom: 16),
                                          child: Text(error!,
                                              style: TextStyle(
                                                  color: theme
                                                      .colorScheme.error))),
                                    if (r == null)
                                      setup(theme)
                                    else ...[
                                      Wrap(
                                          alignment: WrapAlignment.spaceBetween,
                                          crossAxisAlignment:
                                              WrapCrossAlignment.center,
                                          children: [
                                            Text(years[year]!,
                                                style: theme
                                                    .textTheme.titleMedium),
                                            TextButton.icon(
                                                icon: const Icon(Icons.tune),
                                                label:
                                                    const Text('Edit inputs'),
                                                onPressed: () {
                                                  setState(() {
                                                    report = null;
                                                    error = null;
                                                  });
                                                  scroll.jumpTo(0);
                                                })
                                          ]),
                                      TaxResults(
                                          report: r,
                                          onReview: review,
                                          onExport: (type) =>
                                              run(export: type)),
                                    ],
                                  ])))
                    ])))));
  }

  Widget incomeSection(ThemeData theme) {
    final months = statement?['months'] as int? ?? 0;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('Annual income', style: theme.textTheme.titleMedium),
      const SizedBox(height: 6),
      if (loadingIncome) ...[
        const LinearProgressIndicator(),
        const SizedBox(height: 6),
        const Text('Reading statement credits…'),
      ] else if (incomeFailed)
        Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: [
          const Text(
              'Could not load statement amounts. You can enter them manually.'),
          TextButton(onPressed: loadIncome, child: const Text('Retry')),
        ])
      else if (months == 0)
        const Text(
            'No statement activity for this year. Add a statement or select another year.')
      else ...[
        Text(
            'Statement activity in $months of 12 months.${months < 12 ? ' No projection for missing months.' : ''}'),
        const SizedBox(height: 4),
        const Text(
            'Salary credits may be take-home pay. Check gross salary against Form 16 and gross interest against your bank certificates.'),
        if ((statement?['interest'] ?? 0) > 0)
          Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(
                  'Bank interest ${rupees(statement!['bank_interest'])}  ·  Deposit interest ${rupees(statement!['deposit_interest'])}',
                  style: theme.textTheme.bodySmall)),
        if ((statement?['business_receipts'] ?? 0) > 0)
          Text(
              'Business receipts ${rupees(statement!['business_receipts'])}. Enter profit separately below.'),
      ],
      const SizedBox(height: 18),
      amountFields(incomeFields),
      const SizedBox(height: 8),
      Text(
          'Edits replace the statement amount for this year. Enter 0 to exclude an amount or leave it blank to use the statement.',
          style: theme.textTheme.bodySmall),
    ]);
  }

  Widget amountFields(Map<String, String> labels) => LayoutBuilder(
        builder: (context, b) => Wrap(spacing: 16, runSpacing: 18, children: [
          for (final entry in labels.entries)
            SizedBox(
                width: b.maxWidth >= 570 ? (b.maxWidth - 16) / 2 : b.maxWidth,
                child: amountField(entry.key, entry.value)),
        ]),
      );

  Widget amountField(String key, String label) {
    final fromLedger = incomeFields.containsKey(key);
    final changed = edited.contains(key);
    final found = detected(key).isNotEmpty;
    String? source;
    if (fromLedger && !loadingIncome && !incomeFailed && statement != null) {
      source = found
          ? 'Statement · ${rupees(statement![key])}'
          : 'No matching credits';
    }
    return TextFormField(
      controller: amounts[key],
      key: ValueKey(key),
      onChanged: fromLedger
          ? (value) => setState(() {
                if (value.trim().isEmpty) {
                  edited.remove(key);
                } else {
                  edited.add(key);
                }
              })
          : null,
      keyboardType: const TextInputType.numberWithOptions(decimal: true),
      decoration: InputDecoration(
        labelText: label,
        prefixText: '₹ ',
        helperText: source,
        suffixIcon: (changed || amounts[key]!.text.isEmpty) && found
            ? IconButton(
                tooltip: 'Restore statement amount for $label',
                icon: const Icon(Icons.restore_rounded),
                onPressed: () => setState(() {
                      edited.remove(key);
                      amounts[key]!.text = detected(key);
                    }))
            : null,
        border: const OutlineInputBorder(),
      ),
      validator: (value) {
        final text = value?.trim() ?? '';
        if (text.isEmpty) return null;
        return RegExp(r'^\d{1,11}(\.\d{1,2})?$').hasMatch(text) &&
                double.parse(text) <= 1e10
            ? null
            : 'Enter a positive amount or zero';
      },
    );
  }

  Widget setup(ThemeData theme) => Form(
      key: form,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        TaxPanel(
            tint: true,
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Review your tax year',
                  style: theme.textTheme.headlineSmall),
              const SizedBox(height: 10),
              const Text(
                  'Check receipts across your uploaded accounts, review unusual activity and compare Indian tax regimes. No PAN required.'),
              const SizedBox(height: 10),
              OutlinedButton.icon(
                  onPressed: () => context.go('/profile'),
                  icon: const Icon(Icons.add),
                  label: const Text('Add statement')),
              const SizedBox(height: 8),
              const Text(
                  'Use a different account label for each bank account. Excel and CSV need transaction_date, description, debit_amount and credit_amount.'),
            ])),
        const SizedBox(height: 18),
        TaxPanel(
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
              DropdownButtonFormField<int>(
                  initialValue: year,
                  isExpanded: true,
                  decoration:
                      const InputDecoration(labelText: 'Financial year'),
                  items: [
                    for (final e in years.entries)
                      DropdownMenuItem(value: e.key, child: Text(e.value))
                  ],
                  onChanged: (v) {
                    if (v == null || v == year) return;
                    setState(() {
                      year = v;
                      clearInputs();
                    });
                    loadIncome();
                  }),
              const SizedBox(height: 18),
              DropdownButtonFormField<String>(
                  initialValue: occupation,
                  isExpanded: true,
                  decoration: const InputDecoration(labelText: 'Income source'),
                  items: [
                    for (final v in ['Salaried', 'Business', 'Both', 'Other'])
                      DropdownMenuItem(
                          value: v,
                          child: Text(v == 'Both' ? 'Salary and business' : v))
                  ],
                  validator: (v) =>
                      v == null ? 'Choose an income source' : null,
                  onChanged: (v) => setState(() => occupation = v)),
              const SizedBox(height: 18),
              DropdownButtonFormField<String>(
                  initialValue: age,
                  isExpanded: true,
                  decoration:
                      const InputDecoration(labelText: 'Age at year end'),
                  items: [
                    for (final v in ['Under 60', '60–79', '80+'])
                      DropdownMenuItem(value: v, child: Text(v))
                  ],
                  onChanged: (v) => setState(() => age = v!)),
              const SizedBox(height: 16),
              CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  controlAffinity: ListTileControlAffinity.leading,
                  value: ordinary,
                  onChanged: (v) => setState(() => ordinary = v == true),
                  title: const Text(
                      'I am an Indian tax resident with only ordinary slab-rate income.'),
                  subtitle: const Text(
                      'Leave unchecked for statement analysis only. Estimates cover gross income up to ₹50 lakh.')),
              const Divider(height: 28),
              incomeSection(theme),
              const SizedBox(height: 12),
              ExpansionTile(
                  tilePadding: EdgeInsets.zero,
                  maintainState: true,
                  childrenPadding: const EdgeInsets.only(bottom: 12),
                  initiallyExpanded:
                      fields.keys.any((k) => amounts[k]!.text.isNotEmpty) ||
                          occupation == 'Both' ||
                          occupation == 'Business',
                  title: const Text('Business profit, deductions and TDS'),
                  subtitle: const Text(
                      'Use Form 16, AIS, Form 26AS and your accounts.'),
                  children: [
                    const Text(
                        'Enter verified annual business profit. Blank tax credits and deductions count as zero.'),
                    const SizedBox(height: 16),
                    amountFields(fields),
                    const SizedBox(height: 14),
                    const Text(
                        'Enter only verified amounts allowed in each regime. Exclude the automatic salary standard deduction.'),
                  ]),
              const SizedBox(height: 16),
              FilledButton.icon(
                  onPressed: () => run(),
                  icon: const Icon(Icons.analytics_outlined),
                  label: Text(
                      ordinary ? 'Compare regimes' : 'Analyse statements')),
              const SizedBox(height: 12),
              Text(
                  'Changes apply to this analysis only. Switching years clears entered amounts. Verify the estimate with a Chartered Accountant before filing.',
                  style: theme.textTheme.bodySmall),
            ]))
      ]));
}

import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_format.dart';
import '../../../data/models/recommendations.dart';
import '../../auth/providers/auth_provider.dart';
import '../../dashboard/widgets/dashboard_panel.dart';
import '../../risk_profile/models/risk_profile.dart';
import '../../risk_profile/models/tolerance_question.dart';
import '../../risk_profile/providers/risk_profile_provider.dart';
import '../models/investment_plan.dart';
import '../providers/investment_plan_provider.dart';
import '../providers/market_analysis_provider.dart';
import '../screens/sip_scenarios_screen.dart';
import '../services/sip_reminder.dart';
import 'analysis_widgets.dart';
import 'plan_projection_chart.dart';

class MyPlanView extends ConsumerWidget {
  const MyPlanView({super.key, required this.onRefresh});
  final Future<void> Function() onRefresh;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final preferences = ref.watch(investmentPlanProvider);
    final recommendations = ref.watch(recommendationsProvider);
    final risk = ref.watch(riskProfileProvider);
    return preferences.when(
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (_, __) => Center(
          child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const Text('Your saved plan could not be loaded.'),
          const SizedBox(height: 12),
          FilledButton.tonalIcon(
            onPressed: () => ref.read(investmentPlanProvider.notifier).load(),
            icon: const Icon(Icons.refresh),
            label: const Text('Retry saved plan'),
          ),
        ]),
      )),
      data: (saved) => _PlanEditor(
        key: ValueKey(ref.watch(authSessionTokenProvider)),
        saved: saved,
        recommendations: recommendations,
        risk: risk,
        onRefresh: onRefresh,
        onSave: (draft) =>
            ref.read(investmentPlanProvider.notifier).save(draft),
        onRetryRisk: () => ref.read(riskProfileProvider.notifier).loadProfile(),
        onRetryRecommendations: () => ref.invalidate(recommendationsProvider),
      ),
    );
  }
}

class _PlanEditor extends StatefulWidget {
  const _PlanEditor(
      {super.key,
      required this.saved,
      required this.recommendations,
      required this.risk,
      required this.onSave,
      required this.onRefresh,
      required this.onRetryRisk,
      required this.onRetryRecommendations});
  final InvestmentPlan? saved;
  final AsyncValue<PersonalizedRecommendationResponse> recommendations;
  final AsyncValue<RiskProfileMeResponse?> risk;
  final Future<void> Function(InvestmentPlan) onSave;
  final Future<void> Function() onRefresh;
  final VoidCallback onRetryRisk, onRetryRecommendations;
  @override
  State<_PlanEditor> createState() => _PlanEditorState();
}

class _PlanEditorState extends State<_PlanEditor> {
  final _form = GlobalKey<FormState>();
  final _simulatorHeading = GlobalKey();
  final _budget = TextEditingController();
  final _name = TextEditingController();
  final _target = TextEditingController();
  final _initial = TextEditingController();
  final _sip = TextEditingController();
  final _months = TextEditingController();
  final _rate = TextEditingController();
  final _income = TextEditingController();
  final _incomeGrowth = TextEditingController();
  final _reminderDay = TextEditingController();
  bool _budgetEdited = false,
      _scenarioEdited = false,
      _saving = false,
      _dirty = false;
  String? _saveError;
  String? _reminderFeedback;
  bool _reminderEnabled = false;
  bool _reminderUpdatePending = false;
  int? _goalIndex;

  PersonalizedRecommendationResponse? get _data =>
      widget.recommendations.asData?.value;
  RiskProfile? get _profile => widget.risk.asData?.value?.profile;
  double? get _profileIncome {
    final income = _profile?.financialDeclaration?['monthly_income'];
    return income is num && income.isFinite && income > 0 && income <= 1e8
        ? income.toDouble()
        : null;
  }

  String? get _unavailable {
    final recent = _profile?.guidance['monthly_cash_surplus'];
    if (recent is num && recent.isFinite && recent <= 0) {
      return 'Your recent statements show no additional budget for new investments.';
    }
    return planUnavailableReason(_data);
  }

  double? get _limit {
    if (_unavailable != null) return null;
    final surplus = _data!.surplus.monthlySurplus;
    final recent = _profile?.guidance['monthly_cash_surplus'];
    final available = recent is num && recent.isFinite && recent > 0
        ? math.min(surplus, recent.toDouble())
        : surplus;
    return (math.min(1e8, available) * 100).floor() / 100;
  }

  static String _number(double value) => value == value.roundToDouble()
      ? value.toStringAsFixed(0)
      : value.toStringAsFixed(2);
  double? _value(TextEditingController controller) =>
      double.tryParse(controller.text.trim());

  double? get _validBudget {
    final limit = _limit;
    final budget = _value(_budget);
    if (limit == null ||
        budget == null ||
        !budget.isFinite ||
        budget < 0 ||
        budget > limit ||
        !_isWholePaise(budget)) {
      return null;
    }
    return budget;
  }

  bool _isWholePaise(double amount) =>
      (amount * 100 - (amount * 100).round()).abs() < 0.00001;

  @override
  void initState() {
    super.initState();
    final saved = widget.saved;
    _budget.text = _number(saved?.monthlyBudget ?? _limit ?? 0);
    _budgetEdited = saved?.monthlyBudget != null;
    _name.text = saved?.goalName ?? 'Custom scenario';
    _target.text =
        saved?.targetAmount == null ? '' : _number(saved!.targetAmount!);
    _initial.text = _number(saved?.initialAmount ?? 0);
    _sip.text = _number(saved?.monthlySip ?? _limit ?? 0);
    _months.text = '${saved?.months ?? 60}';
    _rate.text = _number(saved?.annualReturnPct ?? 0);
    final income = saved?.monthlyIncome ?? _profileIncome;
    _income.text = income == null ? '' : _number(income);
    _incomeGrowth.text = _number(saved?.annualIncomeGrowthPct ?? 0);
    _reminderEnabled = saved?.reminderDay != null;
    _reminderDay.text = '${saved?.reminderDay ?? 1}';
    if (saved == null && (_profile?.goals.isNotEmpty ?? false)) _loadGoal(0);
  }

  @override
  void didUpdateWidget(covariant _PlanEditor oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!_budgetEdited && widget.saved?.monthlyBudget == null) {
      _budget.text = _number(_limit ?? 0);
    }
    if (!_scenarioEdited && widget.saved == null) {
      _sip.text = _number(_limit ?? 0);
      final income = _profileIncome;
      if (_income.text.isEmpty && income != null) {
        _income.text = _number(income);
      }
      if (_goalIndex == null && (_profile?.goals.isNotEmpty ?? false)) {
        _loadGoal(0);
      }
    }
  }

  @override
  void dispose() {
    for (final controller in [
      _budget,
      _name,
      _target,
      _initial,
      _sip,
      _months,
      _rate,
      _income,
      _incomeGrowth,
      _reminderDay,
    ]) {
      controller.dispose();
    }
    super.dispose();
  }

  void _loadGoal(int index) {
    final goal = _profile!.goals[index];
    _goalIndex = index;
    _name.text = goalLabel(goal.goalType);
    final target = goal.targetAmount;
    _target.text = target == null || target <= 0 ? '' : _number(target);
    _months.text = '${math.max(1, (goal.horizonYears * 12).round())}';
    // No liquid reserves or holdings are assumed to be earmarked for a goal.
    _initial.text = '0';
  }

  String? _validateNumber(String? text,
      {required double max,
      double min = 0,
      bool optional = false,
      bool integer = false}) {
    if (optional && (text == null || text.trim().isEmpty)) return null;
    final value = double.tryParse(text?.trim() ?? '');
    if (value == null || !value.isFinite) return 'Enter a valid number';
    if (value < min || value > max) {
      return 'Enter ${_number(min)} to ${_number(max)}';
    }
    if (integer && value != value.roundToDouble()) return 'Use whole months';
    return null;
  }

  InvestmentPlan? _draft() {
    if (_validateNumber(_target.text, max: 1e10, min: 0.01, optional: true) !=
            null ||
        _validateNumber(_initial.text, max: 1e9) != null ||
        _validateNumber(_sip.text, max: 1e8) != null ||
        _validateNumber(_months.text, max: 600, min: 1, integer: true) !=
            null ||
        _validateNumber(_rate.text, max: 30, min: -20) != null ||
        _validateNumber(_income.text, max: 1e8, min: 0.01, optional: true) !=
            null ||
        _validateNumber(_incomeGrowth.text, max: 30) != null) {
      return null;
    }
    return InvestmentPlan(
      // A temporary data outage must not overwrite a saved budget.
      monthlyBudget:
          _limit == null ? widget.saved?.monthlyBudget : _validBudget,
      goalName: _name.text.trim(),
      targetAmount: _value(_target),
      initialAmount: _value(_initial)!,
      monthlySip: _value(_sip)!,
      months: _value(_months)!.round(),
      annualReturnPct: _value(_rate)!,
      monthlyIncome: _value(_income),
      annualIncomeGrowthPct: _value(_incomeGrowth)!,
      reminderDay:
          _reminderEnabled ? int.tryParse(_reminderDay.text.trim()) : null,
    );
  }

  void _changed({bool budget = false}) => setState(() {
        _dirty = true;
        _saveError = null;
        _reminderFeedback = null;
        if (budget) {
          _budgetEdited = true;
        } else {
          _scenarioEdited = true;
        }
      });

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    final draft = _draft();
    if (draft == null) return;
    final updateReminder = supportsSipNotifications &&
        (draft.reminderDay != null ||
            widget.saved?.reminderDay != null ||
            _reminderUpdatePending);
    setState(() {
      _saving = true;
      _saveError = null;
      _reminderFeedback = null;
    });
    try {
      await widget.onSave(draft);
      if (mounted) {
        final reminderUpdated =
            updateReminder ? await updateSipReminder(draft.reminderDay) : null;
        if (!mounted) return;
        setState(() {
          _dirty = false;
          _budgetEdited = draft.monthlyBudget != null;
          _budget.text = _number(draft.monthlyBudget ?? _limit ?? 0);
          _scenarioEdited = true;
          if (reminderUpdated == false) {
            _reminderUpdatePending = true;
            _reminderFeedback = draft.reminderDay == null
                ? 'Plan saved. The device reminder could not be turned off. Try saving again.'
                : 'Plan saved. Allow notifications in device settings and save again to schedule the reminder.';
          } else if (reminderUpdated == true && draft.reminderDay != null) {
            _reminderFeedback = 'Monthly reminder scheduled on this device.';
          }
          if (reminderUpdated == true) _reminderUpdatePending = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => _saveError =
            'Could not save your plan. Your changes are still here. Try again.');
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final data = _data;
    final draft = _draft();
    final projection = draft == null
        ? null
        : SipProjection(
            initial: draft.initialAmount,
            monthly: draft.monthlySip,
            months: draft.months,
            annualReturnPct: draft.annualReturnPct,
            annualIncomeGrowthPct: draft.annualIncomeGrowthPct,
            target: draft.targetAmount,
          );
    return RefreshIndicator(
        onRefresh: widget.onRefresh,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 100),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            Form(
                key: _form,
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Wrap(
                        alignment: WrapAlignment.spaceBetween,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        spacing: 12,
                        runSpacing: 8,
                        children: [
                          TextButton.icon(
                            onPressed: () {
                              final heading = _simulatorHeading.currentContext;
                              if (heading != null) {
                                Scrollable.ensureVisible(heading,
                                    duration:
                                        const Duration(milliseconds: 220));
                              }
                            },
                            icon: const Icon(Icons.arrow_downward_rounded,
                                size: 16),
                            label: const Text('Jump to SIP simulator'),
                          ),
                          if (data != null)
                            AsOfStatusChip(
                              timestamp: DateTime.tryParse(
                                  data.scanCompletedAt ??
                                      data.generatedAt ??
                                      ''),
                              isDemoMode: data.isDemoMode,
                              isStale: data.isStale,
                            ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      _monthlyPlan(context),
                      const SizedBox(height: 32),
                      Text('Goal & SIP simulator',
                          key: _simulatorHeading,
                          style: theme.textTheme.headlineSmall),
                      const SizedBox(height: 6),
                      Text(
                          'See what a monthly contribution could build. Change any assumption to explore a different outcome.',
                          style: theme.textTheme.bodyMedium?.copyWith(
                              color: theme.colorScheme.onSurfaceVariant)),
                      const SizedBox(height: 20),
                      _goalPicker(context),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton(
                          onPressed: _saving
                              ? null
                              : () {
                                  _income.text = '50000';
                                  _sip.text = '5000';
                                  _initial.text = '0';
                                  _months.text = '120';
                                  _rate.text = '8';
                                  _incomeGrowth.text = '5';
                                  _changed();
                                },
                          child: const Text('Try ₹5,000 on ₹50,000 income'),
                        ),
                      ),
                      const SizedBox(height: 20),
                      LayoutBuilder(builder: (context, constraints) {
                        final inputs = _simulationInputs(context);
                        final result =
                            _simulationResult(context, draft, projection);
                        if (constraints.maxWidth < 840) {
                          return Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                inputs,
                                const SizedBox(height: 24),
                                result,
                              ]);
                        }
                        return Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(flex: 5, child: inputs),
                              const SizedBox(width: 32),
                              Expanded(flex: 6, child: result),
                            ]);
                      }),
                      const SizedBox(height: 24),
                      const Text(
                          'Illustration only. Returns can be negative and are not guaranteed. '
                          'Uses an effective annual return converted to monthly growth, with SIP contributions '
                          'at month end. Targets are future rupee amounts; taxes, fees and inflation are excluded.'),
                      const SizedBox(height: 24),
                      _reminderSettings(),
                      const SizedBox(height: 16),
                      if (_saveError != null) ...[
                        Text(_saveError!,
                            style: TextStyle(color: theme.colorScheme.error),
                            semanticsLabel: _saveError),
                        const SizedBox(height: 12),
                      ],
                      Wrap(
                          spacing: 16,
                          runSpacing: 12,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            FilledButton.icon(
                              onPressed: _saving ? null : _save,
                              icon: _saving
                                  ? const SizedBox(
                                      width: 18,
                                      height: 18,
                                      child: CircularProgressIndicator(
                                          strokeWidth: 2))
                                  : const Icon(Icons.check_rounded),
                              label: Text(_saving ? 'Saving…' : 'Save my plan'),
                            ),
                            Semantics(
                                liveRegion: true,
                                child: Text(
                                    _dirty
                                        ? 'Unsaved changes'
                                        : widget.saved?.updatedAt != null
                                            ? 'Saved ${DateFormat.yMMMd().add_jm().format(widget.saved!.updatedAt!.toLocal())}'
                                            : 'Save your budget and scenario to your account',
                                    style: theme.textTheme.bodySmall)),
                          ]),
                      const SizedBox(height: 8),
                      Text(
                          'Saving does not move money or start a SIP. Your allocation is checked against the latest available financial data.',
                          style: theme.textTheme.bodySmall),
                    ])),
          ],
        ));
  }

  Widget _monthlyPlan(BuildContext context) {
    final data = _data;
    final theme = Theme.of(context);
    final limit = _limit;
    final budget = _value(_budget);
    final allocationBudget = _validBudget;
    final canAllocate = allocationBudget != null;
    final allocations = canAllocate
        ? allocateMonthlyBudget(allocationBudget, data!.allocation.allocations)
        : <double>[];
    return DashboardPanel(
        padding: const EdgeInsets.all(24),
        child: Material(
            type: MaterialType.transparency,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Wrap(
                    spacing: 16,
                    runSpacing: 8,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text('Your monthly investment plan',
                          style: theme.textTheme.titleLarge),
                      if (data?.hasRiskProfile ?? false)
                        Chip(
                            label: Text(
                                '${data!.allocation.riskCategoryUsed} allocation')),
                    ]),
                const SizedBox(height: 8),
                if (widget.recommendations.isLoading) ...[
                  const LinearProgressIndicator(),
                  const SizedBox(height: 12),
                  const Text('Checking your financial data and allocation…'),
                ] else if (_unavailable != null) ...[
                  Text(_unavailable!, style: theme.textTheme.bodyLarge),
                  const SizedBox(height: 12),
                  Wrap(spacing: 12, runSpacing: 8, children: [
                    if (data != null && !data.hasRiskProfile)
                      OutlinedButton(
                          onPressed: () =>
                              context.pushNamed('riskQuestionnaire'),
                          child: const Text('Complete risk profile')),
                    if (data != null && !data.surplus.sufficientData)
                      OutlinedButton(
                          onPressed: () => context.push('/statements'),
                          child: const Text('Upload statements')),
                    if (data != null && data.hasRiskProfile)
                      TextButton(
                          onPressed: () => context.pushNamed('riskProfile'),
                          child: const Text('Review financial profile')),
                    TextButton.icon(
                        onPressed: widget.onRetryRecommendations,
                        icon: const Icon(Icons.refresh_rounded),
                        label: const Text('Retry financial plan')),
                  ]),
                ] else ...[
                  Text(
                      'Available for new investments: ${formatINR(limit!)} / month',
                      style: theme.textTheme.titleMedium),
                  const SizedBox(height: 6),
                  const Text(
                      'Based on your statements and current risk assessment. Existing commitments are accounted for.'),
                  const SizedBox(height: 20),
                ],
                if (limit != null || widget.saved?.monthlyBudget != null) ...[
                  Align(
                      alignment: Alignment.centerLeft,
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 440),
                        child: TextFormField(
                          controller: _budget,
                          readOnly: limit == null || _saving,
                          key: const ValueKey('plan-budget'),
                          keyboardType: const TextInputType.numberWithOptions(
                              decimal: true),
                          autovalidateMode: AutovalidateMode.onUserInteraction,
                          decoration: InputDecoration(
                              labelText: 'Monthly plan budget',
                              prefixText: '₹ ',
                              helperText: limit == null
                                  ? 'Saved budget is paused until financial data is ready.'
                                  : 'Choose an amount up to your available surplus.',
                              helperMaxLines: 3),
                          validator: (value) {
                            if (limit == null) return null;
                            final error = _validateNumber(value, max: 1e8);
                            if (error != null) return error;
                            final amount = double.parse(value!);
                            if (!_isWholePaise(amount)) {
                              return 'Use up to two decimal places';
                            }
                            if (amount > limit) {
                              return 'Keep your plan within ${formatINR(limit)}';
                            }
                            return null;
                          },
                          onChanged: (_) => _changed(budget: true),
                        ),
                      )),
                  if (limit != null) ...[
                    const SizedBox(height: 12),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      for (final share in [0.5, 0.75, 1.0])
                        ActionChip(
                            label: Text(share == 1
                                ? 'Use full surplus'
                                : '${(share * 100).round()}% of surplus'),
                            onPressed: _saving
                                ? null
                                : () {
                                    _budget.text = _number(
                                        (limit * share * 100).floor() / 100);
                                    _changed(budget: true);
                                  }),
                    ]),
                  ],
                ],
                if (canAllocate) ...[
                  const SizedBox(height: 24),
                  ClipRRect(
                      borderRadius: BorderRadius.circular(6),
                      child: SizedBox(
                          height: 12,
                          child: Row(children: [
                            for (var i = 0;
                                i < data!.allocation.allocations.length;
                                i++)
                              if (data.allocation.allocations[i].weightPct > 0)
                                Expanded(
                                    flex: math.max(
                                        1,
                                        (data.allocation.allocations[i]
                                                    .weightPct *
                                                100)
                                            .round()),
                                    child: ColoredBox(
                                        color: _allocationColor(i),
                                        child: const SizedBox.expand())),
                          ]))),
                  const SizedBox(height: 16),
                  for (var i = 0; i < allocations.length; i++)
                    ExpansionTile(
                      tilePadding: EdgeInsets.zero,
                      leading: CircleAvatar(
                          radius: 6, backgroundColor: _allocationColor(i)),
                      title: Text(data.allocation.allocations[i].assetClass),
                      subtitle: Text(
                          '${_number(data.allocation.allocations[i].weightPct)}% · ${formatINR(allocations[i], decimalDigits: 2)} / month'),
                      childrenPadding: const EdgeInsets.only(bottom: 16),
                      expandedCrossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(data.allocation.allocations[i].rationale),
                        if (data.allocation.allocations[i].description
                            .isNotEmpty) ...[
                          const SizedBox(height: 6),
                          Text(data.allocation.allocations[i].description),
                        ],
                      ],
                    ),
                  const SizedBox(height: 8),
                  Text(
                      '${formatINR(limit! - allocationBudget)} of additional surplus left unallocated.',
                      style: theme.textTheme.bodySmall),
                ] else if (limit != null &&
                    budget != null &&
                    budget > limit) ...[
                  const SizedBox(height: 16),
                  Text(
                      'Your budget exceeds the latest available surplus. Reduce it to see your monthly allocation.',
                      style: TextStyle(color: theme.colorScheme.error)),
                ],
                if (data != null &&
                    {
                      ...data.surplus.constraintsApplied,
                      ...data.allocation.constraints,
                      ...data.warnings
                    }.isNotEmpty)
                  ExpansionTile(
                      tilePadding: EdgeInsets.zero,
                      title: const Text('How this plan was calculated'),
                      children: [
                        for (final note in {
                          ...data.surplus.constraintsApplied,
                          ...data.allocation.constraints,
                          ...data.warnings
                        })
                          Padding(
                              padding: const EdgeInsets.only(bottom: 12),
                              child: Align(
                                  alignment: Alignment.centerLeft,
                                  child: Text(note))),
                      ]),
              ],
            )));
  }

  Widget _goalPicker(BuildContext context) {
    final goals = _profile?.goals ?? <GoalItemData>[];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (widget.risk.isLoading)
        const Text('Loading goals from your risk profile…'),
      if (widget.risk.hasError)
        Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: [
          const Text('Profile goals could not be loaded.'),
          TextButton(
              onPressed: widget.onRetryRisk, child: const Text('Retry goals')),
        ]),
      Wrap(spacing: 8, runSpacing: 8, children: [
        ChoiceChip(
            label: const Text('Custom scenario'),
            selected: _goalIndex == null,
            onSelected: _saving
                ? null
                : (_) {
                    setState(() {
                      _goalIndex = null;
                      _name.text = 'Custom scenario';
                    });
                    _changed();
                  }),
        for (var i = 0; i < goals.length; i++)
          ChoiceChip(
              label: Text(
                  '${goalLabel(goals[i].goalType)} · ${_number(goals[i].horizonYears)} yr'),
              selected: _goalIndex == i,
              onSelected: _saving
                  ? null
                  : (_) {
                      setState(() => _loadGoal(i));
                      _changed();
                    }),
      ]),
      if (_goalIndex != null && _goalIndex! < goals.length) ...[
        const SizedBox(height: 10),
        Text(
            'Loaded from your profile. Confirm the time remaining and money already set aside.'
            '${goals[_goalIndex!].effectiveCategory == null ? '' : ' Goal risk limit: ${goals[_goalIndex!].effectiveCategory}.'}'
            '${goals[_goalIndex!].mayNeedEarlyWithdrawal ? ' You may need early access to this money.' : ''}',
            style: Theme.of(context).textTheme.bodySmall),
      ],
    ]);
  }

  Widget _simulationInputs(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextFormField(
              controller: _name,
              readOnly: _saving,
              decoration: const InputDecoration(labelText: 'Scenario name'),
              maxLength: 80,
              validator: (value) => value == null || value.trim().isEmpty
                  ? 'Name your scenario'
                  : null,
              onChanged: (_) => _changed()),
          const SizedBox(height: 16),
          _input(_target, 'Goal target (optional)', 'goal-target',
              max: 1e10,
              min: 0.01,
              optional: true,
              helper: 'Target amount in future rupees.'),
          const SizedBox(height: 20),
          _input(_initial, 'Already set aside for this goal', 'goal-initial',
              max: 1e9,
              helper:
                  'Exclude your emergency reserve and money for other goals.'),
          const SizedBox(height: 20),
          _input(_income, 'Monthly income (optional)', 'goal-income',
              max: 1e8, min: 0.01, optional: true),
          const SizedBox(height: 20),
          _input(_sip, 'Monthly SIP contribution', 'goal-sip', max: 1e8),
          Align(
              alignment: Alignment.centerLeft,
              child: TextButton.icon(
                onPressed: _saving || _validBudget == null
                    ? null
                    : () {
                        _sip.text = _budget.text;
                        _changed();
                      },
                icon: const Icon(Icons.south_rounded, size: 16),
                label: const Text('Use my plan budget'),
              )),
          const SizedBox(height: 8),
          _input(
              _incomeGrowth, 'Annual income growth (%)', 'goal-income-growth',
              max: 30,
              money: false,
              helper: 'Your SIP rises by this percentage every 12 months.'),
          const SizedBox(height: 20),
          _input(_months, 'Time remaining (months)', 'goal-months',
              max: 600, min: 1, integer: true, money: false),
          const SizedBox(height: 12),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final years in [1, 3, 5, 10])
              ActionChip(
                  label: Text('$years ${years == 1 ? 'year' : 'years'}'),
                  onPressed: _saving
                      ? null
                      : () {
                          _months.text = '${years * 12}';
                          _changed();
                        }),
          ]),
          const SizedBox(height: 20),
          _input(_rate, 'Assumed annual return (%)', 'goal-rate',
              max: 30,
              min: -20,
              money: false,
              helper:
                  'Your assumption, not a forecast or a return recommended for your risk profile.'),
          const SizedBox(height: 12),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final rate in [-5, 0, 6, 10])
              ActionChip(
                  label: Text('$rate%'),
                  onPressed: _saving
                      ? null
                      : () {
                          _rate.text = '$rate';
                          _changed();
                        }),
          ]),
        ],
      );

  Widget _input(TextEditingController controller, String label, String key,
          {required double max,
          double min = 0,
          bool optional = false,
          bool integer = false,
          bool money = true,
          String? helper}) =>
      TextFormField(
        controller: controller,
        key: ValueKey(key),
        readOnly: _saving,
        keyboardType:
            TextInputType.numberWithOptions(decimal: !integer, signed: min < 0),
        autovalidateMode: AutovalidateMode.onUserInteraction,
        decoration: InputDecoration(
            labelText: label,
            prefixText: money ? '₹ ' : null,
            helperText: helper,
            helperMaxLines: 4),
        validator: (value) => _validateNumber(value,
            max: max, min: min, optional: optional, integer: integer),
        onChanged: (_) => _changed(),
      );

  Widget _reminderSettings() {
    final savedDay = widget.saved?.reminderDay;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Monthly mutual fund reminder'),
          subtitle: Text(supportsSipNotifications
              ? 'Schedule a notification on this phone when you save.'
              : 'Save your preferred day, then import the reminder into your calendar.'),
          value: _reminderEnabled,
          onChanged: _saving
              ? null
              : (enabled) {
                  _reminderEnabled = enabled;
                  _changed();
                },
        ),
        if (_reminderEnabled) ...[
          const SizedBox(height: 12),
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 260),
            child: TextFormField(
              key: const ValueKey('goal-reminder-day'),
              controller: _reminderDay,
              readOnly: _saving,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'Day of the month',
                helperText: 'Choose 1 to 28. Reminder time is 9 a.m.',
                helperMaxLines: 2,
              ),
              validator: (value) {
                final day = int.tryParse(value?.trim() ?? '');
                return day == null || day < 1 || day > 28
                    ? 'Enter a whole day from 1 to 28'
                    : null;
              },
              onChanged: (_) => _changed(),
            ),
          ),
          if (!supportsSipNotifications && savedDay != null && !_dirty) ...[
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: _saving
                  ? null
                  : () async {
                      try {
                        if (await exportSipReminder(savedDay) && mounted) {
                          setState(() => _reminderFeedback =
                              'Open the calendar file to import your monthly reminder.');
                        }
                      } catch (_) {
                        if (mounted) {
                          setState(() => _reminderFeedback =
                              'Could not export the calendar reminder. Try again.');
                        }
                      }
                    },
              icon: const Icon(Icons.calendar_month_outlined),
              label: const Text('Export calendar reminder'),
            ),
          ],
        ],
        if (_reminderFeedback != null)
          Semantics(liveRegion: true, child: Text(_reminderFeedback!)),
      ],
    );
  }

  Widget _simulationResult(
      BuildContext context, InvestmentPlan? draft, SipProjection? projection) {
    final theme = Theme.of(context);
    if (projection == null || draft == null) {
      return const DashboardPanel(
        child: Text('Check your inputs to update the projection.'),
      );
    }
    final required = projection.requiredMonthly;
    final comparedBudget = _validBudget;
    return DashboardPanel(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Your scenario', style: theme.textTheme.titleLarge),
            const SizedBox(height: 6),
            Text(
                '${draft.months} months · ${_number(draft.annualReturnPct)}% assumed annual return',
                style: theme.textTheme.bodySmall),
            const SizedBox(height: 24),
            PlanProjectionChart(projection: projection),
            const SizedBox(height: 12),
            OutlinedButton.icon(
                onPressed: () => Navigator.of(context).push(
                    MaterialPageRoute<void>(
                        builder: (_) => SipScenariosScreen(plan: draft))),
                icon: const Icon(Icons.insights),
                label: const Text('Explore SIP scenarios')),
            const SizedBox(height: 24),
            _resultLine(
                context, 'Projected value', formatINR(projection.futureValue),
                prominent: true),
            _resultLine(context, 'Your contributions',
                formatINR(projection.contributed)),
            _resultLine(
                context,
                projection.growth < 0
                    ? 'Illustrative loss'
                    : 'Illustrative growth',
                formatINR(projection.growth)),
            if (draft.monthlyIncome != null)
              _resultLine(context, 'Starting share of monthly income',
                  '${_number(draft.monthlySip / draft.monthlyIncome! * 100)}%'),
            if (draft.monthlyIncome != null &&
                draft.monthlySip > draft.monthlyIncome!)
              Text('The starting SIP exceeds the monthly income entered.',
                  style: TextStyle(color: theme.colorScheme.error)),
            if (draft.annualIncomeGrowthPct > 0 && draft.months > 12)
              _resultLine(
                  context,
                  'Monthly SIP from year 2',
                  formatINR(draft.monthlySip *
                      (1 + draft.annualIncomeGrowthPct / 100))),
            if (draft.targetAmount != null) ...[
              const Divider(height: 32),
              _resultLine(
                  context, 'Goal target', formatINR(draft.targetAmount!)),
              _resultLine(
                  context, 'Projected shortfall', formatINR(projection.gap!)),
              _resultLine(
                  context,
                  draft.annualIncomeGrowthPct > 0
                      ? 'Starting monthly SIP needed'
                      : 'Monthly SIP needed',
                  '${formatINR(required!.ceilToDouble())} / mo',
                  prominent: true),
              const SizedBox(height: 12),
              Text(required == 0
                  ? 'Your starting amount could cover this target under these assumptions.'
                  : comparedBudget == null
                      ? 'Affordability is unverified. This is a hypothetical contribution.'
                      : required > comparedBudget
                          ? 'This target needs ${formatINR((required - comparedBudget).ceilToDouble())} more per month than your plan budget. Try a longer timeline or a smaller target.'
                          : 'The estimated starting SIP fits within your current plan budget.'),
            ],
            if (comparedBudget != null &&
                draft.monthlySip > comparedBudget) ...[
              const SizedBox(height: 16),
              Text(
                  'This simulated SIP exceeds your monthly plan budget by ${formatINR(draft.monthlySip - comparedBudget)}. Your actual plan is unchanged.',
                  style: TextStyle(color: theme.colorScheme.error)),
            ],
            const SizedBox(height: 16),
            Text(
                'This scenario models one goal. The same monthly budget cannot fund multiple goals at once. Changing the scenario does not change your risk assessment or asset allocation.',
                style: theme.textTheme.bodySmall),
          ],
        ));
  }

  Widget _resultLine(BuildContext context, String label, String value,
          {bool prominent = false}) =>
      Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: Wrap(
            alignment: WrapAlignment.spaceBetween,
            spacing: 16,
            runSpacing: 4,
            children: [
              Text(label),
              Text(value,
                  style: prominent
                      ? Theme.of(context)
                          .textTheme
                          .titleLarge
                          ?.copyWith(fontWeight: FontWeight.w700)
                      : Theme.of(context).textTheme.titleSmall)
            ],
          ));

  Color _allocationColor(int index) => const [
        Color(0xFF7454B5),
        Color(0xFFA995E8),
        Color(0xFF368F83),
        Color(0xFFCE9D45)
      ][index % 4];
}

String goalLabel(String value) => value
    .split('_')
    .where((word) => word.isNotEmpty)
    .map((word) => '${word[0].toUpperCase()}${word.substring(1)}')
    .join(' ');

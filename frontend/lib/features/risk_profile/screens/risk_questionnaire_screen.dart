import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../models/tolerance_question.dart';
import '../providers/risk_profile_provider.dart';

class RiskQuestionnaireScreen extends ConsumerStatefulWidget {
  const RiskQuestionnaireScreen({super.key});

  @override
  ConsumerState<RiskQuestionnaireScreen> createState() =>
      _RiskQuestionnaireScreenState();
}

class _RiskQuestionnaireScreenState
    extends ConsumerState<RiskQuestionnaireScreen> {
  int _currentStep = 0; // 0: Section A, 1: Section B, 2: Section C
  bool _isSubmitting = false;
  String? _errorMessage;
  final Map<String, String> _answers = {};

  // Section A: Financial Declaration Form Controllers
  final _formKeyA = GlobalKey<FormState>();
  final _incomeController = TextEditingController();
  final _expensesController = TextEditingController();
  final _emiController = TextEditingController(text: '0');
  final _savingsController = TextEditingController();
  final _investmentsController = TextEditingController(text: '0');
  final _ageController = TextEditingController(text: '28');

  String _employmentType = 'private';
  int _dependents = 0;
  bool _hasHealthInsurance = true;
  bool _hasLifeInsurance = true;

  // Section B: Goals
  final List<GoalItemData> _goals = [
    GoalItemData(
      goalType: 'wealth_growth',
      targetAmount: 500000,
      horizonYears: 5.0,
      mayNeedEarlyWithdrawal: false,
    ),
  ];

  @override
  void initState() {
    super.initState();
    // Pre-fill existing profile data if available
    final profile = ref.read(riskProfileProvider).value?.profile;
    if (profile != null) {
      _answers.addAll(profile.toleranceResponses);
      final decl = profile.financialDeclaration;
      if (decl != null) {
        final income = decl['monthly_income'];
        if (income != null && (income as num) > 0) {
          _incomeController.text = income.toInt().toString();
        }
        final exp = decl['essential_expenses'];
        if (exp != null && (exp as num) >= 0) {
          _expensesController.text = exp.toInt().toString();
        }
        final emi = decl['monthly_emi'];
        if (emi != null) {
          _emiController.text = (emi as num).toInt().toString();
        }
        final sav = decl['liquid_savings'];
        if (sav != null && (sav as num) >= 0) {
          _savingsController.text = sav.toInt().toString();
        }
        final inv = decl['existing_investments'];
        if (inv != null) {
          _investmentsController.text = (inv as num).toInt().toString();
        }
        final age = decl['age'];
        if (age != null) {
          _ageController.text = age.toString();
        }
        _employmentType = decl['employment_type']?.toString() ?? 'private';
        _dependents = (decl['dependents'] as num?)?.toInt() ?? 0;
        _hasHealthInsurance = decl['has_health_insurance'] as bool? ?? true;
        _hasLifeInsurance = decl['has_life_insurance'] as bool? ?? true;
      }
      if (profile.goals.isNotEmpty) {
        _goals.clear();
        for (final g in profile.goals) {
          _goals.add(GoalItemData(
            goalType: g.goalType,
            targetAmount: g.targetAmount,
            horizonYears: g.horizonYears,
            mayNeedEarlyWithdrawal: g.mayNeedEarlyWithdrawal,
          ));
        }
      }
    }
  }

  @override
  void dispose() {
    _incomeController.dispose();
    _expensesController.dispose();
    _emiController.dispose();
    _savingsController.dispose();
    _investmentsController.dispose();
    _ageController.dispose();
    super.dispose();
  }

  bool _validateSectionA() {
    if (_formKeyA.currentState?.validate() == false) {
      return false;
    }
    // Section A's Form may be detached while submitting from a later step.
    final values = [
      _expensesController,
      _emiController,
      _savingsController,
      _investmentsController
    ].map((c) => double.tryParse(c.text.trim())).toList();
    final age = int.tryParse(_ageController.text.trim());
    if (values.any((v) => v == null || !v.isFinite || v < 0) ||
        age == null ||
        age < 18 ||
        age > 100) {
      setState(() => _errorMessage =
          'Enter valid expenses, savings, investments, and age in Financial Situation.');
      return false;
    }
    final income = double.tryParse(_incomeController.text.trim()) ?? 0;
    if (!income.isFinite || income <= 0) {
      setState(
          () => _errorMessage = 'Monthly income must be greater than zero.');
      return false;
    }
    setState(() => _errorMessage = null);
    return true;
  }

  bool _validateSectionB() {
    if (_goals.isEmpty) {
      setState(() => _errorMessage = 'Please add at least one financial goal.');
      return false;
    }
    for (final g in _goals) {
      if (g.horizonYears <= 0) {
        setState(
            () => _errorMessage = 'Goal horizon must be greater than 0 years.');
        return false;
      }
    }
    setState(() => _errorMessage = null);
    return true;
  }

  Future<void> _submit() async {
    if (!_validateSectionA()) {
      setState(() => _currentStep = 0);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(_errorMessage ??
                'Please complete Section A: Financial Situation'),
            backgroundColor: AppColors.error,
            behavior: SnackBarBehavior.floating,
          ),
        );
      }
      return;
    }
    if (!_validateSectionB()) {
      setState(() => _currentStep = 1);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
                _errorMessage ?? 'Please complete Section B: Financial Goals'),
            backgroundColor: AppColors.error,
            behavior: SnackBarBehavior.floating,
          ),
        );
      }
      return;
    }

    final questions =
        ref.read(riskQuestionnaireProvider).value?.questions ?? [];
    if (questions.isEmpty ||
        questions.any((q) => !q.options.any((o) => o.id == _answers[q.id]))) {
      setState(() {
        _currentStep = 2;
        _errorMessage =
            'Please answer all risk tolerance questions before submitting.';
      });
      return;
    }

    setState(() {
      _isSubmitting = true;
      _errorMessage = null;
    });

    final declaration = FinancialDeclarationData(
      monthlyIncome: double.tryParse(_incomeController.text.trim()) ?? 0,
      employmentType: _employmentType,
      essentialExpenses: double.tryParse(_expensesController.text.trim()) ?? 0,
      monthlyEmi: double.tryParse(_emiController.text.trim()) ?? 0,
      liquidSavings: double.tryParse(_savingsController.text.trim()) ?? 0,
      existingInvestments:
          double.tryParse(_investmentsController.text.trim()) ?? 0,
      dependents: _dependents,
      hasHealthInsurance: _hasHealthInsurance,
      hasLifeInsurance: _hasLifeInsurance,
      age: int.tryParse(_ageController.text.trim()) ?? 28,
    );

    final goalsPayload = _goals.map((g) => g.toJson()).toList();

    try {
      await ref.read(riskProfileProvider.notifier).submitAssessment(
        financialDeclaration: declaration.toJson(),
        goals: goalsPayload,
        responses: {for (final q in questions) q.id: _answers[q.id]!},
      );
      // Ensure local state reflects latest server computation
      await ref.read(riskProfileProvider.notifier).loadProfile();

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Risk assessment updated successfully!'),
            backgroundColor: AppColors.success,
            behavior: SnackBarBehavior.floating,
          ),
        );
        if (context.canPop()) {
          context.pop(true);
        } else {
          context.go('/risk-profile');
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorMessage = e.toString().replaceAll('Exception: ', '');
          _isSubmitting = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final questionnaireAsync = ref.watch(riskQuestionnaireProvider);
    final profileAsync = ref.watch(riskProfileProvider);
    final isRetake = profileAsync.value?.profile != null;
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      backgroundColor: AppColors.backgroundLight,
      appBar: AppBar(
        title: Text(
          isRetake ? 'Retake Risk Assessment' : 'Risk Assessment',
          style: textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w700,
            color: AppColors.textPrimaryLight,
          ),
        ),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.transparent,
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 12.0),
            child: FilledButton.icon(
              onPressed: _isSubmitting ? null : () => _submit(),
              style: FilledButton.styleFrom(
                backgroundColor: AppColors.primary,
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10)),
              ),
              icon: _isSubmitting
                  ? const SizedBox(
                      width: 14,
                      height: 14,
                      child: CircularProgressIndicator(
                          color: Colors.white, strokeWidth: 2),
                    )
                  : const Icon(Icons.check_circle_outline_rounded, size: 16),
              label: const Text(
                'Submit',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
              ),
            ),
          ),
        ],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(1),
          child: Container(color: AppColors.borderLight, height: 1),
        ),
      ),
      body: questionnaireAsync.when(
        loading: () => const Center(
          child: CircularProgressIndicator(color: AppColors.primary),
        ),
        error: (err, stack) => Center(
          child: Padding(
            padding: const EdgeInsets.all(24.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Icon(Icons.error_outline_rounded,
                    color: AppColors.error, size: 48),
                const SizedBox(height: 16),
                Text('Could not load questionnaire',
                    style: textTheme.titleMedium),
                const SizedBox(height: 8),
                Text(
                  err.toString(),
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.grey),
                ),
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: () => ref.refresh(riskQuestionnaireProvider),
                  child: const Text('Retry'),
                ),
              ],
            ),
          ),
        ),
        data: (questionnaire) {
          final questions = questionnaire.questions;
          return Column(
            children: [
              _buildStepIndicator(),
              if (_errorMessage != null)
                Container(
                  margin: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.error.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                        color: AppColors.error.withValues(alpha: 0.3)),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.error_outline,
                          color: AppColors.error, size: 20),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          _errorMessage!,
                          style: const TextStyle(
                            color: AppColors.error,
                            fontSize: 13,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              Expanded(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(20, 20, 20, 32),
                  child: _buildCurrentStepContent(questionnaire, questions),
                ),
              ),
            ],
          );
        },
      ),
      bottomNavigationBar: questionnaireAsync.whenOrNull(
        data: (questionnaire) => SafeArea(
          child: _buildBottomBar(questionnaire.questions),
        ),
      ),
    );
  }

  Widget _buildStepIndicator() {
    final steps = [
      '1. Situation',
      '2. Goals',
      '3. Attitude',
    ];

    return Container(
      color: Colors.white,
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      child: Row(
        children: List.generate(steps.length, (index) {
          final isActive = index == _currentStep;
          final isCompleted = index < _currentStep;

          return Expanded(
            child: InkWell(
              onTap: _isSubmitting
                  ? null
                  : () {
                      if (index == _currentStep) return;
                      setState(() {
                        _currentStep = index;
                        _errorMessage = null;
                      });
                    },
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            steps[index],
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: isActive
                                  ? FontWeight.w700
                                  : (isCompleted
                                      ? FontWeight.w600
                                      : FontWeight.w500),
                              color: isActive
                                  ? AppColors.primary
                                  : (isCompleted
                                      ? AppColors.textPrimaryLight
                                      : AppColors.textMuted),
                            ),
                          ),
                          const SizedBox(height: 6),
                          Container(
                            height: 4,
                            decoration: BoxDecoration(
                              color: isActive
                                  ? AppColors.primary
                                  : (isCompleted
                                      ? AppColors.primary.withValues(alpha: 0.5)
                                      : AppColors.borderLight),
                              borderRadius: BorderRadius.circular(2),
                            ),
                          ),
                        ],
                      ),
                    ),
                    if (index < steps.length - 1) const SizedBox(width: 8),
                  ],
                ),
              ),
            ),
          );
        }),
      ),
    );
  }

  Widget _buildCurrentStepContent(
      QuestionnaireResponse questionnaire, List<ToleranceQuestion> questions) {
    switch (_currentStep) {
      case 0:
        return _buildSectionA(questionnaire.sectionA);
      case 1:
        return _buildSectionB(questionnaire.sectionB);
      default:
        return _buildToleranceSection(questions);
    }
  }

  // ── SECTION A: FINANCIAL SITUATION ──────────────────────────────────────────

  Widget _buildToleranceSection(List<ToleranceQuestion> questions) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Text('Risk Tolerance',
            style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        const Text(
            'Your experience and comfort with investment risk are assessed separately from your financial capacity.'),
        const SizedBox(height: 16),
        for (final q in questions)
          Card(
            margin: const EdgeInsets.only(bottom: 16),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(q.text,
                        style: const TextStyle(fontWeight: FontWeight.w600)),
                    RadioGroup<String>(
                      groupValue: _answers[q.id],
                      onChanged: (value) => setState(() {
                        if (value != null) _answers[q.id] = value;
                        _errorMessage = null;
                      }),
                      child: Column(children: [
                        for (final option in q.options)
                          RadioListTile<String>(
                            value: option.id,
                            title: Text(option.text),
                            enabled: !_isSubmitting,
                            contentPadding: EdgeInsets.zero,
                          ),
                      ]),
                    ),
                  ]),
            ),
          ),
      ],
    );
  }

  Widget _buildSectionA(SectionASchema? schema) {
    final income = double.tryParse(_incomeController.text.trim()) ?? 0;
    final expenses = double.tryParse(_expensesController.text.trim()) ?? 0;
    final emi = double.tryParse(_emiController.text.trim()) ?? 0;
    final isExpenseHigh = (income > 0) && (expenses + emi > income);

    return Form(
      key: _formKeyA,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildSectionHeader(
            title: 'Section A: Financial Situation',
            description:
                'These facts determine your Financial Capacity score. If bank statements are uploaded, statements take precedence.',
          ),
          const SizedBox(height: 20),

          // Monthly Income
          _buildNumericField(
            controller: _incomeController,
            label: 'Monthly Take-Home Income (INR)',
            hint: 'e.g. 75,000',
            isRequired: true,
            validator: (v) {
              final val = double.tryParse(v ?? '');
              if (val == null || val <= 0) {
                return 'Enter a valid positive monthly income';
              }
              return null;
            },
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 16),

          // Employment Type
          _buildEmploymentTypeDropdown(schema),
          const SizedBox(height: 16),

          // Essential Expenses
          _buildNumericField(
            controller: _expensesController,
            label: 'Essential Monthly Living Expenses (Rent, Food, Utilities)',
            hint: 'e.g. 25,000',
            isRequired: true,
            validator: (v) {
              final val = double.tryParse(v ?? '');
              if (val == null || val < 0) return 'Expenses cannot be negative';
              return null;
            },
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 16),

          // Monthly EMI
          _buildNumericField(
            controller: _emiController,
            label: 'Current Monthly Loan / EMI Payments',
            hint: 'e.g. 10,000 (Enter 0 if none)',
            isRequired: true,
            validator: (v) {
              final val = double.tryParse(v ?? '');
              if (val == null || val < 0) return 'EMI cannot be negative';
              return null;
            },
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 12),

          if (isExpenseHigh)
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.amber.shade50,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.amber.shade300),
              ),
              child: Row(
                children: [
                  Icon(Icons.warning_amber_rounded,
                      color: Colors.amber.shade800, size: 20),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Notice: Declared expenses (₹${expenses.toInt()}) + EMI (₹${emi.toInt()}) exceed monthly income (₹${income.toInt()}). We will proceed, but this will reduce your capacity score.',
                      style: TextStyle(
                        fontSize: 12,
                        color: Colors.amber.shade900,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          const SizedBox(height: 16),

          // Liquid Savings
          _buildNumericField(
            controller: _savingsController,
            label: 'Liquid Savings (Bank balance + Fixed Deposits)',
            hint: 'e.g. 1,50,000',
            isRequired: true,
            validator: (v) {
              final val = double.tryParse(v ?? '');
              if (val == null || val < 0) return 'Savings cannot be negative';
              return null;
            },
          ),
          const SizedBox(height: 16),

          // Existing Investments
          _buildNumericField(
            controller: _investmentsController,
            label: 'Existing Investments (Mutual Funds, Stocks, PF - Optional)',
            hint: 'e.g. 3,00,000 (0 if none)',
            isRequired: false,
          ),
          const SizedBox(height: 16),

          // Dependents & Age in a 2-column row
          Row(
            children: [
              Expanded(
                child: _buildDependentsDropdown(),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: _buildNumericField(
                  controller: _ageController,
                  label: 'Age (Years)',
                  hint: 'e.g. 28',
                  isRequired: true,
                  validator: (v) {
                    final val = int.tryParse(v ?? '');
                    if (val == null || val < 18 || val > 100) {
                      return 'Age 18-100';
                    }
                    return null;
                  },
                ),
              ),
            ],
          ),
          const SizedBox(height: 20),

          // Insurance Toggles
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: AppColors.borderLight),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Insurance Coverage',
                  style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                ),
                const SizedBox(height: 8),
                Material(
                    color: Colors.transparent,
                    child: SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Health Insurance Policy',
                          style: TextStyle(
                              fontSize: 14, fontWeight: FontWeight.w600)),
                      subtitle: const Text(
                          'Protects against unexpected medical expenses',
                          style: TextStyle(fontSize: 12, color: Colors.grey)),
                      value: _hasHealthInsurance,
                      activeThumbColor: AppColors.primary,
                      onChanged: (val) =>
                          setState(() => _hasHealthInsurance = val),
                    )),
                const Divider(),
                Material(
                    color: Colors.transparent,
                    child: SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Life / Term Insurance Policy',
                          style: TextStyle(
                              fontSize: 14, fontWeight: FontWeight.w600)),
                      subtitle: const Text(
                          'Provides financial security for dependents',
                          style: TextStyle(fontSize: 12, color: Colors.grey)),
                      value: _hasLifeInsurance,
                      activeThumbColor: AppColors.primary,
                      onChanged: (val) =>
                          setState(() => _hasLifeInsurance = val),
                    )),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEmploymentTypeDropdown(SectionASchema? schema) {
    final types = schema?.employmentTypes ??
        ['govt', 'private', 'business', 'freelance', 'student', 'other'];

    final labels = {
      'govt': 'Government / Public Sector',
      'private': 'Private Sector Salaried',
      'business': 'Business Owner / Self-Employed',
      'freelance': 'Freelancer / Gig Economy',
      'student': 'Student',
      'other': 'Other',
    };

    final effectiveValue = types.contains(_employmentType)
        ? _employmentType
        : (types.isNotEmpty ? types.first : null);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Employment Type',
          style: TextStyle(
              fontSize: 13, fontWeight: FontWeight.w600, color: Colors.black),
        ),
        const SizedBox(height: 6),
        DropdownButtonFormField<String>(
          value: effectiveValue,
          style: const TextStyle(color: Colors.black, fontSize: 14),
          decoration: _inputDecoration(''),
          items: types
              .map((t) => DropdownMenuItem(
                    value: t,
                    child: Text(labels[t] ?? t.toUpperCase(),
                        style: const TextStyle(color: Colors.black)),
                  ))
              .toList(),
          onChanged: (val) {
            if (val != null) setState(() => _employmentType = val);
          },
        ),
      ],
    );
  }

  Widget _buildDependentsDropdown() {
    final effectiveValue = _dependents.clamp(0, 10);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Dependents',
          style: TextStyle(
              fontSize: 13, fontWeight: FontWeight.w600, color: Colors.black),
        ),
        const SizedBox(height: 6),
        DropdownButtonFormField<int>(
          value: effectiveValue,
          style: const TextStyle(color: Colors.black, fontSize: 14),
          decoration: _inputDecoration(''),
          items: List.generate(
              11,
              (i) => DropdownMenuItem(
                  value: i,
                  child:
                      Text('$i', style: const TextStyle(color: Colors.black)))),
          onChanged: (val) {
            if (val != null) setState(() => _dependents = val);
          },
        ),
      ],
    );
  }

  Widget _buildNumericField({
    required TextEditingController controller,
    required String label,
    required String hint,
    required bool isRequired,
    String? Function(String?)? validator,
    void Function(String)? onChanged,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
              fontSize: 13, fontWeight: FontWeight.w600, color: Colors.black),
        ),
        const SizedBox(height: 6),
        TextFormField(
          controller: controller,
          style: const TextStyle(color: Colors.black),
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          inputFormatters: [
            FilteringTextInputFormatter.allow(RegExp(r'^\d*\.?\d*'))
          ],
          decoration: _inputDecoration(hint),
          validator: validator,
          onChanged: onChanged,
        ),
      ],
    );
  }

  InputDecoration _inputDecoration(String hint) {
    return InputDecoration(
      hintText: hint,
      hintStyle: TextStyle(color: AppColors.textMuted),
      labelStyle: const TextStyle(color: Colors.black),
      filled: true,
      fillColor: Colors.white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: Colors.grey.shade300),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: Colors.grey.shade300),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: AppColors.primary, width: 2),
      ),
    );
  }

  // ── SECTION B: FINANCIAL GOALS ──────────────────────────────────────────────

  Widget _buildSectionB(SectionBSchema? schema) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader(
          title: 'Section B: Financial Goals',
          description:
              'Goals tailor your recommendation horizon caps without altering your raw risk tolerance score.',
        ),
        const SizedBox(height: 20),
        ListView.separated(
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          itemCount: _goals.length,
          separatorBuilder: (_, __) => const SizedBox(height: 16),
          itemBuilder: (context, index) => _buildGoalCard(index, schema),
        ),
        const SizedBox(height: 16),
        OutlinedButton.icon(
          onPressed: () {
            setState(() {
              _goals.add(GoalItemData(
                goalType: 'house',
                targetAmount: 2500000,
                horizonYears: 7.0,
                mayNeedEarlyWithdrawal: false,
              ));
            });
          },
          icon: const Icon(Icons.add_rounded),
          label: const Text('Add Another Goal'),
          style: OutlinedButton.styleFrom(
            foregroundColor: AppColors.primary,
            side: const BorderSide(color: AppColors.primary),
            shape:
                RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            minimumSize: const Size.fromHeight(48),
          ),
        ),
        const SizedBox(height: 28),
        SizedBox(
          width: double.infinity,
          height: 52,
          child: FilledButton.icon(
            onPressed: _isSubmitting ? null : () => _submit(),
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.primary,
              shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14)),
            ),
            icon: _isSubmitting
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(
                        color: Colors.white, strokeWidth: 2),
                  )
                : const Icon(Icons.check_circle_outline_rounded, size: 20),
            label: const Text(
              'Submit Assessment',
              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildGoalCard(int index, SectionBSchema? schema) {
    final goal = _goals[index];
    final goalLabels = {
      'emergency_fund': 'Emergency Fund',
      'house': 'Home Purchase / Downpayment',
      'education': 'Higher Education',
      'retirement': 'Retirement Fund',
      'wealth_growth': 'Long-term Wealth Growth',
      'other': 'Other Goal',
    };

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: AppColors.primary.withValues(alpha: 0.1),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: const Icon(Icons.flag_rounded,
                    color: AppColors.primary, size: 20),
              ),
              const SizedBox(width: 10),
              Text(
                'Goal #${index + 1}',
                style:
                    const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
              ),
              const Spacer(),
              if (_goals.length > 1)
                IconButton(
                  icon: const Icon(Icons.delete_outline_rounded,
                      color: AppColors.error),
                  onPressed: () => setState(() => _goals.removeAt(index)),
                ),
            ],
          ),
          const SizedBox(height: 16),

          // Goal Type
          const Text('Goal Type',
              style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Colors.black)),
          const SizedBox(height: 4),
          DropdownButtonFormField<String>(
            value: (schema?.goalTypes ??
                        [
                          'emergency_fund',
                          'house',
                          'education',
                          'retirement',
                          'wealth_growth',
                          'other'
                        ])
                    .contains(goal.goalType)
                ? goal.goalType
                : 'wealth_growth',
            style: const TextStyle(color: Colors.black, fontSize: 14),
            decoration: _inputDecoration(''),
            items: (schema?.goalTypes ??
                    [
                      'emergency_fund',
                      'house',
                      'education',
                      'retirement',
                      'wealth_growth',
                      'other'
                    ])
                .map((gt) => DropdownMenuItem(
                    value: gt,
                    child: Text(goalLabels[gt] ?? gt,
                        style: const TextStyle(color: Colors.black))))
                .toList(),
            onChanged: (val) {
              if (val != null) setState(() => goal.goalType = val);
            },
          ),
          const SizedBox(height: 12),

          // Target Amount (Optional)
          const Text('Target Amount (INR - Optional)',
              style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Colors.black)),
          const SizedBox(height: 4),
          TextFormField(
            initialValue: goal.targetAmount != null
                ? goal.targetAmount!.toInt().toString()
                : '',
            style: const TextStyle(color: Colors.black),
            keyboardType: TextInputType.number,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            decoration: _inputDecoration('e.g. 5,00,000'),
            onChanged: (val) {
              goal.targetAmount = double.tryParse(val.trim());
            },
          ),
          const SizedBox(height: 12),

          // Horizon Years Slider & Label
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text('Target Time Horizon:',
                  style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
              Text(
                '${goal.horizonYears.toStringAsFixed(1)} Years',
                style: const TextStyle(
                  fontWeight: FontWeight.w800,
                  color: AppColors.primary,
                  fontSize: 13,
                ),
              ),
            ],
          ),
          Slider(
            value: goal.horizonYears.clamp(0.5, 30.0),
            min: 0.5,
            max: 30.0,
            divisions: 59,
            activeColor: AppColors.primary,
            onChanged: (val) => setState(() => goal.horizonYears = val),
          ),
          const SizedBox(height: 4),

          // May Need Early Withdrawal
          Material(
              color: Colors.transparent,
              child: SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('May need early withdrawal?',
                    style:
                        TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                subtitle: const Text(
                    'Caps effective risk at Conservative to avoid liquidity lock-in',
                    style: TextStyle(fontSize: 11, color: Colors.grey)),
                value: goal.mayNeedEarlyWithdrawal,
                activeThumbColor: AppColors.primary,
                onChanged: (val) =>
                    setState(() => goal.mayNeedEarlyWithdrawal = val),
              )),
        ],
      ),
    );
  }

  Widget _buildSectionHeader(
      {required String title, required String description}) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: const TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w800,
            color: AppColors.textPrimaryLight,
          ),
        ),
        const SizedBox(height: 6),
        Text(
          description,
          style: TextStyle(
            fontSize: 13,
            color: AppColors.textSecondaryLight,
            height: 1.4,
          ),
        ),
      ],
    );
  }

  Widget _buildBottomBar(List<ToleranceQuestion> questions) {
    final isLastStep = _currentStep == 2;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
      decoration: BoxDecoration(
        color: Colors.white,
        border: Border(top: BorderSide(color: AppColors.borderLight)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.05),
            offset: const Offset(0, -2),
            blurRadius: 8,
          ),
        ],
      ),
      child: Row(
        children: [
          if (_currentStep > 0) ...[
            OutlinedButton(
              onPressed: _isSubmitting
                  ? null
                  : () => setState(() {
                        _currentStep--;
                        _errorMessage = null;
                      }),
              style: OutlinedButton.styleFrom(
                padding:
                    const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12)),
              ),
              child: const Text('Back'),
            ),
            const SizedBox(width: 10),
          ],
          if (!isLastStep) ...[
            Expanded(
              flex: 1,
              child: OutlinedButton(
                onPressed: _isSubmitting
                    ? null
                    : () {
                        if (_currentStep == 0) {
                          if (_validateSectionA()) {
                            setState(() => _currentStep = 1);
                          } else {
                            ScaffoldMessenger.of(context).showSnackBar(
                              SnackBar(
                                content: Text(_errorMessage ??
                                    'Please complete Section A'),
                                backgroundColor: AppColors.error,
                                behavior: SnackBarBehavior.floating,
                              ),
                            );
                          }
                        } else if (_validateSectionB()) {
                          setState(() => _currentStep = 2);
                        }
                      },
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12)),
                ),
                child: const Text('Continue'),
              ),
            ),
            const SizedBox(width: 10),
          ],
          Expanded(
            flex: isLastStep ? 1 : 1,
            child: FilledButton(
              onPressed: _isSubmitting ? null : () => _submit(),
              style: FilledButton.styleFrom(
                backgroundColor: AppColors.primary,
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12)),
              ),
              child: _isSubmitting
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(
                          color: Colors.white, strokeWidth: 2),
                    )
                  : Text(
                      isLastStep ? 'Submit Assessment' : 'Submit Now',
                      style: const TextStyle(
                          fontWeight: FontWeight.w700, fontSize: 14),
                      overflow: TextOverflow.ellipsis,
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

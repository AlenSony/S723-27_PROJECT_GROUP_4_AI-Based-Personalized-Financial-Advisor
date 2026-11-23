/// Models for the 3-part risk tolerance questionnaire.
library;

class ToleranceOption {
  final String id;
  final String text;

  const ToleranceOption({
    required this.id,
    required this.text,
  });

  factory ToleranceOption.fromJson(Map<String, dynamic> json) {
    return ToleranceOption(
      id: json['id'] as String? ?? '',
      text: json['text'] as String? ?? '',
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'text': text,
      };
}

class ToleranceQuestion {
  final String id;
  final String text;
  final List<ToleranceOption> options;

  const ToleranceQuestion({
    required this.id,
    required this.text,
    required this.options,
  });

  factory ToleranceQuestion.fromJson(Map<String, dynamic> json) {
    final opts = (json['options'] as List<dynamic>?)
            ?.map((e) => ToleranceOption.fromJson(e as Map<String, dynamic>))
            .toList() ??
        [];
    return ToleranceQuestion(
      id: json['id'] as String? ?? '',
      text: json['text'] as String? ?? '',
      options: opts,
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'text': text,
        'options': options.map((e) => e.toJson()).toList(),
      };
}

class SectionASchema {
  final List<String> employmentTypes;
  final List<Map<String, dynamic>> fields;

  const SectionASchema({
    required this.employmentTypes,
    required this.fields,
  });

  factory SectionASchema.fromJson(Map<String, dynamic> json) {
    return SectionASchema(
      employmentTypes: (json['employment_types'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          const [
            'govt',
            'private',
            'business',
            'freelance',
            'student',
            'other'
          ],
      fields: (json['fields'] as List<dynamic>?)
              ?.map((e) => Map<String, dynamic>.from(e as Map))
              .toList() ??
          const [],
    );
  }
}

class SectionBSchema {
  final List<String> goalTypes;

  const SectionBSchema({required this.goalTypes});

  factory SectionBSchema.fromJson(Map<String, dynamic> json) {
    return SectionBSchema(
      goalTypes: (json['goal_types'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          const [
            'emergency_fund',
            'house',
            'education',
            'retirement',
            'wealth_growth',
            'other'
          ],
    );
  }
}

class QuestionnaireResponse {
  final String version;
  final SectionASchema? sectionA;
  final SectionBSchema? sectionB;
  final List<ToleranceQuestion> questions;

  const QuestionnaireResponse({
    required this.version,
    this.sectionA,
    this.sectionB,
    required this.questions,
  });

  factory QuestionnaireResponse.fromJson(Map<String, dynamic> json) {
    final qs = (json['questions'] as List<dynamic>?)
            ?.map((e) => ToleranceQuestion.fromJson(e as Map<String, dynamic>))
            .toList() ??
        [];
    return QuestionnaireResponse(
      version: json['version'] as String? ?? 'grable_lytton_adapted_v3',
      sectionA: json['section_a'] != null
          ? SectionASchema.fromJson(json['section_a'] as Map<String, dynamic>)
          : null,
      sectionB: json['section_b'] != null
          ? SectionBSchema.fromJson(json['section_b'] as Map<String, dynamic>)
          : null,
      questions: qs,
    );
  }
}

/// User declaration model for Section A
class FinancialDeclarationData {
  double monthlyIncome;
  String employmentType;
  double essentialExpenses;
  double monthlyEmi;
  double liquidSavings;
  double existingInvestments;
  int dependents;
  bool hasHealthInsurance;
  bool hasLifeInsurance;
  int age;

  FinancialDeclarationData({
    this.monthlyIncome = 0.0,
    this.employmentType = 'private',
    this.essentialExpenses = 0.0,
    this.monthlyEmi = 0.0,
    this.liquidSavings = 0.0,
    this.existingInvestments = 0.0,
    this.dependents = 0,
    this.hasHealthInsurance = true,
    this.hasLifeInsurance = true,
    this.age = 28,
  });

  Map<String, dynamic> toJson() => {
        'monthly_income': monthlyIncome,
        'employment_type': employmentType,
        'essential_expenses': essentialExpenses,
        'monthly_emi': monthlyEmi,
        'liquid_savings': liquidSavings,
        'existing_investments': existingInvestments,
        'dependents': dependents,
        'has_health_insurance': hasHealthInsurance,
        'has_life_insurance': hasLifeInsurance,
        'age': age,
      };

  factory FinancialDeclarationData.fromJson(Map<String, dynamic> json) {
    return FinancialDeclarationData(
      monthlyIncome: (json['monthly_income'] as num?)?.toDouble() ?? 0.0,
      employmentType: json['employment_type'] as String? ?? 'private',
      essentialExpenses:
          (json['essential_expenses'] as num?)?.toDouble() ?? 0.0,
      monthlyEmi: (json['monthly_emi'] as num?)?.toDouble() ?? 0.0,
      liquidSavings: (json['liquid_savings'] as num?)?.toDouble() ?? 0.0,
      existingInvestments:
          (json['existing_investments'] as num?)?.toDouble() ?? 0.0,
      dependents: (json['dependents'] as num?)?.toInt() ?? 0,
      hasHealthInsurance: json['has_health_insurance'] as bool? ?? true,
      hasLifeInsurance: json['has_life_insurance'] as bool? ?? true,
      age: (json['age'] as num?)?.toInt() ?? 28,
    );
  }
}

/// User goal item model for Section B
class GoalItemData {
  String goalType;
  double? targetAmount;
  double horizonYears;
  bool mayNeedEarlyWithdrawal;
  String? effectiveCategory;

  GoalItemData({
    this.goalType = 'wealth_growth',
    this.targetAmount,
    this.horizonYears = 5.0,
    this.mayNeedEarlyWithdrawal = false,
    this.effectiveCategory,
  });

  Map<String, dynamic> toJson() => {
        'goal_type': goalType,
        if (targetAmount != null) 'target_amount': targetAmount,
        'horizon_years': horizonYears,
        'may_need_early_withdrawal': mayNeedEarlyWithdrawal,
      };

  factory GoalItemData.fromJson(Map<String, dynamic> json) {
    return GoalItemData(
      goalType: json['goal_type'] as String? ?? 'wealth_growth',
      targetAmount: (json['target_amount'] as num?)?.toDouble(),
      horizonYears: (json['horizon_years'] as num?)?.toDouble() ?? 5.0,
      mayNeedEarlyWithdrawal:
          json['may_need_early_withdrawal'] as bool? ?? false,
      effectiveCategory: json['effective_category'] as String?,
    );
  }
}

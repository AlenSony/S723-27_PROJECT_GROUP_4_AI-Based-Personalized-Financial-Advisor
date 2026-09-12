/// Models for the risk tolerance questionnaire.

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

class QuestionnaireResponse {
  final String version;
  final List<ToleranceQuestion> questions;

  const QuestionnaireResponse({
    required this.version,
    required this.questions,
  });

  factory QuestionnaireResponse.fromJson(Map<String, dynamic> json) {
    final qs = (json['questions'] as List<dynamic>?)
            ?.map((e) => ToleranceQuestion.fromJson(e as Map<String, dynamic>))
            .toList() ??
        [];
    return QuestionnaireResponse(
      version: json['version'] as String? ?? 'v1',
      questions: qs,
    );
  }
}

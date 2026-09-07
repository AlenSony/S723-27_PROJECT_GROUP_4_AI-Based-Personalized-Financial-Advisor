/// Data model for a single financial recommendation returned by the backend.
///
/// The [evidence] field is intentionally kept as an opaque [Map] because its
/// shape varies by recommendation type. The UI displays it as a simple
/// key-value list to keep recommendations auditable/traceable.
class Recommendation {
  const Recommendation({
    required this.id,
    required this.type,
    required this.priority,
    required this.title,
    required this.summary,
    required this.evidence,
    required this.suggestedAction,
    required this.generatedAt,
  });

  final String id;
  final String type;

  /// One of 'high', 'medium', 'low'.
  final String priority;
  final String title;
  final String summary;

  /// Structured numbers backing this recommendation — shape varies by type.
  final Map<String, dynamic> evidence;
  final String suggestedAction;
  final DateTime generatedAt;

  factory Recommendation.fromJson(Map<String, dynamic> json) {
    return Recommendation(
      id: json['id'] as String? ?? '',
      type: json['type'] as String? ?? '',
      priority: json['priority'] as String? ?? 'low',
      title: json['title'] as String? ?? '',
      summary: json['summary'] as String? ?? '',
      evidence: (json['evidence'] as Map<String, dynamic>?) ?? {},
      suggestedAction: json['suggested_action'] as String? ?? '',
      generatedAt: DateTime.tryParse(json['generated_at'] as String? ?? '') ??
          DateTime.now(),
    );
  }

  /// Sort weight for priority ordering (high first).
  int get priorityWeight {
    switch (priority.toLowerCase()) {
      case 'high':
        return 0;
      case 'medium':
        return 1;
      case 'low':
        return 2;
      default:
        return 3;
    }
  }
}

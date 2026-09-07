/// Riverpod provider for fetching financial recommendations.
///
/// Calls GET /recommendations and exposes an AsyncValue<List<Recommendation>>
/// so loading/error/empty states are handled through the existing AsyncValue
/// pattern.
///
/// Graceful fallback: if the backend endpoint doesn't exist yet (404), the
/// provider returns an empty list and sets a flag so the UI can distinguish
/// "no recommendations yet" from "endpoint not available."
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/api_endpoints.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exceptions.dart';
import '../models/recommendation.dart';

// ── State ────────────────────────────────────────────────────────────────────

class RecommendationsState {
  const RecommendationsState({
    this.recommendations = const [],
    this.isEndpointAvailable = true,
  });

  final List<Recommendation> recommendations;

  /// False when the backend returned a 404, meaning the recommendation engine
  /// hasn't been deployed yet. The UI shows a different empty-state message
  /// depending on this flag.
  final bool isEndpointAvailable;
}

// ── Provider ─────────────────────────────────────────────────────────────────

/// Exposes recommendations as an [AsyncValue] so the UI can react to
/// loading / data / error states using the same pattern as other providers.
final recommendationsProvider =
    FutureProvider<RecommendationsState>((ref) async {
  try {
    // TODO(backend): Remove this try/catch fallback once GET /recommendations
    // is implemented in the backend. Currently the endpoint does not exist.
    final response = await ApiClient.instance.get(ApiEndpoints.recommendations);

    final rawList = response['recommendations'] as List<dynamic>? ?? [];
    final recommendations = rawList
        .whereType<Map<String, dynamic>>()
        .map(Recommendation.fromJson)
        .toList()
      ..sort((a, b) => a.priorityWeight.compareTo(b.priorityWeight));

    return RecommendationsState(recommendations: recommendations);
  } on ServerException catch (e) {
    // 404 = endpoint not built yet → graceful empty state, not an error.
    if (e.statusCode == 404) {
      return const RecommendationsState(isEndpointAvailable: false);
    }
    // Any other server error → still return empty gracefully rather than
    // surfacing a scary error on the profile screen.
    return const RecommendationsState();
  } on ApiException {
    // Network/timeout errors → return empty rather than blocking the
    // profile screen with an error banner.
    return const RecommendationsState();
  }
});

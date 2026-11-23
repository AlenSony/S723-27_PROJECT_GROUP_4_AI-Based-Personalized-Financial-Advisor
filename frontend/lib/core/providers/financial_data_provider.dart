import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/auth/providers/auth_provider.dart';

/// Increment after a persisted financial change to reload dependent views.
final financialDataRevisionProvider = StateProvider<int>((ref) => 0);

/// Shared dependency for user data: reload on login/logout and on mutations.
final financialDataVersionProvider =
    Provider<({String? token, int revision})>((ref) {
  return (
    token: ref.watch(authSessionTokenProvider),
    revision: ref.watch(financialDataRevisionProvider),
  );
});

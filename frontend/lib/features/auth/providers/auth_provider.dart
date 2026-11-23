import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exceptions.dart';
import '../../../core/storage/secure_storage.dart';

// ── Auth State ───────────────────────────────────────────────────────────────

sealed class AuthState {
  const AuthState();
}

class AuthUnauthenticated extends AuthState {
  const AuthUnauthenticated();
}

class AuthAuthenticating extends AuthState {
  const AuthAuthenticating();
}

class AuthAuthenticated extends AuthState {
  final Map<String, dynamic> user;
  final String token;

  const AuthAuthenticated({required this.user, required this.token});
}

class AuthError extends AuthState {
  final String message;

  const AuthError(this.message);
}

// ── Provider ─────────────────────────────────────────────────────────────────

final authProvider = StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier(ref.watch(apiClientProvider));
});

/// Changes only when the authenticated session changes, not on profile edits.
final authSessionTokenProvider = Provider<String?>((ref) {
  return ref.watch(authProvider.select(
    (state) => state is AuthAuthenticated ? state.token : null,
  ));
});

class AuthNotifier extends StateNotifier<AuthState> {
  final ApiClient _apiClient;
  late final Future<void> _initialization;

  AuthNotifier(this._apiClient) : super(const AuthAuthenticating()) {
    _initialization = _initialize();
  }

  Future<void> _initialize() async {
    final token = await SecureStorage.getToken();
    if (!mounted) return;
    if (token != null && token.isNotEmpty) {
      try {
        state = const AuthAuthenticating();
        final user = await _apiClient.get('/auth/me');
        if (!mounted) return;
        state = AuthAuthenticated(user: user, token: token);
      } catch (e) {
        // If validation fails (e.g. 401 expired), clear the token
        await SecureStorage.deleteToken();
        if (!mounted) return;
        state = const AuthUnauthenticated();
      }
    } else if (state is AuthAuthenticating) {
      state = const AuthUnauthenticated();
    }
  }

  Future<void> login(String email, String password) async {
    await _initialization;
    try {
      state = const AuthAuthenticating();
      final response = await _apiClient.post(
        '/auth/login',
        data: {'email': email, 'password': password},
      );

      final token = response['access_token'] as String;
      final user = response['user'] as Map<String, dynamic>;

      await SecureStorage.saveToken(token);
      state = AuthAuthenticated(user: user, token: token);
    } catch (e) {
      if (e is ApiException) {
        state = AuthError(e.message);
      } else {
        state = const AuthError('An unexpected error occurred.');
      }
    }
  }

  Future<void> register(String email, String password, String name) async {
    await _initialization;
    try {
      state = const AuthAuthenticating();
      await _apiClient.post(
        '/auth/register',
        data: {'email': email, 'password': password, 'name': name},
      );
      // The registration endpoint returns a user, so obtain the session token
      // with the same credentials before routing into the app.
      await login(email, password);
    } catch (e) {
      if (e is ApiException) {
        state = AuthError(e.message);
      } else {
        state = const AuthError('An unexpected error occurred.');
      }
    }
  }

  Future<void> updateProfile({
    required String name,
    required String email,
    required String currentPassword,
  }) async {
    final session = state;
    if (session is! AuthAuthenticated) return;
    final user = await _apiClient.patch('/auth/me', data: {
      'name': name,
      if (email != session.user['email']) 'email': email,
      if (currentPassword.isNotEmpty) 'current_password': currentPassword,
    });
    if (mounted && identical(state, session)) {
      state = AuthAuthenticated(user: user, token: session.token);
    }
  }

  Future<void> deleteAccount(String password) async {
    final session = state;
    if (session is! AuthAuthenticated) return;
    await _apiClient.delete('/auth/me', data: {'current_password': password});
    if (mounted && identical(state, session)) await logout();
  }

  Future<void> logout() async {
    await SecureStorage.deleteToken();
    state = const AuthUnauthenticated();
  }
}

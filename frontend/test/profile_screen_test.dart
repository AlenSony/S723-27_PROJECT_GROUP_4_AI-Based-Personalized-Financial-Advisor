import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/profile/providers/profile_provider.dart';
import 'package:frontend/features/profile/screens/profile_screen.dart';

class SignedInAuth extends AuthNotifier {
  SignedInAuth() : super(ApiClient.instance) {
    state = const AuthAuthenticated(
        user: {'name': 'Test User', 'email': 'test@example.com'},
        token: 'test');
  }
}

void main() {
  testWidgets(
      'summary error remains visible with upload history and can be retried',
      (tester) async {
    FlutterSecureStorage.setMockInitialValues({});
    var summaryRequests = 0;
    final profile = ProfileNotifier((path) async {
      if (path.startsWith('/statements/history')) {
        return {
          'items': [
            {
              'job_id': 'upload',
              'filename': 'statement.csv',
              'status': 'done',
              'created_at': '2026-04-30T00:00:00Z'
            },
          ]
        };
      }
      summaryRequests++;
      throw StateError('Summary unavailable');
    });
    await profile.refresh();

    await tester.pumpWidget(ProviderScope(
      overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        profileProvider.overrideWith((ref) => profile),
      ],
      child: const MaterialApp(home: ProfileScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.textContaining('Summary unavailable'), findsOneWidget);
    expect(profile.state.history, hasLength(1));
    expect(find.text('No financial summary yet'), findsNothing);
    await tester.ensureVisible(find.text('Retry summary'));
    await tester.tap(find.text('Retry summary'));
    await tester.pumpAndSettle();
    expect(summaryRequests, 2);
    expect(find.textContaining('Summary unavailable'), findsOneWidget);
  });
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../auth/providers/auth_provider.dart';
import '../../recommendations/providers/recommendations_provider.dart';
import '../../recommendations/widgets/recommendations_list.dart';
import '../providers/profile_provider.dart';
import '../widgets/cumulative_analysis_view.dart';
import '../widgets/upload_history_list.dart';

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authProvider);
    final profileState = ref.watch(profileProvider);
    final profileNotifier = ref.read(profileProvider.notifier);
    
    // AuthGuard check (in case router guard misses something, though router should handle this)
    if (authState is! AuthAuthenticated) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    // Trigger initial load once authenticated and data hasn't been fetched yet
    if (!profileState.isLoading && profileState.history.isEmpty && profileState.errorMessage == null) {
      Future.microtask(() => profileNotifier.refresh());
    }

    final user = authState.user;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('My Profile'),
        actions: [
          IconButton(
            icon: const Icon(Icons.logout),
            tooltip: 'Log out',
            onPressed: () {
              ref.invalidate(profileProvider); // Clear cached profile data
              ref.read(authProvider.notifier).logout();
            },
          ),
        ],
      ),
      // Chat entry point — FloatingActionButton (first FAB in the app;
      // the app has no bottom navigation, so FAB is the natural additive
      // entry point per Option D).
      floatingActionButton: FloatingActionButton(
        onPressed: () => context.pushNamed('chat'),
        tooltip: 'Chat with advisor',
        child: const Icon(Icons.chat_rounded),
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          await profileNotifier.refresh();
          ref.invalidate(recommendationsProvider);
        },
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // User Header
              Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 32,
                      backgroundColor: colorScheme.primaryContainer,
                      foregroundColor: colorScheme.onPrimaryContainer,
                      child: Text(
                        (user['name'] as String?)?.substring(0, 1).toUpperCase() ?? 'U',
                        style: textTheme.headlineSmall,
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            user['name'] as String? ?? 'User',
                            style: textTheme.titleLarge,
                          ),
                          Text(
                            user['email'] as String? ?? '',
                            style: textTheme.bodyMedium?.copyWith(
                              color: colorScheme.onSurfaceVariant,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              
              const Divider(),
              
              // Upload Statement CTA
              Padding(
                padding: const EdgeInsets.all(16),
                child: ElevatedButton.icon(
                  onPressed: () {
                    // Navigate to the existing statement upload feature
                    context.pushNamed('statementUpload').then((_) {
                      // Refresh profile data when returning from upload screen
                      // in case a new statement was processed.
                      profileNotifier.refresh();
                      // Also refresh recommendations — same trigger pattern as
                      // upload_history_list and cumulative_analysis_view.
                      ref.invalidate(recommendationsProvider);
                    });
                  },
                  icon: const Icon(Icons.upload_file),
                  label: const Text('Upload a new statement'),
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                  ),
                ),
              ),
              
              // Cumulative Analysis
              if (profileState.isAggregating)
                Padding(
                  padding: const EdgeInsets.all(32),
                  child: Column(
                    children: [
                      const CircularProgressIndicator(),
                      const SizedBox(height: 16),
                      Text(
                        'Updating your overall financial picture...',
                        style: textTheme.bodyMedium?.copyWith(color: colorScheme.onSurfaceVariant),
                      ),
                    ],
                  ),
                )
              else if (profileState.cumulativeMonthly.isNotEmpty)
                CumulativeAnalysisView(
                  cumulativeMonthly: profileState.cumulativeMonthly,
                  overlappingMonthsCount: profileState.overlappingMonthsCount,
                )
              else if (!profileState.isLoading && profileState.history.isEmpty)
                Padding(
                  padding: const EdgeInsets.all(32),
                  child: Center(
                    child: Text(
                      'No financial summary available yet.\nUpload and process a statement to see your insights.',
                      style: textTheme.bodyLarge?.copyWith(color: colorScheme.onSurfaceVariant),
                      textAlign: TextAlign.center,
                    ),
                  ),
                ),

              // Upload History
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 24, 16, 8),
                child: Text(
                  'Upload History',
                  style: textTheme.titleMedium,
                ),
              ),
              
              if (profileState.isLoading && profileState.history.isEmpty)
                const Center(
                  child: Padding(
                    padding: EdgeInsets.all(32),
                    child: CircularProgressIndicator(),
                  ),
                )
              else if (profileState.errorMessage != null && profileState.history.isEmpty)
                Center(
                  child: Padding(
                    padding: const EdgeInsets.all(32),
                    child: Text(
                      profileState.errorMessage!,
                      style: TextStyle(color: colorScheme.error),
                      textAlign: TextAlign.center,
                    ),
                  ),
                )
              else
                UploadHistoryList(history: profileState.history),

              // Recommendations — positioned after upload history
              const RecommendationsList(),
                
              const SizedBox(height: 32),
            ],
          ),
        ),
      ),
    );
  }
}

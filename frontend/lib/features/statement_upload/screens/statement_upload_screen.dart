/// Statement Upload screen — top-level page for the statement_upload feature.
///
/// Renders the correct child widget depending on the current
/// [StatementUploadState]:
///
///   Idle / FileSelected → DropZone (with explanation copy)
///   Uploading           → ProcessingIndicator
///   Processing          → ProcessingIndicator
///   Success             → CategoryBreakdownView
///   Failure             → Inline error card with "Try again" CTA
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../providers/statement_upload_provider.dart';
import '../widgets/category_breakdown_view.dart';
import '../widgets/drop_zone.dart';
import '../widgets/processing_indicator.dart';

class StatementUploadScreen extends ConsumerWidget {
  const StatementUploadScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(statementUploadProvider);
    final notifier = ref.read(statementUploadProvider.notifier);

    return PopScope(
      // Reset state (and cancel any polling timer) when the user navigates away.
      onPopInvokedWithResult: (didPop, _) {
        if (didPop) notifier.reset();
      },
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Statement Upload'),
          // Don't show a leading back arrow for Success state — the
          // "Upload another" button is the primary escape hatch.
        ),
        body: AnimatedSwitcher(
          duration: const Duration(milliseconds: 350),
          transitionBuilder: (child, animation) => FadeTransition(
            opacity: animation,
            child: child,
          ),
          child: switch (state) {
            // ── Idle / FileSelected ──────────────────────────────────────
            Idle() || FileSelected() => _IdleBody(key: const ValueKey('idle')),

            // ── In flight ────────────────────────────────────────────────
            Uploading() || Processing() => const ProcessingIndicator(
                key: ValueKey('processing'),
              ),

            // ── Done ─────────────────────────────────────────────────────
            Success(:final result) => CategoryBreakdownView(
                key: const ValueKey('success'),
                result: result,
                onUploadAnother: () {
                  // Pop back to the profile screen instead of resetting to idle locally
                  if (context.canPop()) {
                    context.pop();
                  } else {
                    notifier.reset();
                  }
                },
              ),

            // ── Error ─────────────────────────────────────────────────────
            Failure(:final message) => _FailureBody(
                key: const ValueKey('failure'),
                message: message,
                onRetry: notifier.reset,
              ),
          },
        ),
      ),
    );
  }
}

// ── Idle body (wraps DropZone + explanation copy) ─────────────────────────────

class _IdleBody extends StatelessWidget {
  const _IdleBody({super.key});

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const SizedBox(height: 16),

          Text(
            'Understand your spending',
            style: textTheme.headlineMedium,
          ),
          const SizedBox(height: 8),
          Text(
            "We'll scan your statement and show you exactly where your money is going — broken down by category.",
            style: textTheme.bodyMedium,
          ),

          const SizedBox(height: 32),

          const DropZone(),

          const SizedBox(height: 24),

          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(
                Icons.lock_outline_rounded,
                size: 14,
                color: Theme.of(context).colorScheme.outline,
              ),
              const SizedBox(width: 6),
              Text(
                'Your file is processed securely and never stored.',
                style: textTheme.bodySmall,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

// ── Failure body ──────────────────────────────────────────────────────────────

class _FailureBody extends StatelessWidget {
  const _FailureBody({
    super.key,
    required this.message,
    required this.onRetry,
  });

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 72,
              height: 72,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: colorScheme.error.withValues(alpha: 0.1),
              ),
              child: Icon(
                Icons.error_outline_rounded,
                size: 36,
                color: colorScheme.error,
              ),
            ),

            const SizedBox(height: 24),

            Text(
              'Something went wrong',
              style: textTheme.titleLarge,
              textAlign: TextAlign.center,
            ),

            const SizedBox(height: 12),

            Text(
              message,
              style: textTheme.bodyMedium,
              textAlign: TextAlign.center,
            ),

            const SizedBox(height: 32),

            ElevatedButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh_rounded),
              label: const Text('Try again'),
            ),
          ],
        ),
      ),
    );
  }
}

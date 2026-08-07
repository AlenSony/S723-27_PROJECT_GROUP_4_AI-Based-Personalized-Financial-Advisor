// Main dashboard screen showing a summary of finances.
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Financial Advisor'),
        actions: [
          Tooltip(
            message: 'Upload statement',
            child: IconButton(
              icon: const Icon(Icons.upload_file_rounded),
              onPressed: () => context.push('/statement-upload'),
            ),
          ),
        ],
      ),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              Icons.account_balance_wallet_rounded,
              size: 72,
              color: colorScheme.primary.withValues(alpha: 0.3),
            ),
            const SizedBox(height: 24),
            Text(
              'Your dashboard',
              style: textTheme.headlineMedium,
            ),
            const SizedBox(height: 8),
            Text(
              'Upload a bank statement to see your spending breakdown.',
              style: textTheme.bodyMedium,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 32),
            FilledButton.icon(
              onPressed: () => context.push('/statement-upload'),
              icon: const Icon(Icons.upload_file_rounded),
              label: const Text('Upload statement'),
            ),
          ],
        ),
      ),
    );
  }
}

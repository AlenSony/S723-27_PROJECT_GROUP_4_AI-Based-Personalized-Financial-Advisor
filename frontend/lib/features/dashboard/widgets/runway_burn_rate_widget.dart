import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/dashboard_provider.dart';

class RunwayBurnRateWidget extends ConsumerWidget {
  const RunwayBurnRateWidget({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final runwayAsync = ref.watch(runwayDataProvider);

    return Card(
      elevation: 2,
      margin: const EdgeInsets.all(16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Runway & Burn Rate',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 200,
              child: runwayAsync.when(
                data: (data) {
                  if (data.cashReserves == null) {
                    return Center(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(Icons.account_balance_wallet, size: 48, color: Colors.grey),
                          const SizedBox(height: 16),
                          const Text('No balance data available.'),
                          TextButton(
                            onPressed: () {
                              // TODO: navigate to profile / statement upload
                            },
                            child: const Text('Upload a statement or enter a balance'),
                          ),
                        ],
                      ),
                    );
                  }

                  final isGrowing = data.monthlyBurnRate <= 0;

                  return Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _StatRow(
                        label: 'Cash Reserves',
                        value: '\$${data.cashReserves!.toStringAsFixed(0)}',
                        icon: Icons.account_balance_wallet,
                        color: Colors.blue,
                      ),
                      const SizedBox(height: 16),
                      if (isGrowing)
                        _StatRow(
                          label: 'Net Cash Flow',
                          value: '+\$${data.monthlyBurnRate.abs().toStringAsFixed(0)} / mo',
                          icon: Icons.trending_up,
                          color: Colors.green,
                        )
                      else
                        _StatRow(
                          label: 'Monthly Burn Rate',
                          value: '\$${data.monthlyBurnRate.toStringAsFixed(0)}',
                          icon: Icons.local_fire_department,
                          color: Colors.red,
                        ),
                      const SizedBox(height: 24),
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: isGrowing ? Colors.green.shade50 : Colors.orange.shade50,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(
                            color: isGrowing ? Colors.green : Colors.orange,
                          ),
                        ),
                        child: Text(
                          isGrowing
                              ? 'Your burn rate is stable or growing!'
                              : 'You have ~${data.runwayMonths} months of runway at your current burn rate.',
                          style: TextStyle(
                            color: isGrowing ? Colors.green.shade800 : Colors.orange.shade800,
                            fontWeight: FontWeight.bold,
                          ),
                          textAlign: TextAlign.center,
                        ),
                      )
                    ],
                  );
                },
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (e, st) => Center(child: Text('Error: $e')),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _StatRow extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;
  final Color color;

  const _StatRow({
    required this.label,
    required this.value,
    required this.icon,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(icon, color: color, size: 28),
        const SizedBox(width: 12),
        Expanded(
          child: Text(label, style: const TextStyle(fontSize: 16)),
        ),
        Text(
          value,
          style: const TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.bold,
          ),
        ),
      ],
    );
  }
}

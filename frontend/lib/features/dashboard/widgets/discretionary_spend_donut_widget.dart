import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:fl_chart/fl_chart.dart';
import '../providers/dashboard_provider.dart';

class DiscretionarySpendDonutWidget extends ConsumerWidget {
  const DiscretionarySpendDonutWidget({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final breakdownAsync = ref.watch(spendTypeBreakdownProvider);

    return Card(
      elevation: 2,
      margin: const EdgeInsets.all(16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Discretionary Spend',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 200,
              child: breakdownAsync.when(
                data: (data) {
                  if (data.total == 0) {
                    return const Center(child: Text('No spending this month.'));
                  }
                  
                  final discPct = (data.discretionary / data.total * 100).toStringAsFixed(1);
                  final nonDiscPct = (data.nonDiscretionary / data.total * 100).toStringAsFixed(1);
                  
                  return Row(
                    children: [
                      Expanded(
                        child: Stack(
                          alignment: Alignment.center,
                          children: [
                            PieChart(
                              PieChartData(
                                sectionsSpace: 2,
                                centerSpaceRadius: 40,
                                sections: [
                                  PieChartSectionData(
                                    color: Colors.orange,
                                    value: data.discretionary,
                                    title: '$discPct%',
                                    radius: 30,
                                    titleStyle: const TextStyle(fontSize: 10, color: Colors.white),
                                  ),
                                  PieChartSectionData(
                                    color: Colors.green,
                                    value: data.nonDiscretionary,
                                    title: '$nonDiscPct%',
                                    radius: 30,
                                    titleStyle: const TextStyle(fontSize: 10, color: Colors.white),
                                  ),
                                ],
                              ),
                            ),
                            Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Text('Total', style: TextStyle(fontSize: 10)),
                                Text('\$${data.total.toStringAsFixed(0)}', style: const TextStyle(fontWeight: FontWeight.bold)),
                              ],
                            ),
                          ],
                        ),
                      ),
                      Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          _LegendItem(color: Colors.orange, text: 'Discretionary', amount: data.discretionary),
                          const SizedBox(height: 8),
                          _LegendItem(color: Colors.green, text: 'Non-Discretionary', amount: data.nonDiscretionary),
                        ],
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

class _LegendItem extends StatelessWidget {
  final Color color;
  final String text;
  final double amount;

  const _LegendItem({required this.color, required this.text, required this.amount});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Container(width: 12, height: 12, color: color),
        const SizedBox(width: 8),
        Text('$text: \$${amount.toStringAsFixed(0)}', style: const TextStyle(fontSize: 12)),
      ],
    );
  }
}

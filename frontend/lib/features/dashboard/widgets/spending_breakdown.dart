import 'package:flutter/material.dart';
import '../../../core/utils/currency_formatter.dart';

class SpendingBreakdown extends StatelessWidget {
  const SpendingBreakdown(
      {super.key, required this.categories, required this.total});
  final Map<String, double> categories;
  final double total;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final entries = categories.entries
        .where((e) => e.value.isFinite && e.value > 0)
        .toList()
      ..sort((a, b) {
        final order = b.value.compareTo(a.value);
        return order == 0 ? a.key.compareTo(b.key) : order;
      });
    final categorized = entries.fold(0.0, (sum, e) => sum + e.value);
    final denominator =
        total.isFinite && total > categorized ? total : categorized;
    if (denominator <= 0) {
      return const Text('No spending categories to show yet.');
    }
    if (denominator - categorized > 0.01) {
      entries
          .add(MapEntry('Uncategorized spending', denominator - categorized));
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (categorized > total && total > 0)
        const Text(
            'Category totals exceed reported spending. Shares use the categorized total.'),
      for (var i = 0; i < entries.length; i++)
        Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Wrap(
                      alignment: WrapAlignment.spaceBetween,
                      spacing: 12,
                      runSpacing: 4,
                      children: [
                        Text(entries[i].key, style: theme.textTheme.titleSmall),
                        Text(CurrencyFormatter.formatRupees(entries[i].value),
                            style: theme.textTheme.titleSmall),
                      ]),
                  const SizedBox(height: 8),
                  Row(children: [
                    Expanded(
                        child: ClipRRect(
                            borderRadius: BorderRadius.circular(8),
                            child: LinearProgressIndicator(
                              semanticsLabel: entries[i].key,
                              value: entries[i].value / denominator,
                              minHeight: 8,
                              backgroundColor: theme.colorScheme.primary
                                  .withValues(alpha: 0.08),
                              color: theme.colorScheme.primary
                                  .withValues(alpha: i.isEven ? 0.85 : 0.55),
                            ))),
                    const SizedBox(width: 12),
                    SizedBox(
                        width: 54 *
                            MediaQuery.textScalerOf(context).scale(12) /
                            12,
                        child: Text(
                            '${(entries[i].value / denominator * 100).toStringAsFixed(1)}%',
                            textAlign: TextAlign.end,
                            style: theme.textTheme.bodySmall)),
                  ]),
                ])),
    ]);
  }
}

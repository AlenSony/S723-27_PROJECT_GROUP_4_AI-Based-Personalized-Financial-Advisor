import 'package:flutter/material.dart';

class CashFlowOverview extends StatelessWidget {
  const CashFlowOverview({
    super.key,
    required this.caption,
    required this.label,
    required this.value,
    required this.metrics,
  });

  final String caption;
  final String label;
  final String value;
  final List<({String label, String value})> metrics;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    const ink = Color(0xFFF3F8F3);
    const muted = Color(0xFFC4D7CA);
    return DecoratedBox(
      decoration: BoxDecoration(
        color: const Color(0xFF182923),
        borderRadius: BorderRadius.circular(24),
      ),
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(caption, style: text.bodySmall?.copyWith(color: muted)),
            const SizedBox(height: 16),
            Text(label, style: text.bodyMedium?.copyWith(color: muted)),
            const SizedBox(height: 4),
            Text(value,
                style: text.headlineMedium?.copyWith(
                    color: ink,
                    fontWeight: FontWeight.w700,
                    fontFeatures: const [FontFeature.tabularFigures()])),
            const SizedBox(height: 18),
            const Divider(color: Color(0xFF4B6356)),
            const SizedBox(height: 10),
            Wrap(
              spacing: 36,
              runSpacing: 16,
              children: [
                for (final metric in metrics)
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(metric.label,
                          style: text.bodySmall?.copyWith(color: muted)),
                      const SizedBox(height: 4),
                      Text(metric.value,
                          style: text.titleMedium?.copyWith(
                            color: ink,
                            fontFeatures: const [FontFeature.tabularFigures()],
                          )),
                    ],
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

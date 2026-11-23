import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../../core/theme/category_colors.dart';
import '../../../core/utils/currency_format.dart';
import '../../dashboard/widgets/dashboard_panel.dart';

/// A dimensional doughnut with exact values available independently of color.
/// Amounts come from the monthly report, not from raw debit transactions (which
/// can also include transfers and investments).
class MonthlyExpenseChart extends StatelessWidget {
  const MonthlyExpenseChart({
    super.key,
    required this.expenses,
    required this.total,
    this.onCategorySelected,
  });

  final Map<String, double> expenses;
  final double? total;
  final ValueChanged<String>? onCategorySelected;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final entries = expenses.entries
        .where((entry) => entry.value.isFinite && entry.value > 0)
        .toList()
      ..sort((a, b) => b.value.compareTo(a.value));
    final sum = entries.fold(0.0, (sum, entry) => sum + entry.value);
    final complete = total != null && (sum - total!).abs() < 0.01;
    return DashboardPanel(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Wrap(
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 16,
            runSpacing: 8,
            children: [
              Text('Monthly expenses', style: theme.textTheme.titleLarge),
              Text(total == null ? 'Unavailable' : formatINR(total!),
                  style: theme.textTheme.headlineSmall
                      ?.copyWith(fontWeight: FontWeight.w700)),
            ],
          ),
          const SizedBox(height: 4),
          Text('Where your money went',
              style: theme.textTheme.bodyMedium
                  ?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
          if (entries.isEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 32),
              child: Column(children: [
                Icon(Icons.donut_large_rounded,
                    size: 48, color: theme.colorScheme.outline),
                const SizedBox(height: 12),
                Text(
                    total == 0
                        ? 'No expenses recorded this month.'
                        : 'Expense breakdown is unavailable for this month.',
                    textAlign: TextAlign.center),
              ]),
            )
          else ...[
            const SizedBox(height: 16),
            LayoutBuilder(builder: (context, constraints) {
              final chart = Semantics(
                image: true,
                label: 'Monthly expense doughnut chart. '
                    '${entries.length} categories. Exact amounts listed below.',
                child: SizedBox(
                  height: 220,
                  child: CustomPaint(
                    key: const ValueKey('monthly-expense-doughnut'),
                    painter: _ExpenseDoughnutPainter(entries),
                    child: const SizedBox.expand(),
                  ),
                ),
              );
              final legend = Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final entry in entries)
                    Semantics(
                      label: '${entry.key}, ${formatINR(entry.value)}, '
                          '${(entry.value / sum * 100).toStringAsFixed(1)} percent',
                      child: TextButton(
                        onPressed: onCategorySelected == null
                            ? null
                            : () => onCategorySelected!(entry.key),
                        style: TextButton.styleFrom(
                          foregroundColor: theme.colorScheme.onSurface,
                          disabledForegroundColor: theme.colorScheme.onSurface,
                          padding: const EdgeInsets.symmetric(
                              horizontal: 8, vertical: 10),
                          alignment: Alignment.centerLeft,
                        ),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Padding(
                              padding: const EdgeInsets.only(top: 5),
                              child: DecoratedBox(
                                decoration: BoxDecoration(
                                  color: CategoryColors.forCategory(entry.key),
                                  shape: BoxShape.circle,
                                ),
                                child: const SizedBox(width: 9, height: 9),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                                child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(entry.key,
                                    style: theme.textTheme.bodyMedium),
                                const SizedBox(height: 2),
                                Text(formatINR(entry.value),
                                    style: theme.textTheme.titleSmall?.copyWith(
                                        fontWeight: FontWeight.w700)),
                              ],
                            )),
                            const SizedBox(width: 8),
                            Text(
                                '${(entry.value / sum * 100).toStringAsFixed(1)}%',
                                style: theme.textTheme.bodySmall),
                          ],
                        ),
                      ),
                    ),
                ],
              );
              if (constraints.maxWidth < 520) {
                return Column(children: [chart, legend]);
              }
              return Row(
                children: [
                  Expanded(child: legend),
                  const SizedBox(width: 24),
                  Expanded(child: chart),
                ],
              );
            }),
            if (!complete) ...[
              const SizedBox(height: 12),
              Text(
                  'Chart shows available category totals. Percentages are of '
                  'the ${formatINR(sum)} breakdown.',
                  style: theme.textTheme.bodySmall),
            ],
          ],
        ],
      ),
    );
  }
}

class _ExpenseDoughnutPainter extends CustomPainter {
  _ExpenseDoughnutPainter(this.entries);
  final List<MapEntry<String, double>> entries;

  @override
  void paint(Canvas canvas, Size size) {
    final radius = math.min(size.width / 2 - 14, 150.0);
    final center = Offset(size.width / 2, size.height / 2 - 12);
    final total = entries.fold(0.0, (sum, entry) => sum + entry.value);
    // Equal depth keeps slice size proportional to its amount. Perspective and
    // lighting echo the reference without encoding a second, misleading value.
    const depth = 22;
    const squash = 0.68;
    final rect = Rect.fromCircle(center: Offset.zero, radius: radius);
    Path slice(double start, double sweep) {
      final inner = Rect.fromCircle(center: Offset.zero, radius: radius * 0.56);
      return Path()
        ..arcTo(rect, start, sweep, true)
        ..arcTo(inner, start + sweep, -sweep, false)
        ..close();
    }

    for (var layer = depth; layer >= 0; layer--) {
      var start = -math.pi / 2;
      canvas.save();
      canvas.translate(center.dx, center.dy + layer);
      canvas.scale(1, squash);
      for (final entry in entries) {
        final sweep = entry.value / total * math.pi * 2;
        final gap = entries.length == 1 ? 0.0 : math.min(0.024, sweep * 0.08);
        final color = CategoryColors.forCategory(entry.key);
        final hsl = HSLColor.fromColor(color);
        final shade =
            hsl.withLightness((hsl.lightness * 0.66).clamp(0.0, 1.0)).toColor();
        final paint = Paint()..color = shade;
        if (layer == 0) {
          paint.shader = LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              Color.lerp(color, const Color(0xFFFDFCFF), 0.4)!,
              color,
              Color.lerp(color, shade, 0.25)!
            ],
          ).createShader(rect);
        }
        canvas.drawPath(slice(start + gap / 2, sweep - gap), paint);
        start += sweep;
      }
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(covariant _ExpenseDoughnutPainter oldDelegate) =>
      entries.length != oldDelegate.entries.length ||
      Iterable<int>.generate(entries.length).any((i) =>
          entries[i].key != oldDelegate.entries[i].key ||
          entries[i].value != oldDelegate.entries[i].value);
}

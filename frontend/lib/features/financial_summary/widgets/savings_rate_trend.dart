/// Line chart showing savings rate trend across months.
///
/// - Gaps (not zeros) for months where savings_rate is null.
/// - Partial months de-emphasized with reduced opacity dots.
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/theme/category_colors.dart';
import '../../statement_upload/providers/statement_upload_provider.dart';

class SavingsRateTrend extends StatelessWidget {
  const SavingsRateTrend({super.key, required this.months});

  final List<MonthlySummary> months;

  @override
  Widget build(BuildContext context) {
    if (months.isEmpty) {
      return const SizedBox.shrink();
    }

    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    // Determine max Y for the chart.
    double maxRate = 0;
    for (final m in months) {
      if (m.savingsRate != null && m.savingsRate! > maxRate) {
        maxRate = m.savingsRate!;
      }
    }
    maxRate = (maxRate * 1.3).ceilToDouble().clamp(10, 200);

    // Build line spots, splitting into segments at null gaps.
    final lineSegments = _buildLineSegments();

    // Build scatter dots for individual data points (to show partial-month styling).
    final scatterSpots = <ScatterSpot>[];
    for (int i = 0; i < months.length; i++) {
      final m = months[i];
      if (m.savingsRate != null) {
        scatterSpots.add(ScatterSpot(
          i.toDouble(),
          m.savingsRate!,
        ));
      }
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Text(
            'Savings Rate Trend',
            style: textTheme.titleLarge,
          ),
        ),
        const SizedBox(height: 4),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Text(
            'Percentage of income saved each month',
            style: textTheme.bodySmall,
          ),
        ),
        const SizedBox(height: 16),
        SizedBox(
          height: 200,
          child: Padding(
            padding: const EdgeInsets.only(right: 20),
            child: LineChart(
              LineChartData(
                minY: 0,
                maxY: maxRate,
                lineTouchData: LineTouchData(
                  enabled: true,
                  touchTooltipData: LineTouchTooltipData(
                    getTooltipColor: (_) =>
                        colorScheme.surfaceContainerHighest,
                    tooltipRoundedRadius: 8,
                    getTooltipItems: (touchedSpots) {
                      return touchedSpots.map((spot) {
                        final idx = spot.x.toInt();
                        if (idx < 0 || idx >= months.length) return null;
                        final m = months[idx];
                        final label = _shortMonth(m.month);
                        final partialTag = m.isPartialMonth ? ' (partial)' : '';
                        return LineTooltipItem(
                          '$label$partialTag\n${spot.y.toStringAsFixed(1)}%',
                          TextStyle(
                            color: colorScheme.onSurface,
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                          ),
                        );
                      }).toList();
                    },
                  ),
                ),
                titlesData: FlTitlesData(
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 24,
                      interval: 1,
                      getTitlesWidget: (value, meta) {
                        final idx = value.toInt();
                        if (idx < 0 || idx >= months.length) {
                          return const SizedBox.shrink();
                        }
                        final m = months[idx];
                        return Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text(
                            _shortMonth(m.month),
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.w500,
                              color: m.isPartialMonth
                                  ? colorScheme.onSurface.withValues(alpha: 0.35)
                                  : colorScheme.onSurface.withValues(alpha: 0.65),
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 36,
                      interval: maxRate > 50 ? 25 : (maxRate > 20 ? 10 : 5),
                      getTitlesWidget: (value, meta) {
                        return Text(
                          '${value.toInt()}%',
                          style: TextStyle(
                            fontSize: 10,
                            color:
                                colorScheme.onSurface.withValues(alpha: 0.5),
                          ),
                        );
                      },
                    ),
                  ),
                  topTitles:
                      const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                  rightTitles:
                      const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                ),
                gridData: FlGridData(
                  show: true,
                  drawVerticalLine: false,
                  horizontalInterval: maxRate > 50 ? 25 : (maxRate > 20 ? 10 : 5),
                  getDrawingHorizontalLine: (value) => FlLine(
                    color: colorScheme.outlineVariant.withValues(alpha: 0.3),
                    strokeWidth: 1,
                  ),
                ),
                borderData: FlBorderData(show: false),
                lineBarsData: lineSegments,
                extraLinesData: ExtraLinesData(
                  horizontalLines: [
                    // Reference line at 20% (common savings guideline).
                    HorizontalLine(
                      y: 20,
                      color: AppColors.income.withValues(alpha: 0.25),
                      strokeWidth: 1,
                      dashArray: [6, 4],
                      label: HorizontalLineLabel(
                        show: true,
                        alignment: Alignment.topRight,
                        padding: const EdgeInsets.only(right: 4, bottom: 2),
                        style: TextStyle(
                          fontSize: 9,
                          color: AppColors.income.withValues(alpha: 0.6),
                        ),
                        labelResolver: (_) => '20% goal',
                      ),
                    ),
                  ],
                ),
              ),
              duration: const Duration(milliseconds: 300),
            ),
          ),
        ),

        // Insufficient data markers
        if (months.any((m) => m.savingsRate == null))
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 0),
            child: Row(
              children: [
                Container(
                  width: 12,
                  height: 2,
                  decoration: BoxDecoration(
                    color: colorScheme.outline.withValues(alpha: 0.4),
                    borderRadius: BorderRadius.circular(1),
                  ),
                ),
                const SizedBox(width: 6),
                Text(
                  'Gaps indicate months with insufficient income data to calculate a rate',
                  style: textTheme.bodySmall?.copyWith(
                    fontSize: 10,
                    fontStyle: FontStyle.italic,
                  ),
                ),
              ],
            ),
          ),
      ],
    );
  }

  /// Build separate LineChartBarData segments, one for each contiguous run
  /// of non-null savings_rate values. This creates visible gaps in the line
  /// where data is unavailable.
  List<LineChartBarData> _buildLineSegments() {
    final segments = <LineChartBarData>[];
    List<FlSpot> currentRun = [];

    final savingsColor = CategoryColors.forBucket('Savings');

    for (int i = 0; i < months.length; i++) {
      final m = months[i];
      if (m.savingsRate != null) {
        currentRun.add(FlSpot(i.toDouble(), m.savingsRate!));
      } else {
        if (currentRun.isNotEmpty) {
          segments.add(_makeSegment(currentRun, savingsColor));
          currentRun = [];
        }
      }
    }
    if (currentRun.isNotEmpty) {
      segments.add(_makeSegment(currentRun, savingsColor));
    }

    return segments;
  }

  LineChartBarData _makeSegment(List<FlSpot> spots, Color color) {
    return LineChartBarData(
      spots: spots,
      isCurved: true,
      curveSmoothness: 0.25,
      color: color,
      barWidth: 2.5,
      isStrokeCapRound: true,
      dotData: FlDotData(
        show: true,
        getDotPainter: (spot, percent, barData, index) {
          final monthIdx = spot.x.toInt();
          final isPartial =
              monthIdx >= 0 && monthIdx < months.length && months[monthIdx].isPartialMonth;
          return FlDotCirclePainter(
            radius: isPartial ? 3 : 4,
            color: isPartial ? color.withValues(alpha: 0.4) : color,
            strokeWidth: isPartial ? 1 : 2,
            strokeColor: Colors.white,
          );
        },
      ),
      belowBarData: BarAreaData(
        show: true,
        color: color.withValues(alpha: 0.08),
      ),
    );
  }

  String _shortMonth(String yyyymm) {
    try {
      final dt = DateTime.parse('$yyyymm-01');
      return DateFormat('MMM').format(dt);
    } catch (_) {
      return yyyymm;
    }
  }
}

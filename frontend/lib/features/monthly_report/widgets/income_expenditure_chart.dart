import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import '../../../core/utils/currency_format.dart';
import '../models/monthly_report_model.dart';

class IncomeExpenditureChart extends StatelessWidget {
  const IncomeExpenditureChart({
    super.key,
    required this.data,
    required this.selectedMonth,
    required this.onMonthSelected,
  });

  final List<MonthlyIncomeExpense> data;
  final String? selectedMonth;
  final ValueChanged<String> onMonthSelected;

  @override
  Widget build(BuildContext context) {
    if (data.isEmpty) return const SizedBox.shrink();

    final colorScheme = Theme.of(context).colorScheme;
    
    // Find max value to scale the chart
    double maxY = 0;
    for (final month in data) {
      if (month.totalIncome > maxY) maxY = month.totalIncome;
      if (month.totalExpenditure > maxY) maxY = month.totalExpenditure;
    }
    // Add 10% padding to top
    maxY = maxY * 1.1;
    if (maxY == 0) maxY = 100; // fallback

    return SizedBox(
      height: 250,
      child: BarChart(
        BarChartData(
          alignment: BarChartAlignment.spaceAround,
          maxY: maxY,
          barTouchData: BarTouchData(
            enabled: true,
            touchTooltipData: BarTouchTooltipData(
              getTooltipColor: (group) => colorScheme.surfaceContainerHighest,
              getTooltipItem: (group, groupIndex, rod, rodIndex) {
                final month = data[group.x];
                final isIncome = rodIndex == 0;
                final value = isIncome ? month.totalIncome : month.totalExpenditure;
                final title = isIncome ? 'Income' : 'Expenditure';
                
                return BarTooltipItem(
                  '$title\n${formatINR(value)}',
                  TextStyle(
                    color: colorScheme.onSurface,
                    fontWeight: FontWeight.bold,
                  ),
                );
              },
            ),
            touchCallback: (FlTouchEvent event, barTouchResponse) {
              if (!event.isInterestedForInteractions ||
                  barTouchResponse == null ||
                  barTouchResponse.spot == null) {
                return;
              }
              final index = barTouchResponse.spot!.touchedBarGroupIndex;
              onMonthSelected(data[index].month);
            },
          ),
          titlesData: FlTitlesData(
            show: true,
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 30, // Increase reserved size to prevent RenderFlex overflow
                getTitlesWidget: (double value, TitleMeta meta) {
                  final index = value.toInt();
                  if (index < 0 || index >= data.length) {
                    return const SizedBox.shrink();
                  }
                  final month = data[index];
                  // YYYY-MM -> MM/YY
                  final parts = month.month.split('-');
                  String label = '';
                  if (parts.length == 2) {
                    label = '${parts[1]}/${parts[0].substring(2)}';
                  } else {
                    label = month.month;
                  }
                  
                  final isSelected = month.month == selectedMonth;
                  
                  Widget text = Text(
                    label,
                    style: TextStyle(
                      color: isSelected ? colorScheme.primary : colorScheme.onSurfaceVariant,
                      fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
                      fontSize: 10,
                    ),
                  );
                  
                  if (month.isPartialMonth) {
                    return Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          text,
                          const SizedBox(height: 2),
                          Container(
                            width: 4,
                            height: 4,
                            decoration: BoxDecoration(
                              color: colorScheme.tertiary,
                              shape: BoxShape.circle,
                            ),
                          )
                        ],
                      ),
                    );
                  }
                  
                  return Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: text,
                  );
                },
              ),
            ),
            leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
          ),
          gridData: FlGridData(
            show: true,
            drawVerticalLine: false,
            horizontalInterval: maxY > 0 ? maxY / 4 : 1,
            getDrawingHorizontalLine: (value) {
              return FlLine(
                color: colorScheme.outlineVariant.withValues(alpha: 0.5),
                strokeWidth: 1,
                dashArray: [4, 4],
              );
            },
          ),
          borderData: FlBorderData(show: false),
          barGroups: data.asMap().entries.map((e) {
            final index = e.key;
            final item = e.value;
            final isSelected = item.month == selectedMonth;
            
            const incomeColor = Color(0xFF27AE60);
            final otherIncomeColor = const Color(0xFF27AE60).withValues(alpha: 0.4);
            const expenseColor = Color(0xFFFF6B6B);
            
            final opacity = item.isPartialMonth ? 0.5 : 1.0;
            
            return BarChartGroupData(
              x: index,
              barRods: [
                // Income Rod (Stacked: salary then other)
                BarChartRodData(
                  toY: item.totalIncome,
                  width: 14,
                  borderRadius: const BorderRadius.only(
                    topLeft: Radius.circular(4),
                    topRight: Radius.circular(4),
                  ),
                  rodStackItems: [
                    BarChartRodStackItem(
                      0, 
                      item.salaryIncome, 
                      incomeColor.withValues(alpha: opacity)
                    ),
                    BarChartRodStackItem(
                      item.salaryIncome, 
                      item.totalIncome, 
                      otherIncomeColor.withValues(alpha: opacity)
                    ),
                  ],
                  borderSide: isSelected
                      ? BorderSide(color: colorScheme.onSurface, width: 1)
                      : const BorderSide(color: Colors.transparent, width: 0),
                ),
                // Expenditure Rod
                BarChartRodData(
                  toY: item.totalExpenditure,
                  color: expenseColor.withValues(alpha: opacity),
                  width: 14,
                  borderRadius: const BorderRadius.only(
                    topLeft: Radius.circular(4),
                    topRight: Radius.circular(4),
                  ),
                  borderSide: isSelected
                      ? BorderSide(color: colorScheme.onSurface, width: 1)
                      : const BorderSide(color: Colors.transparent, width: 0),
                ),
              ],
            );
          }).toList(),
        ),
      ),
    );
  }
}

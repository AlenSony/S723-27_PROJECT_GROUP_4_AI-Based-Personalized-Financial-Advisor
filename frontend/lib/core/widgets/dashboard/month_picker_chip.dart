import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../theme/dashboard_theme_tokens.dart';

class MonthPickerChip extends StatelessWidget {
  final String selectedMonth; // e.g. "2026-11"
  final ValueChanged<String> onMonthChanged;
  final List<String>? availableMonths;

  const MonthPickerChip({
    super.key,
    required this.selectedMonth,
    required this.onMonthChanged,
    this.availableMonths,
  });

  String _formatMonthDisplay(String yyyyMm) {
    try {
      final parts = yyyyMm.split('-');
      if (parts.length == 2) {
        final year = int.parse(parts[0]);
        final month = int.parse(parts[1]);
        final date = DateTime(year, month);
        return DateFormat('MMM yyyy').format(date);
      }
    } catch (_) {}
    return yyyyMm;
  }

  void _showMonthSelectionSheet(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);
    final months = availableMonths ?? _generateRecentMonths();

    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return Container(
          decoration: BoxDecoration(
            color: tokens.surfaceElevated,
            borderRadius: BorderRadius.only(
              topLeft: Radius.circular(tokens.heroSheetRadius),
              topRight: Radius.circular(tokens.heroSheetRadius),
            ),
          ),
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  margin: const EdgeInsets.only(bottom: 16),
                  decoration: BoxDecoration(
                    color: tokens.border,
                    borderRadius: BorderRadius.circular(tokens.pillRadius),
                  ),
                ),
              ),
              Text(
                'Select Statement Month',
                style: tokens.headlineMedium,
              ),
              const SizedBox(height: 16),
              Flexible(
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: months.length,
                  separatorBuilder: (_, __) => const Divider(height: 1),
                  itemBuilder: (context, index) {
                    final m = months[index];
                    final isSelected = m == selectedMonth;
                    return ListTile(
                      contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                      title: Text(
                        _formatMonthDisplay(m),
                        style: tokens.titleSmall.copyWith(
                          color: isSelected ? tokens.ink : tokens.inkSecondary,
                          fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                        ),
                      ),
                      trailing: isSelected
                          ? Container(
                              padding: const EdgeInsets.all(4),
                              decoration: BoxDecoration(
                                color: tokens.accentYellow,
                                shape: BoxShape.circle,
                              ),
                              child: Icon(Icons.check_rounded, size: 16, color: tokens.ink),
                            )
                          : null,
                      onTap: () {
                        Navigator.of(ctx).pop();
                        if (m != selectedMonth) {
                          onMonthChanged(m);
                        }
                      },
                    );
                  },
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  List<String> _generateRecentMonths() {
    final list = <String>[];
    final now = DateTime.now();
    for (int i = 0; i < 12; i++) {
      final d = DateTime(now.year, now.month - i, 1);
      final ym = '${d.year}-${d.month.toString().padLeft(2, '0')}';
      list.add(ym);
    }
    return list;
  }

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);

    return InkWell(
      onTap: () => _showMonthSelectionSheet(context),
      borderRadius: BorderRadius.circular(tokens.pillRadius),
      child: Container(
        constraints: const BoxConstraints(minHeight: 48, minWidth: 120),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: tokens.surfaceElevated,
          borderRadius: BorderRadius.circular(tokens.pillRadius),
          border: Border.all(color: tokens.border, width: 1),
          boxShadow: [
            BoxShadow(
              color: tokens.ink.withValues(alpha: 0.04),
              blurRadius: 4,
              offset: const Offset(0, 1),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.calendar_today_rounded,
              size: 15,
              color: tokens.inkSecondary,
            ),
            const SizedBox(width: 8),
            Text(
              _formatMonthDisplay(selectedMonth),
              style: tokens.labelPill.copyWith(
                color: tokens.ink,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(width: 4),
            Icon(
              Icons.keyboard_arrow_down_rounded,
              size: 18,
              color: tokens.inkSecondary,
            ),
          ],
        ),
      ),
    );
  }
}

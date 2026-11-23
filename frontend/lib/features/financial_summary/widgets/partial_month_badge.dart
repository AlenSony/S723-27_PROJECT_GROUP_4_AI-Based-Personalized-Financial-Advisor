/// Small visual badge indicating a partial month.
///
/// Used in bar charts and month detail cards to make it obvious that a
/// month's totals are incomplete because the statement started or ended
/// mid-month.
library;
import 'package:flutter/material.dart';

class PartialMonthBadge extends StatelessWidget {
  const PartialMonthBadge({super.key, this.compact = false});

  /// If true, renders a smaller version suitable for chart overlays.
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;

    if (compact) {
      return Container(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 1),
        decoration: BoxDecoration(
          color: colorScheme.tertiary.withValues(alpha: 0.15),
          borderRadius: BorderRadius.circular(4),
        ),
        child: Text(
          'Partial',
          style: TextStyle(
            fontSize: 9,
            fontWeight: FontWeight.w600,
            color: colorScheme.tertiary,
          ),
        ),
      );
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: colorScheme.tertiary.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(6),
        border: Border.all(
          color: colorScheme.tertiary.withValues(alpha: 0.3),
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.timelapse_rounded,
            size: 12,
            color: colorScheme.tertiary,
          ),
          const SizedBox(width: 4),
          Text(
            'Partial Month',
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w600,
              color: colorScheme.tertiary,
              letterSpacing: 0.3,
            ),
          ),
        ],
      ),
    );
  }
}

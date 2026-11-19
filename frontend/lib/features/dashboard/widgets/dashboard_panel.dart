import 'package:flutter/material.dart';

/// Dashboard surfaces share the application palette, with a quieter border and
/// a broad ambient shadow to separate panels without adding visual clutter.
class DashboardPanel extends StatelessWidget {
  const DashboardPanel(
      {super.key,
      required this.child,
      this.tint = false,
      this.padding = const EdgeInsets.all(28)});
  final Widget child;
  final bool tint;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: tint
            ? Color.alphaBlend(
                colors.primary.withValues(alpha: 0.085), colors.surface)
            : colors.surface,
        borderRadius: BorderRadius.circular(28),
        border: Border.all(
            color: colors.primary.withValues(alpha: tint ? 0.12 : 0.055)),
        boxShadow: [
          BoxShadow(
              color: colors.primary.withValues(alpha: 0.035),
              blurRadius: 36,
              offset: const Offset(0, 10))
        ],
      ),
      child: child,
    );
  }
}

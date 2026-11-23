import 'package:flutter/material.dart';
import '../../theme/dashboard_theme_tokens.dart';

class CircleActionButton extends StatelessWidget {
  final IconData icon;
  final VoidCallback onTap;
  final String? tooltip;
  final Color? backgroundColor;
  final Color? foregroundColor;
  final double size;

  const CircleActionButton({
    super.key,
    required this.icon,
    required this.onTap,
    this.tooltip,
    this.backgroundColor,
    this.foregroundColor,
    this.size = 48.0,
  });

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);
    final bg = backgroundColor ?? tokens.surfaceElevated;
    final fg = foregroundColor ?? tokens.ink;

    final button = Material(
      color: bg,
      shape: const CircleBorder(),
      elevation: 0,
      child: InkWell(
        customBorder: const CircleBorder(),
        onTap: onTap,
        child: Container(
          width: size < 48 ? 48 : size,
          height: size < 48 ? 48 : size,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            border: Border.all(color: tokens.border, width: 1),
          ),
          child: Icon(
            icon,
            size: size * 0.45,
            color: fg,
          ),
        ),
      ),
    );

    if (tooltip != null) {
      return Tooltip(message: tooltip!, child: button);
    }
    return button;
  }
}

import 'package:flutter/material.dart';
import '../../theme/dashboard_theme_tokens.dart';

class MetricCard extends StatelessWidget {
  final String label;
  final String value;
  final Widget? delta;
  final String? caption;
  final IconData? icon;
  final VoidCallback? onTap;
  final bool isHero;
  final Color? backgroundColor;
  final Widget? trailing;

  const MetricCard({
    super.key,
    required this.label,
    required this.value,
    this.delta,
    this.caption,
    this.icon,
    this.onTap,
    this.isHero = false,
    this.backgroundColor,
    this.trailing,
  });

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);
    final bg = backgroundColor ?? (isHero ? tokens.accentYellow : tokens.surfaceElevated);
    final radius = isHero ? tokens.heroSheetRadius : tokens.cardRadius;
    // Ensure WCAG AA contrast (>7:1) when background is bright accentYellow in both light and dark themes
    final isLightBg = bg.computeLuminance() > 0.45;
    final fgPrimary = isLightBg ? const Color(0xFF111111) : tokens.ink;
    final fgSecondary = isLightBg ? const Color(0xFF2B2B28) : tokens.inkSecondary;

    final content = Container(
      padding: EdgeInsets.all(isHero ? tokens.spacing24 : tokens.spacing20),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(radius),
        border: Border.all(
          color: isHero ? Colors.transparent : tokens.border,
          width: 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Row(
                  children: [
                    if (icon != null) ...[
                      Icon(icon, size: 18, color: fgPrimary),
                      const SizedBox(width: 8),
                    ],
                    Flexible(
                      child: Text(
                        label,
                        style: tokens.titleSmall.copyWith(
                          color: fgSecondary,
                          fontWeight: FontWeight.w700,
                        ),
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                ),
              ),
              if (trailing != null) trailing!,
            ],
          ),
          SizedBox(height: isHero ? 12 : 8),
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Expanded(
                child: Text(
                  value,
                  style: (isHero ? tokens.headlineHero : tokens.numberLarge).copyWith(
                    color: fgPrimary,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              if (delta != null) ...[
                const SizedBox(width: 8),
                delta!,
              ],
            ],
          ),
          if (caption != null) ...[
            const SizedBox(height: 6),
            Text(
              caption!,
              style: tokens.bodySmall.copyWith(
                color: fgSecondary,
                fontWeight: isHero ? FontWeight.w500 : FontWeight.w400,
              ),
            ),
          ],
        ],
      ),
    );

    if (onTap != null) {
      return Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(radius),
          child: content,
        ),
      );
    }

    return content;
  }
}

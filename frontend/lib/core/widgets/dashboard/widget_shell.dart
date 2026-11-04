import 'package:flutter/material.dart';
import '../../theme/dashboard_theme_tokens.dart';

enum WidgetStatus { ok, insufficientData, error, loading }

class WidgetShell extends StatelessWidget {
  final String? title;
  final String? subtitle;
  final Widget? trailing;
  final Widget child;
  final WidgetStatus status;
  final String? errorMessage;
  final String? insufficientDataMessage;
  final VoidCallback? onRetry;
  final EdgeInsetsGeometry padding;
  final Color? backgroundColor;
  final double? minHeight;

  const WidgetShell({
    super.key,
    this.title,
    this.subtitle,
    this.trailing,
    required this.child,
    this.status = WidgetStatus.ok,
    this.errorMessage,
    this.insufficientDataMessage,
    this.onRetry,
    this.padding = const EdgeInsets.all(20.0),
    this.backgroundColor,
    this.minHeight,
  });

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);
    final cardBg = backgroundColor ?? tokens.surface;

    return Container(
      constraints: minHeight != null ? BoxConstraints(minHeight: minHeight!) : null,
      decoration: BoxDecoration(
        color: cardBg,
        borderRadius: BorderRadius.circular(tokens.cardRadius),
        border: Border.all(color: tokens.border, width: 1),
      ),
      padding: padding,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          if (title != null || trailing != null) ...[
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (title != null)
                        Text(
                          title!,
                          style: tokens.headlineMedium,
                        ),
                      if (subtitle != null) ...[
                        const SizedBox(height: 4),
                        Text(
                          subtitle!,
                          style: tokens.bodySmall,
                        ),
                      ],
                    ],
                  ),
                ),
                if (trailing != null) ...[
                  const SizedBox(width: 12),
                  trailing!,
                ],
              ],
            ),
            const SizedBox(height: 16),
          ],
          _buildBody(context, tokens),
        ],
      ),
    );
  }

  Widget _buildBody(BuildContext context, DashboardThemeTokens tokens) {
    switch (status) {
      case WidgetStatus.loading:
        return _buildSkeleton(tokens);
      case WidgetStatus.insufficientData:
        return _buildInsufficientData(tokens);
      case WidgetStatus.error:
        return _buildError(tokens);
      case WidgetStatus.ok:
        return child;
    }
  }

  Widget _buildSkeleton(DashboardThemeTokens tokens) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _SkeletonBox(
          width: 180,
          height: 32,
          radius: 8,
          color: tokens.border.withValues(alpha: 0.5),
        ),
        const SizedBox(height: 12),
        _SkeletonBox(
          width: double.infinity,
          height: 60,
          radius: 12,
          color: tokens.border.withValues(alpha: 0.35),
        ),
      ],
    );
  }

  Widget _buildInsufficientData(DashboardThemeTokens tokens) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 16),
      decoration: BoxDecoration(
        color: tokens.surfaceElevated,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: tokens.border, width: 1),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.query_stats_rounded,
            size: 32,
            color: tokens.inkMuted,
          ),
          const SizedBox(height: 8),
          Text(
            'Insufficient Data',
            style: tokens.titleSmall.copyWith(color: tokens.ink),
          ),
          const SizedBox(height: 4),
          Text(
            insufficientDataMessage ??
                'More statement history is needed to compute this insight.',
            textAlign: TextAlign.center,
            style: tokens.bodySmall,
          ),
        ],
      ),
    );
  }

  Widget _buildError(DashboardThemeTokens tokens) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(vertical: 18, horizontal: 16),
      decoration: BoxDecoration(
        color: tokens.negativeSubtle.withValues(alpha: 0.5),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: tokens.negative.withValues(alpha: 0.3), width: 1),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.error_outline_rounded,
            size: 28,
            color: tokens.negative,
          ),
          const SizedBox(height: 8),
          Text(
            errorMessage ?? 'Failed to load details.',
            textAlign: TextAlign.center,
            style: tokens.bodySmall.copyWith(
              color: tokens.negative,
              fontWeight: FontWeight.w500,
            ),
          ),
          if (onRetry != null) ...[
            const SizedBox(height: 10),
            TextButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh_rounded, size: 16),
              label: const Text('Retry'),
              style: TextButton.styleFrom(
                foregroundColor: tokens.ink,
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(tokens.pillRadius),
                  side: BorderSide(color: tokens.border),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _SkeletonBox extends StatefulWidget {
  final double width;
  final double height;
  final double radius;
  final Color color;

  const _SkeletonBox({
    required this.width,
    required this.height,
    required this.radius,
    required this.color,
  });

  @override
  State<_SkeletonBox> createState() => _SkeletonBoxState();
}

class _SkeletonBoxState extends State<_SkeletonBox>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1200),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        final opacity = 0.4 + (_controller.value * 0.4);
        return Container(
          width: widget.width,
          height: widget.height,
          decoration: BoxDecoration(
            color: widget.color.withValues(alpha: opacity),
            borderRadius: BorderRadius.circular(widget.radius),
          ),
        );
      },
    );
  }
}

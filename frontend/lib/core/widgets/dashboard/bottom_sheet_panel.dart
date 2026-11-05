import 'package:flutter/material.dart';
import '../../theme/dashboard_theme_tokens.dart';

class BottomSheetPanel extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget child;
  final Widget? action;

  const BottomSheetPanel({
    super.key,
    required this.title,
    this.subtitle,
    required this.child,
    this.action,
  });

  static Future<T?> show<T>({
    required BuildContext context,
    required String title,
    String? subtitle,
    required Widget child,
    Widget? action,
  }) {
    final tokens = DashboardThemeTokens.of(context);

    return showModalBottomSheet<T>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => BottomSheetPanel(
        title: title,
        subtitle: subtitle,
        action: action,
        child: child,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);
    final mediaQuery = MediaQuery.of(context);

    return Container(
      constraints: BoxConstraints(
        maxHeight: mediaQuery.size.height * 0.88,
      ),
      decoration: BoxDecoration(
        color: tokens.surfaceElevated,
        borderRadius: BorderRadius.only(
          topLeft: Radius.circular(tokens.heroSheetRadius),
          topRight: Radius.circular(tokens.heroSheetRadius),
        ),
        boxShadow: [
          BoxShadow(
            color: tokens.ink.withValues(alpha: 0.08),
            blurRadius: 24,
            offset: const Offset(0, -6),
          ),
        ],
      ),
      child: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // Drag handle
            Center(
              child: Container(
                margin: const EdgeInsets.only(top: 12, bottom: 8),
                width: 44,
                height: 5,
                decoration: BoxDecoration(
                  color: tokens.border,
                  borderRadius: BorderRadius.circular(tokens.pillRadius),
                ),
              ),
            ),
            // Header
            Padding(
              padding: const EdgeInsets.fromARGB(255, 20, 8, 20),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          title,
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
                  if (action != null)
                    action!
                  else
                    IconButton(
                      icon: const Icon(Icons.close_rounded, size: 22),
                      color: tokens.inkSecondary,
                      onPressed: () => Navigator.of(context).pop(),
                      tooltip: 'Close',
                    ),
                ],
              ),
            ),
            const Divider(height: 1),
            // Content
            Flexible(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(20),
                child: child,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

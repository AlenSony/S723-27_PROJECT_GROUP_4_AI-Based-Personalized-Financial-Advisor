import 'package:flutter/material.dart';

/// Shared page rhythm for the main financial sections.
class SectionFrame extends StatelessWidget {
  const SectionFrame(
      {super.key,
      required this.title,
      this.eyebrow = '',
      this.description = '',
      required this.child,
      this.actions = const [],
      this.showBack = false});
  final String title, eyebrow, description;
  final Widget child;
  final List<Widget> actions;
  final bool showBack;
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
        body: SafeArea(
            child: Center(
                child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 1272),
                    child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Padding(
                              padding: EdgeInsets.fromLTRB(
                                  MediaQuery.sizeOf(context).width < 600
                                      ? 20
                                      : 36,
                                  28,
                                  24,
                                  24),
                              child: Wrap(
                                  alignment: WrapAlignment.spaceBetween,
                                  crossAxisAlignment: WrapCrossAlignment.center,
                                  spacing: 20,
                                  runSpacing: 16,
                                  children: [
                                    Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          if (showBack) const BackButton(),
                                          if (eyebrow.isNotEmpty) ...[
                                            Text(eyebrow.toUpperCase(),
                                                style: theme
                                                    .textTheme.labelSmall
                                                    ?.copyWith(
                                                        letterSpacing: 1.8,
                                                        color: theme.colorScheme
                                                            .primary,
                                                        fontWeight:
                                                            FontWeight.w600)),
                                            const SizedBox(height: 10),
                                          ],
                                          Text(title,
                                              style: theme
                                                  .textTheme.headlineLarge
                                                  ?.copyWith(
                                                      fontSize: 30,
                                                      fontWeight:
                                                          FontWeight.w600,
                                                      letterSpacing: -1)),
                                          if (description.isNotEmpty) ...[
                                            const SizedBox(height: 8),
                                            Text(description,
                                                style:
                                                    theme.textTheme.bodyMedium),
                                          ],
                                        ]),
                                    if (actions.isNotEmpty)
                                      Wrap(
                                          spacing: 8,
                                          runSpacing: 8,
                                          crossAxisAlignment:
                                              WrapCrossAlignment.center,
                                          children: actions),
                                  ])),
                          Expanded(
                              child: Theme(
                                  data: theme.copyWith(
                                      cardTheme: theme.cardTheme.copyWith(
                                    elevation: 1,
                                    shadowColor: theme.colorScheme.primary
                                        .withValues(alpha: 0.06),
                                    shape: RoundedRectangleBorder(
                                        borderRadius: BorderRadius.circular(28),
                                        side: BorderSide(
                                            color: theme.colorScheme.primary
                                                .withValues(alpha: 0.06))),
                                  )),
                                  child: child)),
                        ])))));
  }
}

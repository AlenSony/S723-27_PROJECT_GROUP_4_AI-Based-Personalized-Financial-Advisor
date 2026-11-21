import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';

String investmentMoney(double value, {String currency = 'INR'}) =>
    currency == 'INR'
        ? '₹${NumberFormat('#,##,##0.00').format(value)}'
        : NumberFormat.currency(symbol: '$currency ').format(value);

/// Quiet surfaces shared by investment research and discovery.
class InvestmentPanel extends StatelessWidget {
  const InvestmentPanel({super.key, required this.child, this.padding = 24});
  final Widget child;
  final double padding;

  @override
  Widget build(BuildContext context) => Material(
        color: Theme.of(context).colorScheme.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: BorderSide(color: Theme.of(context).colorScheme.outlineVariant),
        ),
        clipBehavior: Clip.antiAlias,
        child: Padding(padding: EdgeInsets.all(padding), child: child),
      );
}

class InvestmentHeading extends StatelessWidget {
  const InvestmentHeading(this.title,
      {super.key, this.subtitle, this.trailing});
  final String title;
  final String? subtitle;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => SizedBox(
      width: double.infinity,
      child: Wrap(
        alignment: WrapAlignment.spaceBetween,
        crossAxisAlignment: WrapCrossAlignment.center,
        spacing: 16,
        runSpacing: 12,
        children: [
          Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title,
                style: Theme.of(context).textTheme.titleLarge?.copyWith(
                    fontWeight: FontWeight.w600, letterSpacing: -.5)),
            if (subtitle != null) ...[
              const SizedBox(height: 6),
              Text(subtitle!, style: Theme.of(context).textTheme.bodyMedium),
            ],
          ]),
          if (trailing != null) trailing!,
        ],
      ));
}

class InvestmentTag extends StatelessWidget {
  const InvestmentTag(this.label, {super.key, this.color, this.icon});
  final String label;
  final Color? color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final ink = color ?? Theme.of(context).colorScheme.onSurfaceVariant;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: ink.withValues(alpha: .08),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text.rich(
          TextSpan(children: [
            if (icon != null)
              WidgetSpan(
                  alignment: PlaceholderAlignment.middle,
                  child: Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: Icon(icon, size: 14, color: ink))),
            TextSpan(text: label),
          ]),
          style:
              TextStyle(color: ink, fontSize: 12, fontWeight: FontWeight.w600)),
    );
  }
}

class InvestmentMetric extends StatelessWidget {
  const InvestmentMetric(this.label, this.value,
      {super.key, this.large = false});
  final String label, value;
  final bool large;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(label, style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 8),
          Text(value,
              style: Theme.of(context).textTheme.titleLarge?.copyWith(
                  fontSize: large ? 30 : 20,
                  fontWeight: FontWeight.w600,
                  letterSpacing: -.6,
                  fontFeatures: AppColors.tabularFigures)),
        ],
      );
}

class InvestmentLoading extends StatelessWidget {
  const InvestmentLoading({super.key});

  @override
  Widget build(BuildContext context) => Semantics(
        label: 'Loading investment data',
        child: ListView(padding: const EdgeInsets.all(24), children: [
          for (final height in [170.0, 64.0, 150.0, 150.0])
            Padding(
                padding: const EdgeInsets.only(bottom: 16),
                child: Container(
                    height: height,
                    decoration: BoxDecoration(
                        color: Theme.of(context)
                            .colorScheme
                            .surfaceContainerHighest,
                        borderRadius: BorderRadius.circular(20)))),
        ]),
      );
}

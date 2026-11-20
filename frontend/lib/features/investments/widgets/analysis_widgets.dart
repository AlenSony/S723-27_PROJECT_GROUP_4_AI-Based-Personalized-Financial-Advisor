/// Shared widgets for the Investment Analysis feature.
///
/// Contains small, focused, reusable components:
///   - [DataUnavailableChip]   — compact null-value indicator
///   - [DataQualityBadge]      — pill badge for data freshness
///   - [DemoModeBanner]        — prominent DEMO MODE warning banner
///   - [RiskLevelChip]         — colour-coded risk classification label
///   - [PriceChangeWidget]     — price change with direction indicator
///   - [MetricTile]            — labelled metric with optional value/unit
///   - [SectionHeader]         — section title with optional subtitle
///   - [AnalysisEmptyState]    — friendly empty state widget
///   - [AnalysisErrorState]    — error state with retry
///   - [SignalsList]           — bulleted list of analysis signals

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../../core/constants/app_colors.dart';
import '../providers/market_analysis_provider.dart';

Future<void> refreshMarketView(
  BuildContext context,
  WidgetRef ref,
  Future<void> Function() reload,
) async {
  String? message;
  try {
    message = await ref.read(marketRefreshProvider.notifier).refresh();
    if (!context.mounted) return;
    await reload();
  } catch (_) {
    message ??= 'Could not refresh market data. Please try again.';
  }
  if (context.mounted && message != null) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }
}

class MarketRefreshIcon extends StatelessWidget {
  const MarketRefreshIcon({super.key, required this.isRefreshing});

  final bool isRefreshing;

  @override
  Widget build(BuildContext context) {
    return isRefreshing
        ? const SizedBox.square(
            dimension: 18,
            child: CircularProgressIndicator(strokeWidth: 2),
          )
        : const Icon(Icons.refresh_rounded, size: 20);
  }
}

// ── Data unavailable chip ──────────────────────────────────────────────────

class DataUnavailableChip extends StatelessWidget {
  const DataUnavailableChip({super.key, this.compact = false});
  final bool compact;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 6 : 8,
        vertical: compact ? 2 : 3,
      ),
      decoration: BoxDecoration(
        color: AppColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Text(
        'N/A',
        style: TextStyle(
          fontSize: compact ? 10 : 11,
          color: AppColors.textMuted,
          fontWeight: FontWeight.w500,
        ),
      ),
    );
  }
}

// ── Data quality badge ─────────────────────────────────────────────────────

class DataQualityBadge extends StatelessWidget {
  const DataQualityBadge(this.quality, {super.key});
  final String quality;

  @override
  Widget build(BuildContext context) {
    final (label, color) = switch (quality) {
      'good' => ('● Live', Colors.green.shade700),
      'partial' => ('◐ Partial', Colors.orange.shade700),
      'stale' => ('⚠ Stale', Colors.amber.shade800),
      _ => ('○ Unavailable', AppColors.textMuted),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withOpacity(0.08),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color.withOpacity(0.3)),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.w600,
          color: color,
          letterSpacing: 0.2,
        ),
      ),
    );
  }
}

// ── Demo mode banner ───────────────────────────────────────────────────────

class DemoModeBanner extends StatelessWidget {
  const DemoModeBanner({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      decoration: BoxDecoration(
        color: Colors.amber.shade50,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.amber.shade300, width: 1.5),
      ),
      child: Row(
        children: [
          Icon(Icons.science_rounded, size: 18, color: Colors.amber.shade800),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'DEMO MODE — Prices shown are illustrative and not real market data.',
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: Colors.amber.shade900,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// ── Risk level chip ────────────────────────────────────────────────────────

class RiskLevelChip extends StatelessWidget {
  const RiskLevelChip(this.riskLevel, {super.key});
  final String riskLevel;

  @override
  Widget build(BuildContext context) {
    final (label, bg, fg) = switch (riskLevel) {
      'low' => ('Low Risk', const Color(0xFFECFDF5), const Color(0xFF065F46)),
      'moderate' =>
        ('Moderate', const Color(0xFFFFFBEB), const Color(0xFF92400E)),
      'high' => ('High Risk', const Color(0xFFFFF1F2), const Color(0xFF9F1239)),
      'very_high' =>
        ('Very High', const Color(0xFFFEF2F2), const Color(0xFF7F1D1D)),
      _ => ('Risk N/A', AppColors.surfaceSubtle, AppColors.textSecondaryLight),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: fg.withOpacity(0.2)),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w600,
          color: fg,
        ),
      ),
    );
  }
}

// ── Price change widget ────────────────────────────────────────────────────

class PriceChangeWidget extends StatelessWidget {
  const PriceChangeWidget({
    super.key,
    this.changePct,
    this.period,
    this.fontSize = 13,
    this.showIcon = true,
  });
  final double? changePct;
  final String? period;
  final double fontSize;
  final bool showIcon;

  @override
  Widget build(BuildContext context) {
    if (changePct == null) return const DataUnavailableChip(compact: true);
    final isPositive = changePct! >= 0;
    final color = isPositive ? AppColors.success : AppColors.error;
    final icon = isPositive ? Icons.arrow_drop_up : Icons.arrow_drop_down;
    final sign = isPositive ? '+' : '';
    final periodLabel = period != null ? ' ($period)' : '';

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (showIcon) Icon(icon, size: fontSize + 4, color: color),
        Text(
          '$sign${changePct!.toStringAsFixed(2)}%$periodLabel',
          style: TextStyle(
            fontSize: fontSize,
            fontWeight: FontWeight.w600,
            color: color,
            fontFeatures: AppColors.tabularFigures,
          ),
        ),
      ],
    );
  }
}

// ── Metric tile ────────────────────────────────────────────────────────────

class MetricTile extends StatelessWidget {
  const MetricTile({
    super.key,
    required this.label,
    this.value,
    this.unit,
    this.tooltip,
    this.valueColor,
  });
  final String label;
  final String? value;
  final String? unit;
  final String? tooltip;
  final Color? valueColor;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final content = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: textTheme.bodySmall),
        const SizedBox(height: 4),
        value != null
            ? Text.rich(
                TextSpan(children: [
                  TextSpan(
                    text: value!,
                    style: TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: valueColor ?? AppColors.textPrimary,
                      fontFeatures: AppColors.tabularFigures,
                    ),
                  ),
                  if (unit != null)
                    TextSpan(
                      text: ' $unit',
                      style: TextStyle(
                        fontSize: 11,
                        color: AppColors.textMuted,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                ]),
              )
            : const DataUnavailableChip(compact: true),
      ],
    );
    if (tooltip != null) {
      return Tooltip(message: tooltip!, child: content);
    }
    return content;
  }
}

// ── Section header ─────────────────────────────────────────────────────────

class SectionHeader extends StatelessWidget {
  const SectionHeader(this.title, {super.key, this.subtitle});
  final String title;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
        ),
        if (subtitle != null) ...[
          const SizedBox(height: 2),
          Text(subtitle!, style: textTheme.bodySmall),
        ],
      ],
    );
  }
}

// ── Analysis empty state ───────────────────────────────────────────────────

class AnalysisEmptyState extends StatelessWidget {
  const AnalysisEmptyState({
    super.key,
    this.message = 'No candidates available.',
    this.subMessage,
    this.onRetry,
  });
  final String message;
  final String? subMessage;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(40),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: AppColors.surfaceSubtle,
                shape: BoxShape.circle,
              ),
              child: Icon(Icons.candlestick_chart_rounded,
                  size: 40, color: AppColors.textMuted),
            ),
            const SizedBox(height: 20),
            Text(message,
                style: textTheme.titleMedium
                    ?.copyWith(fontWeight: FontWeight.w700),
                textAlign: TextAlign.center),
            if (subMessage != null) ...[
              const SizedBox(height: 8),
              Text(subMessage!,
                  style: textTheme.bodyMedium, textAlign: TextAlign.center),
            ],
            if (onRetry != null) ...[
              const SizedBox(height: 24),
              OutlinedButton.icon(
                onPressed: onRetry,
                icon: const Icon(Icons.refresh_rounded, size: 16),
                label: const Text('Retry'),
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size(120, 40),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

// ── Analysis error state ───────────────────────────────────────────────────

class AnalysisErrorState extends StatelessWidget {
  const AnalysisErrorState({
    super.key,
    required this.error,
    this.onRetry,
  });
  final Object error;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final message = _friendlyMessage(error.toString());
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(40),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: AppColors.errorSubtle,
                shape: BoxShape.circle,
              ),
              child: const Icon(Icons.warning_amber_rounded,
                  size: 36, color: AppColors.error),
            ),
            const SizedBox(height: 16),
            Text('Data Unavailable',
                style: textTheme.titleMedium
                    ?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 8),
            Text(
              message,
              style: textTheme.bodyMedium,
              textAlign: TextAlign.center,
            ),
            if (onRetry != null) ...[
              const SizedBox(height: 24),
              OutlinedButton.icon(
                onPressed: onRetry,
                icon: const Icon(Icons.refresh_rounded, size: 16),
                label: const Text('Retry'),
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size(120, 40),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  String _friendlyMessage(String raw) {
    if (raw.contains('401') || raw.contains('Unauthorized')) {
      return 'Authentication required. Please log in again.';
    }
    if (raw.contains('503') || raw.contains('unavailable')) {
      return 'The market data provider is currently unavailable. '
          'Please try again in a few moments.';
    }
    if (raw.contains('404')) {
      return 'This symbol was not found in the supported universe.';
    }
    if (raw.contains('timeout') || raw.contains('connection')) {
      return 'Could not reach the server. Check your network connection.';
    }
    return 'An unexpected error occurred. Please retry.';
  }
}

// ── Signals list ───────────────────────────────────────────────────────────

class SignalsList extends StatelessWidget {
  const SignalsList({
    super.key,
    required this.signals,
    this.icon = Icons.fiber_manual_record,
    this.color,
  });
  final List<String> signals;
  final IconData icon;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    if (signals.isEmpty) {
      return Text('No signals available.',
          style: Theme.of(context).textTheme.bodySmall);
    }
    final bulletColor = color ?? AppColors.textSecondary;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: signals
          .map((s) => Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(icon, size: 8, color: bulletColor),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        s,
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                    ),
                  ],
                ),
              ))
          .toList(),
    );
  }
}

// ── Score gauge widget ─────────────────────────────────────────────────────

class OpportunityScoreGauge extends StatelessWidget {
  const OpportunityScoreGauge({
    super.key,
    this.score,
    this.size = 80,
  });
  final double? score;
  final double size;

  @override
  Widget build(BuildContext context) {
    if (score == null) {
      return SizedBox(
        width: size,
        height: size,
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.help_outline_rounded,
                  size: size * 0.4, color: AppColors.textMuted),
              Text('N/A',
                  style: TextStyle(
                      fontSize: size * 0.14,
                      color: AppColors.textMuted,
                      fontWeight: FontWeight.w600)),
            ],
          ),
        ),
      );
    }

    final pct = score! / 100;
    final (scoreColor, _) = _scoreColorLabel(score!);

    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          SizedBox(
            width: size,
            height: size,
            child: CircularProgressIndicator(
              value: pct,
              strokeWidth: size * 0.1,
              backgroundColor: AppColors.borderLight,
              valueColor: AlwaysStoppedAnimation<Color>(scoreColor),
              strokeCap: StrokeCap.round,
            ),
          ),
          Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                score!.toStringAsFixed(0),
                style: TextStyle(
                  fontSize: size * 0.24,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                  fontFeatures: AppColors.tabularFigures,
                ),
              ),
              Text(
                '/100',
                style: TextStyle(
                  fontSize: size * 0.12,
                  color: AppColors.textMuted,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  (Color, String) _scoreColorLabel(double s) {
    if (s >= 70) return (AppColors.success, 'Strong');
    if (s >= 50) return (AppColors.warning, 'Moderate');
    return (AppColors.error, 'Weak');
  }
}

// ── Timestamp helper & As-Of Status Chip ───────────────────────────────────

String formatTimestamp(DateTime? dt) {
  if (dt == null) return 'Unknown';
  final local = dt.toLocal();
  return DateFormat('dd MMM yyyy, HH:mm').format(local);
}

class AsOfStatusChip extends StatelessWidget {
  const AsOfStatusChip({
    super.key,
    required this.timestamp,
    required this.isDemoMode,
    required this.isStale,
  });

  final DateTime? timestamp;
  final bool isDemoMode;
  final bool isStale;

  @override
  Widget build(BuildContext context) {
    final modeLabel = isDemoMode
        ? 'demo'
        : isStale
            ? 'stale'
            : 'live';
    final color = isDemoMode
        ? Colors.amber.shade800
        : isStale
            ? Colors.orange.shade800
            : Colors.green.shade700;

    final timeStr = timestamp != null
        ? DateFormat('dd MMM, HH:mm').format(timestamp!.toLocal())
        : 'now';

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: color.withOpacity(0.10),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: color.withOpacity(0.35)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            isDemoMode
                ? Icons.science_rounded
                : isStale
                    ? Icons.schedule_rounded
                    : Icons.fiber_manual_record_rounded,
            size: 11,
            color: color,
          ),
          const SizedBox(width: 5),
          Flexible(
              child: Text(
            'as of $timeStr ($modeLabel)',
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w600,
              color: color,
            ),
          )),
        ],
      ),
    );
  }
}

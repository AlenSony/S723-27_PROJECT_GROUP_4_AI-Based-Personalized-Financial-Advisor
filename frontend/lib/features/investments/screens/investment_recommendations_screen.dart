import '../../../core/widgets/section_frame.dart';
import '../../../core/constants/app_colors.dart';

/// Screen showing personalized investment recommendations.
///
/// Displays:
///   1. Surplus banner — monthly investable amount + emergency fund status
///   2. Market regime indicator — color-coded badge
///   3. Asset allocation chart — horizontal stacked bar
///   4. Ranked recommendation cards — with suitability badges and key signals
///   5. Non-equity guidance — debt/gold allocation with amounts
///   6. Narrative summary — LLM-generated or template
///   7. Disclaimers

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../data/models/recommendations.dart';
import '../providers/market_analysis_provider.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/my_plan_view.dart';

class InvestmentRecommendationsScreen extends ConsumerStatefulWidget {
  const InvestmentRecommendationsScreen({super.key, this.isSection = false});
  final bool isSection;

  @override
  ConsumerState<InvestmentRecommendationsScreen> createState() =>
      _InvestmentRecommendationsScreenState();
}

class _InvestmentRecommendationsScreenState
    extends ConsumerState<InvestmentRecommendationsScreen> {
  late bool _myPlan = widget.isSection;

  @override
  Widget build(BuildContext context) {
    final asyncRecs = ref.watch(recommendationsProvider);
    final isRefreshing = ref.watch(marketRefreshProvider);
    Future<void> refresh() => refreshMarketView(context, ref, () async {
          await ref.read(recommendationsProvider.future);
        });
    final recommendations = asyncRecs.when(
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (error, _) => _ErrorView(
        error: error.toString(),
        onRetry: () => ref.invalidate(recommendationsProvider),
      ),
      data: (data) => RefreshIndicator(
          onRefresh: refresh, child: _RecommendationsBody(data: data)),
    );

    return SectionFrame(
      title: widget.isSection ? 'Investments' : 'Personalized recommendations',
      eyebrow: 'Grow with intention',
      description: 'A plan grounded in your finances and risk profile.',
      showBack: !widget.isSection,
      actions: [
        OutlinedButton.icon(
            onPressed: () => context.pushNamed('analysis'),
            icon: const Icon(Icons.manage_search, size: 18),
            label: const Text('Explore market'),
            style: OutlinedButton.styleFrom(
                minimumSize: const Size(48, 48), shape: const StadiumBorder())),
        IconButton(
            onPressed: isRefreshing ? null : refresh,
            icon: MarketRefreshIcon(isRefreshing: isRefreshing),
            tooltip: isRefreshing
                ? 'Refreshing market data'
                : 'Refresh recommendations'),
      ],
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if (widget.isSection)
          Padding(
            padding: const EdgeInsets.fromLTRB(24, 0, 24, 16),
            child: Wrap(spacing: 8, runSpacing: 8, children: [
              ChoiceChip(
                  label: const Text('My plan'),
                  selected: _myPlan,
                  onSelected: (_) => setState(() => _myPlan = true)),
              ChoiceChip(
                  label: const Text('Recommendations'),
                  selected: !_myPlan,
                  onSelected: (_) => setState(() => _myPlan = false)),
            ]),
          ),
        Expanded(
            child: widget.isSection
                ? IndexedStack(
                    index: _myPlan ? 0 : 1,
                    children: [
                      TickerMode(
                          enabled: _myPlan,
                          child: MyPlanView(onRefresh: refresh)),
                      TickerMode(enabled: !_myPlan, child: recommendations),
                    ],
                  )
                : recommendations),
      ]),
    );
  }
}

// ── Error view ──────────────────────────────────────────────────────────────

class _ErrorView extends StatelessWidget {
  final String error;
  final VoidCallback onRetry;

  const _ErrorView({required this.error, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24.0),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.error_outline, size: 48, color: Colors.red.shade400),
            const SizedBox(height: 24),
            Text(
              'Failed to load recommendations',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            Text(
              error,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 24),
            ElevatedButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh),
              label: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }
}

// ── Main body ───────────────────────────────────────────────────────────────

class _RecommendationsBody extends StatelessWidget {
  final PersonalizedRecommendationResponse data;

  const _RecommendationsBody({required this.data});

  @override
  Widget build(BuildContext context) {
    final asOfDt =
        DateTime.tryParse(data.scanCompletedAt ?? data.generatedAt ?? '');
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(24, 0, 24, 100),
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: AsOfStatusChip(
              timestamp: asOfDt,
              isDemoMode: data.isDemoMode,
              isStale: data.isStale,
            ),
          ),
        ),
        // Warnings
        if (data.warnings.isNotEmpty) _WarningsBanner(warnings: data.warnings),

        // No risk profile CTA
        if (!data.hasRiskProfile) _NoRiskProfileCard(),

        // Surplus banner
        _SurplusBanner(surplus: data.surplus),
        const SizedBox(height: 24),

        // Market regime
        _RegimeCard(regime: data.regime),
        const SizedBox(height: 24),

        // Allocation chart
        if (data.allocation.allocations.isNotEmpty) ...[
          _AllocationSection(allocation: data.allocation),
          const SizedBox(height: 24),
        ],

        // Recommendations list
        if (data.recommendations.isNotEmpty) ...[
          Text(
            'Top Recommendations',
            style: Theme.of(context).textTheme.titleLarge?.copyWith(
                  fontWeight: FontWeight.bold,
                ),
          ),
          const SizedBox(height: 8),
          ...data.recommendations.map(
            (rec) => Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: _RecommendationCard(rec: rec),
            ),
          ),
        ] else ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                children: [
                  Icon(Icons.inbox_outlined,
                      size: 48, color: AppColors.textMuted),
                  const SizedBox(height: 12),
                  const Text('No recommendations available at this time.'),
                ],
              ),
            ),
          ),
        ],

        // Non-equity guidance
        if (data.nonEquityGuidance.isNotEmpty) ...[
          const SizedBox(height: 24),
          Text(
            'Non-Equity Guidance',
            style: Theme.of(context).textTheme.titleLarge?.copyWith(
                  fontWeight: FontWeight.bold,
                ),
          ),
          const SizedBox(height: 8),
          ...data.nonEquityGuidance.map(
            (g) => Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: _NonEquityCard(guidance: g),
            ),
          ),
        ],

        // Narrative
        if (data.narrative.isNotEmpty) ...[
          const SizedBox(height: 24),
          Card(
            color: Theme.of(context).colorScheme.surfaceContainerHighest,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.auto_awesome,
                          size: 20,
                          color: Theme.of(context).colorScheme.primary),
                      const SizedBox(width: 8),
                      Text('Analysis Summary',
                          style: Theme.of(context).textTheme.titleSmall),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(data.narrative,
                      style: Theme.of(context).textTheme.bodyMedium),
                ],
              ),
            ),
          ),
        ],

        // Disclaimer
        if (data.disclaimer.isNotEmpty) ...[
          const SizedBox(height: 24),
          Text(
            data.disclaimer,
            style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: AppColors.textSecondaryLight,
                  fontStyle: FontStyle.italic,
                ),
          ),
        ],

        const SizedBox(height: 32),
      ],
    );
  }
}

// ── Warnings banner ─────────────────────────────────────────────────────────

class _WarningsBanner extends StatelessWidget {
  final List<String> warnings;

  const _WarningsBanner({required this.warnings});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Card(
        color: Colors.amber.shade50,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(Icons.warning_amber,
                      size: 18, color: Colors.orange.shade700),
                  const SizedBox(width: 8),
                  Text('Notes',
                      style: TextStyle(
                          fontWeight: FontWeight.w600,
                          color: Colors.orange.shade800)),
                ],
              ),
              const SizedBox(height: 4),
              ...warnings.map((w) => Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text('• $w',
                        style: Theme.of(context).textTheme.bodySmall),
                  )),
            ],
          ),
        ),
      ),
    );
  }
}

// ── No risk profile CTA ────────────────────────────────────────────────────

class _NoRiskProfileCard extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Card(
        color: Theme.of(context).colorScheme.primaryContainer,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(Icons.person_outline,
                      color: Theme.of(context).colorScheme.onPrimaryContainer),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Complete your risk profile for personalised recommendations',
                      style: TextStyle(
                        fontWeight: FontWeight.w600,
                        color: Theme.of(context).colorScheme.onPrimaryContainer,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              FilledButton.tonal(
                onPressed: () => context.pushNamed('riskQuestionnaire'),
                child: const Text('Take Risk Questionnaire'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ── Surplus banner ──────────────────────────────────────────────────────────

class _SurplusBanner extends StatelessWidget {
  final SurplusInfo surplus;

  const _SurplusBanner({required this.surplus});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final hasPositiveSurplus =
        surplus.sufficientData && surplus.monthlySurplus > 0;

    Color statusColor;
    IconData statusIcon;
    String statusText;

    switch (surplus.emergencyFundStatus) {
      case 'adequate':
        statusColor = Colors.green.shade700;
        statusIcon = Icons.check_circle;
        statusText = 'Emergency fund adequate';
      case 'inadequate':
        statusColor = Colors.red.shade700;
        statusIcon = Icons.warning;
        statusText = 'Build 3-month emergency reserve first';
      default:
        statusColor = theme.colorScheme.onSurfaceVariant;
        statusIcon = Icons.help_outline;
        statusText = 'Upload statements to verify emergency reserve';
    }

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Monthly Investable Surplus',
                style: theme.textTheme.titleSmall
                    ?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
            const SizedBox(height: 4),
            Text(
              hasPositiveSurplus
                  ? '₹${surplus.monthlySurplus.toStringAsFixed(0)} / month'
                  : !surplus.sufficientData
                      ? 'Statement data needed'
                      : surplus.emergencyFundStatus == 'inadequate'
                          ? 'Paused — prioritise emergency reserve'
                          : 'No monthly surplus available',
              style: theme.textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.bold,
                color: hasPositiveSurplus
                    ? theme.colorScheme.primary
                    : theme.colorScheme.onSurface,
              ),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Icon(statusIcon, size: 16, color: statusColor),
                const SizedBox(width: 4),
                Flexible(
                  child: Text(statusText,
                      style: theme.textTheme.bodySmall?.copyWith(
                          color: statusColor, fontWeight: FontWeight.w600)),
                ),
                if (surplus.emergencyMonthsCovered != null) ...[
                  const SizedBox(width: 8),
                  Chip(
                    label: Text(
                      '${surplus.emergencyMonthsCovered!.toStringAsFixed(1)} months covered',
                      style: const TextStyle(fontSize: 11),
                    ),
                    visualDensity: VisualDensity.compact,
                    materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  ),
                ],
              ],
            ),
            if (!hasPositiveSurplus) ...[
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      !surplus.sufficientData
                          ? 'Upload at least 3 months of bank statements so we can calculate your exact investable surplus. Below is an illustrative split per ₹10,000.'
                          : 'While your investable surplus is ₹0, you can review the illustrative target split per ₹10,000 below.',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ),
                  if (!surplus.sufficientData) ...[
                    const SizedBox(width: 8),
                    FilledButton.tonal(
                      onPressed: () => context.push('/statements'),
                      child: const Text('Upload'),
                    ),
                  ],
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

// ── Market regime card ──────────────────────────────────────────────────────

class _RegimeCard extends StatelessWidget {
  final RegimeInfo regime;

  const _RegimeCard({required this.regime});

  Color _regimeColor() {
    switch (regime.regime) {
      case 'Bull':
        return Colors.green.shade700;
      case 'Bear':
        return Colors.red.shade700;
      case 'Sideways':
        return Colors.blue.shade700;
      case 'Volatile':
        return Colors.orange.shade800;
      default:
        return Colors.grey.shade700;
    }
  }

  IconData _regimeIcon() {
    switch (regime.regime) {
      case 'Bull':
        return Icons.trending_up;
      case 'Bear':
        return Icons.trending_down;
      case 'Sideways':
        return Icons.trending_flat;
      case 'Volatile':
        return Icons.show_chart;
      default:
        return Icons.help_outline;
    }
  }

  @override
  Widget build(BuildContext context) {
    final color = _regimeColor();
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.15),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Icon(_regimeIcon(), color: color, size: 24),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      Text('Market Regime: ',
                          style: Theme.of(context).textTheme.titleSmall),
                      Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 8, vertical: 2),
                        decoration: BoxDecoration(
                          color: color.withValues(alpha: 0.18),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(regime.regime,
                            style: TextStyle(
                                fontWeight: FontWeight.w700,
                                color: color,
                                fontSize: 13)),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Why this regime: ${regime.description}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ── Allocation section ──────────────────────────────────────────────────────

class _AllocationSection extends StatelessWidget {
  final AllocationInfo allocation;

  const _AllocationSection({required this.allocation});

  static const _bucketColors = <String, Color>{
    'Large-Cap Equity': Color(0xFF7454B5),
    'Mid/Small-Cap Equity': Color(0xFFA995E8),
    'Debt/Fixed Income': Color(0xFF6E638B),
    'Gold/Commodity': Color(0xFFC6B8DF),
  };

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isIllustrative = allocation.totalMonthly <= 0;
    final baseAmount = isIllustrative ? 10000.0 : allocation.totalMonthly;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('Recommended Allocation',
                    style: theme.textTheme.titleSmall
                        ?.copyWith(fontWeight: FontWeight.bold)),
                if (isIllustrative)
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: theme.colorScheme.secondaryContainer,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Text(
                      'Illustrative: per ₹10,000',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: theme.colorScheme.onSecondaryContainer,
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              'Why this allocation: Tailored for a ${allocation.riskCategoryUsed} profile adjusted for the ${allocation.regimeUsed} market regime.',
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 12),

            // Stacked bar
            ClipRRect(
              borderRadius: BorderRadius.circular(6),
              child: SizedBox(
                height: 24,
                child: Row(
                  children: allocation.allocations.map((a) {
                    final color =
                        _bucketColors[a.assetClass] ?? AppColors.textMuted;
                    return Expanded(
                      flex: (a.weightPct * 10).round().clamp(1, 1000),
                      child: Container(color: color),
                    );
                  }).toList(),
                ),
              ),
            ),
            const SizedBox(height: 12),

            // Legend (high-contrast amounts; illustrative per ₹10,000 when surplus is 0)
            ...allocation.allocations.map((a) {
              final color = _bucketColors[a.assetClass] ?? AppColors.textMuted;
              final shownAmount = isIllustrative
                  ? (baseAmount * a.weightPct / 100.0)
                  : a.monthlyAmount;
              final amountLabel = isIllustrative
                  ? '₹${shownAmount.toStringAsFixed(0)} / ₹10K'
                  : '₹${shownAmount.toStringAsFixed(0)}';
              return Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Row(
                  children: [
                    Container(
                      width: 12,
                      height: 12,
                      decoration: BoxDecoration(
                        color: color,
                        borderRadius: BorderRadius.circular(3),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(a.assetClass,
                          style: theme.textTheme.bodySmall?.copyWith(
                              color: theme.colorScheme.onSurface,
                              fontWeight: FontWeight.w500)),
                    ),
                    Text('${a.weightPct.toStringAsFixed(1)}%',
                        style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurface,
                            fontWeight: FontWeight.w700)),
                    const SizedBox(width: 12),
                    Text(amountLabel,
                        style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurface,
                            fontWeight: FontWeight.w700)),
                  ],
                ),
              );
            }),
          ],
        ),
      ),
    );
  }
}

// ── Recommendation card ─────────────────────────────────────────────────────

class _RecommendationCard extends StatelessWidget {
  final RecommendationCandidate rec;

  const _RecommendationCard({required this.rec});

  Color _suitabilityColor() {
    switch (rec.suitabilityStatus) {
      case 'suitable':
        return Colors.green;
      case 'caution':
        return Colors.orange;
      case 'unsuitable':
        return Colors.red;
      default:
        return Colors.grey;
    }
  }

  String _suitabilityLabel() {
    switch (rec.suitabilityStatus) {
      case 'suitable':
        return 'Suitable';
      case 'caution':
        return 'Caution';
      case 'unsuitable':
        return 'Unsuitable';
      default:
        return 'N/A';
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final sColor = _suitabilityColor();

    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.pushNamed(
          'tickerDetail',
          pathParameters: {'symbol': rec.symbol},
        ),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Header row
              Row(
                children: [
                  // Rank badge
                  Container(
                    width: 28,
                    height: 28,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: theme.colorScheme.primary,
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Text(
                      '${rec.rank}',
                      style: TextStyle(
                        color: theme.colorScheme.onPrimary,
                        fontWeight: FontWeight.bold,
                        fontSize: 13,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(rec.name,
                            style: theme.textTheme.titleSmall
                                ?.copyWith(fontWeight: FontWeight.w600)),
                        Text(rec.symbol,
                            style: theme.textTheme.bodySmall?.copyWith(
                                color: theme.colorScheme.onSurfaceVariant)),
                      ],
                    ),
                  ),
                  // Suitability badge
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: sColor.withOpacity(0.15),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: sColor.withOpacity(0.4)),
                    ),
                    child: Text(_suitabilityLabel(),
                        style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: sColor)),
                  ),
                ],
              ),
              const SizedBox(height: 10),

              // Score row
              Row(
                children: [
                  _ScorePill(
                    label: 'Personalized',
                    value: rec.personalizedScore.toStringAsFixed(0),
                    color: theme.colorScheme.primary,
                  ),
                  const SizedBox(width: 8),
                  if (rec.opportunityScore != null)
                    _ScorePill(
                      label: 'Opportunity',
                      value: rec.opportunityScore!.toStringAsFixed(0),
                      color: theme.colorScheme.tertiary,
                    ),
                  const Spacer(),
                  if (rec.latestPrice != null)
                    Text('₹${rec.latestPrice!.toStringAsFixed(2)}',
                        style: theme.textTheme.titleSmall
                            ?.copyWith(fontWeight: FontWeight.w600)),
                  if (rec.priceChangePct != null) ...[
                    const SizedBox(width: 6),
                    Text(
                      '${rec.priceChangePct! >= 0 ? '+' : ''}${rec.priceChangePct!.toStringAsFixed(1)}%',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: rec.priceChangePct! >= 0
                            ? Colors.green
                            : Colors.red,
                      ),
                    ),
                  ],
                ],
              ),

              // Key signals
              if (rec.keySignals.isNotEmpty) ...[
                const SizedBox(height: 8),
                Wrap(
                  spacing: 4,
                  runSpacing: 4,
                  children: rec.keySignals
                      .take(3)
                      .map((s) => Chip(
                            label:
                                Text(s, style: const TextStyle(fontSize: 10)),
                            visualDensity: VisualDensity.compact,
                            materialTapTargetSize:
                                MaterialTapTargetSize.shrinkWrap,
                            padding: EdgeInsets.zero,
                          ))
                      .toList(),
                ),
              ],

              // Asset class + sector
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Row(
                  children: [
                    Icon(Icons.category,
                        size: 14, color: theme.colorScheme.onSurfaceVariant),
                    const SizedBox(width: 4),
                    Text(rec.assetClassBucket,
                        style: theme.textTheme.bodySmall),
                    if (rec.sector != null) ...[
                      const SizedBox(width: 12),
                      Icon(Icons.domain,
                          size: 14, color: theme.colorScheme.onSurfaceVariant),
                      const SizedBox(width: 4),
                      Flexible(
                        child: Text(rec.sector!,
                            style: theme.textTheme.bodySmall,
                            overflow: TextOverflow.ellipsis),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ── Score pill widget ───────────────────────────────────────────────────────

class _ScorePill extends StatelessWidget {
  final String label;
  final String value;
  final Color color;

  const _ScorePill({
    required this.label,
    required this.value,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final isPrimary = color == colorScheme.primary;
    final bgColor = isPrimary
        ? colorScheme.primaryContainer
        : colorScheme.tertiaryContainer;
    final fgColor = isPrimary
        ? colorScheme.onPrimaryContainer
        : colorScheme.onTertiaryContainer;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text('$label: ',
              style: TextStyle(
                  fontSize: 11, fontWeight: FontWeight.w600, color: fgColor)),
          Text('$value/100',
              style: TextStyle(
                  fontSize: 11, fontWeight: FontWeight.w800, color: fgColor)),
        ],
      ),
    );
  }
}

// ── Non-equity guidance card ────────────────────────────────────────────────

class _NonEquityCard extends StatelessWidget {
  final NonEquityGuidance guidance;

  const _NonEquityCard({required this.guidance});

  IconData _assetIcon() {
    if (guidance.assetClass.contains('Debt') ||
        guidance.assetClass.contains('Fixed')) {
      return Icons.account_balance;
    }
    if (guidance.assetClass.contains('Gold') ||
        guidance.assetClass.contains('Commodity')) {
      return Icons.diamond;
    }
    return Icons.savings;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isZero = guidance.monthlyAmount <= 0;
    final illustrativeAmt = 10000.0 * guidance.weightPct / 100.0;
    final amountStr = isZero
        ? '₹${illustrativeAmt.toStringAsFixed(0)} / ₹10K'
        : '₹${guidance.monthlyAmount.toStringAsFixed(0)}';

    return Card(
      child: ListTile(
        leading: Icon(_assetIcon(), color: theme.colorScheme.tertiary),
        title: Text(guidance.assetClass),
        subtitle: Text(guidance.description,
            maxLines: 2, overflow: TextOverflow.ellipsis),
        trailing: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Text(amountStr,
                style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: theme.colorScheme.onSurface)),
            Text('${guidance.weightPct.toStringAsFixed(1)}%',
                style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                    fontWeight: FontWeight.w600)),
          ],
        ),
      ),
    );
  }
}

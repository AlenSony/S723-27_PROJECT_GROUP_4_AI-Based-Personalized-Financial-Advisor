/// Main Investment Analysis & Stock Discovery screen.
///
/// Sections:
///   1. Market overview card (benchmark, scan metadata)
///   2. Search + filter bar
///   3. Candidate list (scrollable cards)
///
/// Navigation:
///   - Tap a candidate card → /analysis/:symbol (detail page)
///   - Select up to 3 → Compare button appears → /analysis/compare

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../../core/constants/app_colors.dart';
import '../../../data/models/market_analysis.dart';
import '../providers/market_analysis_provider.dart';
import '../widgets/analysis_widgets.dart';

class AnalysisScreen extends ConsumerStatefulWidget {
  const AnalysisScreen({super.key});

  @override
  ConsumerState<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends ConsumerState<AnalysisScreen> {
  final _searchController = TextEditingController();
  String? _sectorFilter;
  String? _riskFilter;
  String _sortBy = 'opportunity_score';

  static const _riskOptions = [
    ('All Risk Levels', null),
    ('Low', 'low'),
    ('Moderate', 'moderate'),
    ('High', 'high'),
    ('Very High', 'very_high'),
  ];

  static const _sortOptions = [
    ('Best Score', 'opportunity_score'),
    ('Price Change', 'price_change_pct'),
    ('Symbol A–Z', 'symbol'),
  ];

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  void _updateFilters() {
    ref.read(candidateFiltersProvider.notifier).state = CandidateFilters(
      search: _searchController.text,
      sector: _sectorFilter,
      riskLevel: _riskFilter,
      sortBy: _sortBy,
    );
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final overviewAsync = ref.watch(marketOverviewProvider);
    final candidatesAsync = ref.watch(candidatesProvider);
    final comparison = ref.watch(comparisonProvider);
    final isRefreshing = ref.watch(marketRefreshProvider);
    Future<void> refresh() => refreshMarketView(context, ref, () async {
          await Future.wait([
            ref.read(marketOverviewProvider.future),
            ref.read(candidatesProvider.future),
          ]);
        });

    return Scaffold(
      backgroundColor: Theme.of(context).colorScheme.surface,
      appBar: AppBar(
        title: Text(
          'Stock Discovery',
          style: textTheme.headlineSmall?.copyWith(
            fontWeight: FontWeight.w800,
            letterSpacing: -0.5,
          ),
        ),
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        actions: [
          if (comparison.selectedSymbols.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: TextButton.icon(
                onPressed: () => context.pushNamed('tickerComparison'),
                icon: const Icon(Icons.compare_arrows_rounded, size: 18),
                label: Text(
                  'Compare (${comparison.selectedSymbols.length})',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                style: TextButton.styleFrom(
                  foregroundColor: AppColors.primary,
                ),
              ),
            ),
          Padding(
            padding: const EdgeInsets.only(right: 4),
            child: TextButton.icon(
              onPressed: () => context.pushNamed('recommendations'),
              icon: const Icon(Icons.auto_awesome_rounded, size: 18),
              label: const Text(
                'For You',
                style: TextStyle(fontWeight: FontWeight.w700),
              ),
              style: TextButton.styleFrom(
                foregroundColor: AppColors.primary,
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: IconButton(
              icon: MarketRefreshIcon(isRefreshing: isRefreshing),
              tooltip: isRefreshing
                  ? 'Refreshing market data'
                  : 'Refresh analysis',
              onPressed: isRefreshing ? null : refresh,
            ),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: refresh,
        child: CustomScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          slivers: [
          // ── Demo mode banner ─────────────────────────────────────────────
          SliverToBoxAdapter(
            child: overviewAsync.when(
              data: (ov) => ov.isDemoMode ? const DemoModeBanner() : const SizedBox.shrink(),
              loading: () => const SizedBox.shrink(),
              error: (_, __) => const SizedBox.shrink(),
            ),
          ),

          // ── Market overview card ─────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
              child: overviewAsync.when(
                data: (ov) => _MarketOverviewCard(overview: ov),
                loading: () => _OverviewSkeleton(),
                error: (e, _) => _OverviewErrorCard(
                  onRetry: () => ref.invalidate(marketOverviewProvider),
                ),
              ),
            ),
          ),

          // ── Disclaimer ────────────────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                decoration: BoxDecoration(
                  color: Colors.blue.shade50,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: Colors.blue.shade100),
                ),
                child: Row(
                  children: [
                    Icon(Icons.info_outline_rounded,
                        size: 16, color: Colors.blue.shade700),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'For informational purposes only — not financial advice. '
                        'Scores reflect technical signals, not future performance.',
                        style: TextStyle(
                            fontSize: 11,
                            color: Colors.blue.shade800,
                            height: 1.4),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),

          // ── Search & Filters ─────────────────────────────────────────────
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
              child: Column(
                children: [
                  // Search field
                  TextField(
                    controller: _searchController,
                    onChanged: (_) => _updateFilters(),
                    decoration: InputDecoration(
                      hintText: 'Search by symbol or name…',
                      prefixIcon: const Icon(Icons.search_rounded, size: 20),
                      suffixIcon: _searchController.text.isNotEmpty
                          ? IconButton(
                              icon: const Icon(Icons.clear_rounded, size: 18),
                              onPressed: () {
                                _searchController.clear();
                                _updateFilters();
                              },
                            )
                          : null,
                      contentPadding: const EdgeInsets.symmetric(
                          horizontal: 16, vertical: 12),
                      filled: true,
                      fillColor: Theme.of(context).colorScheme.surfaceContainerLow,
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide:
                            const BorderSide(color: AppColors.borderLight),
                      ),
                      enabledBorder: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide:
                            const BorderSide(color: AppColors.borderLight),
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  // Filter row
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        _FilterChip(
                          label: 'Risk: ${_riskFilter ?? 'All'}',
                          active: _riskFilter != null,
                          onTap: () => _showRiskFilterSheet(),
                        ),
                        const SizedBox(width: 8),
                        _FilterChip(
                          label: 'Sort: ${_currentSortLabel()}',
                          active: true,
                          onTap: () => _showSortSheet(),
                        ),
                        if (_riskFilter != null || _sectorFilter != null) ...[
                          const SizedBox(width: 8),
                          ActionChip(
                            label: const Text('Clear filters',
                                style: TextStyle(fontSize: 12)),
                            onPressed: () {
                              setState(() {
                                _riskFilter = null;
                                _sectorFilter = null;
                              });
                              _updateFilters();
                            },
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),

          // ── Candidates count header ──────────────────────────────────────
          SliverToBoxAdapter(
            child: candidatesAsync.maybeWhen(
              data: (resp) => Padding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      '${resp.total} candidate${resp.total == 1 ? '' : 's'}',
                      style: textTheme.labelMedium?.copyWith(
                          color: AppColors.textMuted,
                          fontWeight: FontWeight.w600),
                    ),
                    if (comparison.selectedSymbols.isNotEmpty)
                      Text(
                        '${comparison.selectedSymbols.length}/3 selected',
                        style: textTheme.labelMedium?.copyWith(
                            color: AppColors.primary,
                            fontWeight: FontWeight.w600),
                      ),
                  ],
                ),
              ),
              orElse: () => const SizedBox.shrink(),
            ),
          ),

          // ── Candidates list ──────────────────────────────────────────────
          candidatesAsync.when(
            loading: () => SliverList(
              delegate: SliverChildBuilderDelegate(
                (_, __) => const _CandidateSkeleton(),
                childCount: 6,
              ),
            ),
            error: (e, _) => SliverToBoxAdapter(
              child: AnalysisErrorState(
                error: e,
                onRetry: () => ref.invalidate(candidatesProvider),
              ),
            ),
            data: (resp) {
              if (resp.candidates.isEmpty) {
                return SliverToBoxAdapter(
                  child: AnalysisEmptyState(
                    message: 'No candidates match your filters.',
                    subMessage: 'Try clearing filters or refreshing the data.',
                    onRetry: () {
                      setState(() {
                        _riskFilter = null;
                        _sectorFilter = null;
                        _searchController.clear();
                      });
                      _updateFilters();
                    },
                  ),
                );
              }
              return SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 80),
                sliver: SliverList(
                  delegate: SliverChildBuilderDelegate(
                    (ctx, i) {
                      final c = resp.candidates[i];
                      final isSelected = ref
                          .read(comparisonProvider.notifier)
                          .isSelected(c.symbol);
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: _CandidateCard(
                          candidate: c,
                          isSelected: isSelected,
                          onTap: () =>
                              context.pushNamed('tickerDetail',
                                  pathParameters: {'symbol': c.symbol}),
                          onToggleCompare: () => ref
                              .read(comparisonProvider.notifier)
                              .toggleSymbol(c.symbol),
                          canAddMore: comparison.canAdd || isSelected,
                        ),
                      );
                    },
                    childCount: resp.candidates.length,
                  ),
                ),
              );
            },
          ),
        ],
        ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => context.pushNamed('recommendations'),
        icon: const Icon(Icons.auto_awesome_rounded),
        label: const Text('My Strategy'),
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
      ),
    );
  }

  String _currentSortLabel() {
    return _sortOptions.firstWhere((o) => o.$2 == _sortBy).$1;
  }

  void _showRiskFilterSheet() {
    showModalBottomSheet(
      context: context,
      builder: (_) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: _riskOptions
              .map((opt) => ListTile(
                    title: Text(opt.$1),
                    trailing: _riskFilter == opt.$2
                        ? const Icon(Icons.check_rounded,
                            color: AppColors.primary)
                        : null,
                    onTap: () {
                      setState(() => _riskFilter = opt.$2);
                      _updateFilters();
                      Navigator.pop(context);
                    },
                  ))
              .toList(),
        ),
      ),
    );
  }

  void _showSortSheet() {
    showModalBottomSheet(
      context: context,
      builder: (_) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: _sortOptions
              .map((opt) => ListTile(
                    title: Text(opt.$1),
                    trailing: _sortBy == opt.$2
                        ? const Icon(Icons.check_rounded,
                            color: AppColors.primary)
                        : null,
                    onTap: () {
                      setState(() => _sortBy = opt.$2);
                      _updateFilters();
                      Navigator.pop(context);
                    },
                  ))
              .toList(),
        ),
      ),
    );
  }
}

// ── Market overview card ───────────────────────────────────────────────────

class _MarketOverviewCard extends StatelessWidget {
  const _MarketOverviewCard({required this.overview});
  final MarketOverview overview;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final bench = overview.benchmark;

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: colorScheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: colorScheme.outlineVariant, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('Market Overview',
                  style: textTheme.titleMedium
                      ?.copyWith(fontWeight: FontWeight.w700)),
              AsOfStatusChip(
                timestamp: bench?.dataTimestamp ?? overview.lastScanAt,
                isDemoMode: overview.isDemoMode,
                isStale: overview.dataFreshness == 'stale',
              ),
            ],
          ),
          const SizedBox(height: 16),
          // Benchmark row
          if (bench != null) ...[
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(bench.name,
                          style: textTheme.bodySmall?.copyWith(
                              fontWeight: FontWeight.w600,
                              color: colorScheme.onSurfaceVariant)),
                      const SizedBox(height: 4),
                      bench.latestValue != null
                          ? Text(
                              NumberFormat('#,##,##0.00').format(bench.latestValue),
                              style: TextStyle(
                                  fontSize: 22,
                                  fontWeight: FontWeight.w800,
                                  color: colorScheme.onSurface,
                                  fontFeatures: AppColors.tabularFigures),
                            )
                          : const DataUnavailableChip(),
                    ],
                  ),
                ),
                if (bench.changePct != null)
                  PriceChangeWidget(
                    changePct: bench.changePct,
                    period: bench.changePeriod,
                    fontSize: 15,
                  ),
              ],
            ),
            const Divider(height: 24),
          ],
          // Stats row
          Row(
            children: [
              _StatCell(
                  label: 'Analysed',
                  value: '${overview.candidatesAnalyzed}'),
              _StatCell(
                  label: 'With Score',
                  value: '${overview.candidatesWithScores}'),
              _StatCell(
                  label: 'Market Regime',
                  value: overview.marketRegimeAvailable
                      ? (overview.marketRegime ?? 'N/A')
                      : 'Not assessed'),
            ],
          ),
          if (overview.lastScanAt != null) ...[
            const SizedBox(height: 10),
            Text(
              'Last updated: ${formatTimestamp(overview.lastScanAt)}',
              style: textTheme.bodySmall
                  ?.copyWith(color: colorScheme.onSurfaceVariant),
            ),
          ],
          // Warnings
          for (final w in overview.warnings.take(2))
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Row(
                children: [
                  Icon(Icons.info_outline_rounded,
                      size: 14, color: Colors.orange.shade700),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(w,
                        style: TextStyle(
                            fontSize: 11, color: Colors.orange.shade700)),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

class _StatCell extends StatelessWidget {
  const _StatCell({required this.label, required this.value});
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    return Expanded(
      child: Column(
        children: [
          Text(value,
              style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                  color: colorScheme.onSurface,
                  fontFeatures: AppColors.tabularFigures)),
          const SizedBox(height: 2),
          Text(label,
              style: TextStyle(
                  fontSize: 10,
                  color: colorScheme.onSurfaceVariant,
                  fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }
}

// ── Candidate card ─────────────────────────────────────────────────────────

class _CandidateCard extends StatelessWidget {
  const _CandidateCard({
    required this.candidate,
    required this.isSelected,
    required this.onTap,
    required this.onToggleCompare,
    required this.canAddMore,
  });
  final CandidateSummary candidate;
  final bool isSelected;
  final VoidCallback onTap;
  final VoidCallback onToggleCompare;
  final bool canAddMore;

  @override
  Widget build(BuildContext context) {
    final c = candidate;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final borderColor =
        isSelected ? colorScheme.primary : colorScheme.outlineVariant;

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: colorScheme.surfaceContainerLow,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: borderColor, width: isSelected ? 2 : 1),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Top row: symbol + name + score + compare toggle
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Symbol badge
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  decoration: BoxDecoration(
                    color: AppColors.primary.withOpacity(0.06),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    c.symbol.replaceAll('.NS', '').replaceAll('.BO', ''),
                    style: const TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w800,
                      color: AppColors.primary,
                      letterSpacing: 0.5,
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(c.name,
                          style: textTheme.titleSmall
                              ?.copyWith(fontWeight: FontWeight.w700),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis),
                      Text('${c.exchange} · ${c.currency}',
                          style: textTheme.bodySmall
                              ?.copyWith(color: AppColors.textMuted)),
                    ],
                  ),
                ),
                // Score gauge
                OpportunityScoreGauge(score: c.opportunityScore, size: 52),
              ],
            ),
            const SizedBox(height: 12),
            // Price row
            Row(
              children: [
                if (c.latestPrice != null)
                  Text(
                    c.currency == 'INR'
                        ? '₹${NumberFormat('#,##,##0.00').format(c.latestPrice)}'
                        : NumberFormat.currency(symbol: '${c.currency} ')
                            .format(c.latestPrice),
                    style: TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w800,
                      color: colorScheme.onSurface,
                      fontFeatures: AppColors.tabularFigures,
                    ),
                  )
                else
                  const DataUnavailableChip(),
                const SizedBox(width: 10),
                PriceChangeWidget(
                  changePct: c.priceChangePct,
                  period: c.priceChangePeriod,
                  fontSize: 13,
                ),
                const Spacer(),
                RiskLevelChip(c.riskLevel),
              ],
            ),
            // Sector
            if (c.sector != null) ...[
              const SizedBox(height: 6),
              Text(c.sector!,
                  style: textTheme.bodySmall
                      ?.copyWith(color: AppColors.textMuted)),
            ],
            // Key signals
            if (c.keySignals.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: c.keySignals
                    .map((s) => Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: AppColors.backgroundLight,
                            borderRadius: BorderRadius.circular(6),
                            border:
                                Border.all(color: AppColors.borderLight),
                          ),
                          child: Text(s,
                              style: const TextStyle(
                                  fontSize: 10,
                                  color: AppColors.textSecondary)),
                        ))
                    .toList(),
              ),
            ],
            // Bottom row: data quality + compare toggle
            const SizedBox(height: 10),
            Row(
              children: [
                DataQualityBadge(c.dataQuality),
                const Spacer(),
                // Compare toggle
                if (canAddMore || isSelected)
                  GestureDetector(
                    onTap: onToggleCompare,
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 150),
                      padding: const EdgeInsets.symmetric(
                          horizontal: 10, vertical: 5),
                      decoration: BoxDecoration(
                        color: isSelected
                            ? AppColors.primary
                            : Colors.transparent,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(
                          color: isSelected
                              ? AppColors.primary
                              : Colors.grey.shade300,
                        ),
                      ),
                      child: Text(
                        isSelected ? '✓ Selected' : '+ Compare',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                          color: isSelected ? Colors.white : AppColors.textMuted,
                        ),
                      ),
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

// ── Skeleton loaders ────────────────────────────────────────────────────────

class _OverviewSkeleton extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container(
      height: 130,
      decoration: BoxDecoration(
        color: AppColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(20),
      ),
      child: const Center(
        child: CircularProgressIndicator(
            strokeWidth: 2, color: AppColors.primary),
      ),
    );
  }
}

class _OverviewErrorCard extends StatelessWidget {
  const _OverviewErrorCard({required this.onRetry});
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.errorSubtle,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AppColors.error.withOpacity(0.2)),
      ),
      child: Row(
        children: [
          const Icon(Icons.warning_amber_rounded,
              color: AppColors.error, size: 24),
          const SizedBox(width: 12),
          const Expanded(
            child: Text(
              'Could not load market overview.',
              style: TextStyle(color: AppColors.error, fontSize: 14),
            ),
          ),
          TextButton(
            onPressed: onRetry,
            child: const Text('Retry'),
          ),
        ],
      ),
    );
  }
}

class _CandidateSkeleton extends StatelessWidget {
  const _CandidateSkeleton();

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 10),
      child: Container(
        height: 140,
        decoration: BoxDecoration(
          color: AppColors.surfaceSubtle,
          borderRadius: BorderRadius.circular(16),
        ),
      ),
    );
  }
}

// ── Filter chip helper ─────────────────────────────────────────────────────

class _FilterChip extends StatelessWidget {
  const _FilterChip({
    required this.label,
    required this.active,
    required this.onTap,
  });
  final String label;
  final bool active;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          color: active
              ? Theme.of(context).colorScheme.primaryContainer
              : Theme.of(context).colorScheme.surfaceContainerLow,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: active
                ? Theme.of(context).colorScheme.primary
                : Theme.of(context).colorScheme.outlineVariant,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              label,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: active ? AppColors.primary : AppColors.textSecondary,
              ),
            ),
            const SizedBox(width: 4),
            Icon(Icons.keyboard_arrow_down_rounded,
                size: 14,
                color: active ? AppColors.primary : AppColors.textMuted),
          ],
        ),
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/section_frame.dart';
import '../../../data/models/market_analysis.dart';
import '../../auth/providers/auth_provider.dart';
import '../providers/market_analysis_provider.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/investment_ui.dart';
import '../widgets/stock_watchlist_view.dart';

class AnalysisScreen extends ConsumerStatefulWidget {
  const AnalysisScreen({super.key, this.initialWatchlist = false});
  final bool initialWatchlist;
  @override
  ConsumerState<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends ConsumerState<AnalysisScreen> {
  late final TextEditingController _searchController;
  late bool _showWatchlist = widget.initialWatchlist;
  String? _updatingSymbol;
  static const _riskOptions = [
    ('All risk levels', null),
    ('Low risk', 'low'),
    ('Moderate risk', 'moderate'),
    ('High risk', 'high'),
    ('Very high risk', 'very_high'),
  ];
  static const _sortOptions = [
    ('Best score', 'opportunity_score'),
    ('Price change', 'price_change_pct'),
    ('Symbol A–Z', 'symbol'),
  ];

  @override
  void initState() {
    super.initState();
    _searchController =
        TextEditingController(text: ref.read(candidateFiltersProvider).search);
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  void _clearFilters() {
    _searchController.clear();
    ref.read(candidateFiltersProvider.notifier).state =
        const CandidateFilters();
  }

  Future<void> _setWatched(String symbol, {required bool watched}) async {
    if (_updatingSymbol != null) return;
    setState(() => _updatingSymbol = symbol);
    try {
      await ref
          .read(marketAnalysisRepositoryProvider)
          .setWatched(symbol, watched: watched);
      if (!mounted) return;
      try {
        ref.invalidate(watchlistProvider);
        if (!watched) ref.invalidate(priceAlertsProvider);
        await ref.read(watchlistProvider.future);
      } catch (_) {
        // The watchlist view exposes the reload error and a retry action.
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(
          watched
              ? 'Could not save $symbol. Try again.'
              : 'Could not remove $symbol. Try again.',
        )));
      }
    } finally {
      if (mounted) setState(() => _updatingSymbol = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final overview = ref.watch(marketOverviewProvider);
    final candidates = ref.watch(candidatesProvider);
    final comparison = ref.watch(comparisonProvider);
    final filters = ref.watch(candidateFiltersProvider);
    final refreshing = ref.watch(marketRefreshProvider);
    final signedIn = ref.watch(authSessionTokenProvider) != null;
    final watchlist = ref.watch(watchlistProvider);
    final watchedSymbols = {
      if (!watchlist.isReloading)
        for (final stock
            in watchlist.valueOrNull?.stocks ?? <CandidateSummary>[])
          stock.symbol,
    };
    final hasFilters = filters.search.isNotEmpty ||
        filters.riskLevel != null ||
        filters.sector != null ||
        filters.sortBy != 'opportunity_score';
    Future<void> refresh() => refreshMarketView(context, ref, () async {
          if (_showWatchlist) {
            await ref.read(watchlistProvider.future);
            return;
          }
          await Future.wait([
            ref.read(marketOverviewProvider.future),
            ref.read(candidatesProvider.future),
          ]);
        });

    return SectionFrame(
      title: 'Stocks',
      eyebrow: 'Discover & compare',
      description: 'Find the companies worth a closer look.',
      actions: [
        OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
                minimumSize: const Size(48, 48), shape: const StadiumBorder()),
            onPressed: () => context.pushNamed('recommendations'),
            icon: const Icon(Icons.tune_rounded, size: 18),
            label: const Text('For you')),
        IconButton(
            onPressed: refreshing ? null : refresh,
            tooltip: refreshing ? 'Refreshing market data' : 'Refresh analysis',
            icon: MarketRefreshIcon(isRefreshing: refreshing)),
      ],
      child: Column(children: [
        Align(
          alignment: Alignment.centerLeft,
          child: Padding(
            padding: EdgeInsets.fromLTRB(
                MediaQuery.sizeOf(context).width < 600 ? 20 : 36, 0, 20, 20),
            child: SegmentedButton<bool>(
              showSelectedIcon: false,
              segments: const [
                ButtonSegment(value: false, label: Text('Discover')),
                ButtonSegment(value: true, label: Text('Watchlist')),
              ],
              selected: {_showWatchlist},
              onSelectionChanged: (selection) {
                FocusScope.of(context).unfocus();
                setState(() => _showWatchlist = selection.single);
                if (_showWatchlist &&
                    !watchlist.isLoading &&
                    _updatingSymbol == null) {
                  ref.invalidate(watchlistProvider);
                }
              },
            ),
          ),
        ),
        Expanded(
            child: RefreshIndicator(
                onRefresh: refresh,
                child: LayoutBuilder(builder: (context, bounds) {
                  if (_showWatchlist) {
                    return StockWatchlistView(
                      watchlist: watchlist,
                      onRetry: () => ref.invalidate(watchlistProvider),
                      onDiscover: () => setState(() => _showWatchlist = false),
                      onRemove: _updatingSymbol == null
                          ? (symbol) => _setWatched(symbol, watched: false)
                          : null,
                      updatingSymbol: _updatingSymbol,
                    );
                  }
                  final inset = bounds.maxWidth < 600 ? 20.0 : 36.0;
                  return CustomScrollView(
                      key: const PageStorageKey('stock-discovery'),
                      physics: const AlwaysScrollableScrollPhysics(),
                      slivers: [
                        SliverPadding(
                            padding: EdgeInsets.symmetric(horizontal: inset),
                            sliver: SliverToBoxAdapter(
                                child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.stretch,
                                    children: [
                                  if ((overview.valueOrNull?.isDemoMode ??
                                          false) ||
                                      (candidates.valueOrNull?.isDemoMode ??
                                          false)) ...[
                                    const DemoModeBanner(),
                                    const SizedBox(height: 16),
                                  ],
                                  overview.when(
                                      data: (data) =>
                                          _MarketOverview(overview: data),
                                      loading: () => const SizedBox(
                                          height: 180,
                                          child: InvestmentLoading()),
                                      error: (error, _) => InvestmentPanel(
                                              child: Column(
                                                  crossAxisAlignment:
                                                      CrossAxisAlignment.start,
                                                  children: [
                                                const Text(
                                                    'Market overview could not be loaded.'),
                                                TextButton(
                                                    onPressed: () => ref.invalidate(
                                                        marketOverviewProvider),
                                                    child: const Text(
                                                        'Retry overview')),
                                              ]))),
                                  const SizedBox(height: 32),
                                  const InvestmentHeading('Stock discovery',
                                      subtitle:
                                          'Explore signals, assess risk, compare your shortlist.'),
                                  const SizedBox(height: 20),
                                  TextField(
                                      controller: _searchController,
                                      onChanged: (value) => ref
                                              .read(candidateFiltersProvider
                                                  .notifier)
                                              .state =
                                          filters.copyWith(
                                              search: value, offset: 0),
                                      decoration: InputDecoration(
                                        hintText: 'Search company or symbol',
                                        prefixIcon:
                                            const Icon(Icons.search_rounded),
                                        suffixIcon: filters.search.isEmpty
                                            ? null
                                            : IconButton(
                                                tooltip: 'Clear search',
                                                icon: const Icon(
                                                    Icons.close_rounded),
                                                onPressed: () {
                                                  _searchController.clear();
                                                  ref
                                                          .read(
                                                              candidateFiltersProvider
                                                                  .notifier)
                                                          .state =
                                                      filters.copyWith(
                                                          search: '',
                                                          offset: 0);
                                                }),
                                      )),
                                  const SizedBox(height: 12),
                                  Wrap(
                                      spacing: 10,
                                      runSpacing: 10,
                                      crossAxisAlignment:
                                          WrapCrossAlignment.center,
                                      children: [
                                        PopupMenuButton<String>(
                                            tooltip: 'Filter by risk',
                                            initialValue:
                                                filters.riskLevel ?? 'all',
                                            onSelected: (value) => ref
                                                    .read(candidateFiltersProvider
                                                        .notifier)
                                                    .state =
                                                filters.copyWith(
                                                    riskLevel: value == 'all'
                                                        ? null
                                                        : value,
                                                    offset: 0),
                                            itemBuilder: (_) => [
                                                  for (final option
                                                      in _riskOptions)
                                                    CheckedPopupMenuItem(
                                                        value:
                                                            option.$2 ?? 'all',
                                                        checked: option.$2 ==
                                                            filters.riskLevel,
                                                        child: Text(option.$1))
                                                ],
                                            child: _ToolbarLabel(
                                                label: _riskOptions
                                                    .firstWhere(
                                                        (o) =>
                                                            o.$2 ==
                                                            filters.riskLevel,
                                                        orElse: () => _riskOptions.first)
                                                    .$1,
                                                icon: Icons.tune_rounded)),
                                        PopupMenuButton<String>(
                                            tooltip: 'Sort stocks',
                                            initialValue: filters.sortBy,
                                            onSelected: (value) => ref
                                                    .read(
                                                        candidateFiltersProvider
                                                            .notifier)
                                                    .state =
                                                filters.copyWith(
                                                    sortBy: value, offset: 0),
                                            itemBuilder: (_) => [
                                                  for (final option
                                                      in _sortOptions)
                                                    CheckedPopupMenuItem(
                                                        value: option.$2,
                                                        checked: option.$2 ==
                                                            filters.sortBy,
                                                        child: Text(option.$1))
                                                ],
                                            child: _ToolbarLabel(
                                                label: _sortOptions
                                                    .firstWhere(
                                                        (o) =>
                                                            o.$2 ==
                                                            filters.sortBy,
                                                        orElse: () =>
                                                            _sortOptions.first)
                                                    .$1,
                                                icon: Icons.sort_rounded)),
                                        if (hasFilters)
                                          TextButton(
                                              onPressed: _clearFilters,
                                              child:
                                                  const Text('Reset filters')),
                                      ]),
                                  const SizedBox(height: 22),
                                  candidates.maybeWhen(
                                      data: (data) => Column(
                                              crossAxisAlignment:
                                                  CrossAxisAlignment.start,
                                              children: [
                                                Text(
                                                    'Showing ${data.candidates.length} of ${data.total} stocks',
                                                    style: Theme.of(context)
                                                        .textTheme
                                                        .bodySmall),
                                                for (final warning
                                                    in data.warnings) ...[
                                                  const SizedBox(height: 8),
                                                  Text(warning),
                                                ],
                                              ]),
                                      orElse: () => const SizedBox.shrink()),
                                  const SizedBox(height: 12),
                                ]))),
                        candidates.when(
                            loading: () => const SliverToBoxAdapter(
                                child: SizedBox(
                                    height: 360, child: InvestmentLoading())),
                            error: (error, _) => SliverToBoxAdapter(
                                child: AnalysisErrorState(
                                    error: error,
                                    onRetry: () =>
                                        ref.invalidate(candidatesProvider))),
                            data: (data) {
                              if (data.candidates.isEmpty) {
                                return SliverToBoxAdapter(
                                    child: AnalysisEmptyState(
                                        message: 'No stocks found',
                                        subMessage: hasFilters
                                            ? 'Try a different search or reset your filters.'
                                            : 'Refresh market data to load the latest available stocks.',
                                        onRetry: hasFilters
                                            ? _clearFilters
                                            : refresh));
                              }
                              return SliverPadding(
                                  padding:
                                      EdgeInsets.symmetric(horizontal: inset),
                                  sliver: SliverList(
                                      delegate: SliverChildBuilderDelegate(
                                          (context, index) {
                                    final stock = data.candidates[index];
                                    final selected = comparison.selectedSymbols
                                        .contains(stock.symbol);
                                    final saved =
                                        watchedSymbols.contains(stock.symbol);
                                    return Padding(
                                        padding:
                                            const EdgeInsets.only(bottom: 12),
                                        child: _StockRow(
                                            stock: stock,
                                            watchlistAction: signedIn
                                                ? WatchlistButton(
                                                    symbol: stock.symbol,
                                                    saved: saved,
                                                    pending: _updatingSymbol ==
                                                        stock.symbol,
                                                    onPressed: _updatingSymbol !=
                                                                null ||
                                                            watchlist
                                                                .isLoading ||
                                                            watchlist.hasError
                                                        ? null
                                                        : () => _setWatched(
                                                            stock.symbol,
                                                            watched: !saved),
                                                  )
                                                : null,
                                            selected: selected,
                                            canSelect:
                                                selected || comparison.canAdd,
                                            onCompare: () => ref
                                                .read(
                                                    comparisonProvider.notifier)
                                                .toggleSymbol(stock.symbol),
                                            onOpen: () => context.pushNamed(
                                                    'tickerDetail',
                                                    pathParameters: {
                                                      'symbol': stock.symbol
                                                    })));
                                  }, childCount: data.candidates.length)));
                            }),
                        SliverPadding(
                            padding: EdgeInsets.fromLTRB(inset, 12, inset, 36),
                            sliver: SliverToBoxAdapter(
                                child: Text(
                                    'For informational purposes only. Scores reflect technical signals, not future performance.',
                                    style: Theme.of(context)
                                        .textTheme
                                        .bodySmall))),
                      ]);
                }))),
        if (!_showWatchlist && comparison.selectedSymbols.isNotEmpty)
          _ComparisonTray(comparison: comparison),
      ]),
    );
  }
}

class _ToolbarLabel extends StatelessWidget {
  const _ToolbarLabel({required this.label, required this.icon});
  final String label;
  final IconData icon;
  @override
  Widget build(BuildContext context) => Container(
      constraints: const BoxConstraints(minHeight: 48),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: BoxDecoration(
          color: Theme.of(context).colorScheme.surface,
          border:
              Border.all(color: Theme.of(context).colorScheme.outlineVariant),
          borderRadius: BorderRadius.circular(12)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 18),
        const SizedBox(width: 10),
        Flexible(child: Text(label)),
        const SizedBox(width: 10),
        const Icon(Icons.expand_more_rounded, size: 18),
      ]));
}

class _MarketOverview extends StatelessWidget {
  const _MarketOverview({required this.overview});
  final MarketOverview overview;

  @override
  Widget build(BuildContext context) {
    final benchmark = overview.benchmark;
    return InvestmentPanel(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      InvestmentHeading('Market overview',
          trailing: AsOfStatusChip(
              timestamp: benchmark?.dataTimestamp ?? overview.lastScanAt,
              isDemoMode: overview.isDemoMode,
              isStale: overview.dataFreshness == 'stale')),
      const SizedBox(height: 24),
      SizedBox(
          width: double.infinity,
          child: Wrap(
              alignment: WrapAlignment.spaceBetween,
              spacing: 48,
              runSpacing: 24,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                InvestmentMetric(
                    benchmark?.name ?? 'Benchmark',
                    benchmark?.latestValue == null
                        ? 'Not available'
                        : NumberFormat('#,##0.00')
                            .format(benchmark!.latestValue),
                    large: true),
                if (benchmark?.changePct != null)
                  PriceChangeWidget(
                      changePct: benchmark!.changePct,
                      period: benchmark.changePeriod,
                      fontSize: 15),
                InvestmentMetric(
                    'Stocks analysed', '${overview.candidatesAnalyzed}'),
                InvestmentMetric(
                    'With a score', '${overview.candidatesWithScores}'),
                InvestmentMetric(
                    'Market regime',
                    overview.marketRegimeAvailable
                        ? overview.marketRegime ?? 'Not assessed'
                        : 'Not assessed'),
              ])),
      for (final note in overview.warnings) ...[
        const SizedBox(height: 14),
        Text(note, style: Theme.of(context).textTheme.bodySmall),
      ],
    ]));
  }
}

class _StockRow extends StatelessWidget {
  const _StockRow(
      {required this.stock,
      required this.selected,
      required this.canSelect,
      required this.onCompare,
      required this.onOpen,
      this.watchlistAction});
  final CandidateSummary stock;
  final bool selected, canSelect;
  final VoidCallback onCompare, onOpen;
  final Widget? watchlistAction;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final symbol = stock.symbol.replaceAll('.NS', '').replaceAll('.BO', '');
    return Material(
      color: selected
          ? theme.colorScheme.primary.withValues(alpha: .05)
          : theme.colorScheme.surface,
      shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: BorderSide(
              color: selected
                  ? theme.colorScheme.primary
                  : theme.colorScheme.outlineVariant)),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
          onTap: onOpen,
          child: Padding(
              padding: const EdgeInsets.all(24),
              child: LayoutBuilder(builder: (context, bounds) {
                final identity = Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                          width: 44,
                          height: 44,
                          alignment: Alignment.center,
                          decoration: BoxDecoration(
                              color: theme.colorScheme.primary
                                  .withValues(alpha: .08),
                              borderRadius: BorderRadius.circular(12)),
                          child: Text(
                              symbol.isEmpty
                                  ? '?'
                                  : symbol.substring(
                                      0, symbol.length < 2 ? 1 : 2),
                              style: TextStyle(
                                  fontWeight: FontWeight.w700,
                                  color: theme.colorScheme.primary))),
                      const SizedBox(width: 14),
                      Expanded(
                          child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                            Text(stock.name,
                                style: theme.textTheme.titleMedium
                                    ?.copyWith(fontWeight: FontWeight.w600)),
                            const SizedBox(height: 6),
                            Text(
                                [
                                  symbol,
                                  stock.exchange,
                                  if (stock.sector != null) stock.sector!
                                ].where((s) => s.isNotEmpty).join(' · '),
                                style: theme.textTheme.bodySmall),
                          ])),
                      if (watchlistAction != null) watchlistAction!,
                    ]);
                final price = Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                          stock.latestPrice == null
                              ? 'Price unavailable'
                              : investmentMoney(stock.latestPrice!,
                                  currency: stock.currency),
                          style: theme.textTheme.titleLarge?.copyWith(
                              fontWeight: FontWeight.w600,
                              fontFeatures: AppColors.tabularFigures)),
                      const SizedBox(height: 8),
                      PriceChangeWidget(
                          changePct: stock.priceChangePct,
                          period: stock.priceChangePeriod),
                    ]);
                final score = InvestmentMetric(
                    'Opportunity score',
                    stock.opportunityScore == null
                        ? 'N/A'
                        : '${stock.opportunityScore!.toStringAsFixed(0)}/100');
                return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (bounds.maxWidth >= 760)
                        Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(flex: 5, child: identity),
                              const SizedBox(width: 24),
                              Expanded(flex: 3, child: price),
                              const SizedBox(width: 24),
                              Expanded(flex: 2, child: score),
                            ])
                      else ...[
                        identity,
                        const SizedBox(height: 24),
                        Wrap(
                            spacing: 32,
                            runSpacing: 18,
                            children: [price, score]),
                      ],
                      if (stock.keySignals.isNotEmpty) ...[
                        const SizedBox(height: 18),
                        Text(stock.keySignals.join(' · '),
                            style: theme.textTheme.bodyMedium
                                ?.copyWith(height: 1.5)),
                      ],
                      for (final warning in stock.warnings) ...[
                        const SizedBox(height: 8),
                        Text(warning, style: theme.textTheme.bodySmall),
                      ],
                      const SizedBox(height: 16),
                      SizedBox(
                          width: double.infinity,
                          child: Wrap(
                              alignment: WrapAlignment.spaceBetween,
                              spacing: 18,
                              runSpacing: 12,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                Wrap(
                                    spacing: 10,
                                    runSpacing: 8,
                                    crossAxisAlignment:
                                        WrapCrossAlignment.center,
                                    children: [
                                      RiskLevelChip(stock.riskLevel),
                                      InvestmentTag(switch (stock.dataQuality) {
                                        'good' => 'Data complete',
                                        'partial' => 'Partial data',
                                        'stale' => 'Stale data',
                                        _ => 'Data unavailable',
                                      }),
                                    ]),
                                OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                        minimumSize: const Size(48, 48),
                                        padding: const EdgeInsets.symmetric(
                                            horizontal: 16)),
                                    onPressed: canSelect ? onCompare : null,
                                    icon: Icon(
                                        selected
                                            ? Icons.check_rounded
                                            : Icons.add_rounded,
                                        size: 16),
                                    label: Text(selected
                                        ? 'Selected'
                                        : canSelect
                                            ? 'Compare'
                                            : '3 selected')),
                              ])),
                    ]);
              }))),
    );
  }
}

class _ComparisonTray extends ConsumerWidget {
  const _ComparisonTray({required this.comparison});
  final ComparisonState comparison;
  @override
  Widget build(BuildContext context, WidgetRef ref) => Material(
      color: Theme.of(context).colorScheme.surface,
      child: Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
          decoration: BoxDecoration(
              border: Border(
                  top: BorderSide(
                      color: Theme.of(context).colorScheme.outlineVariant))),
          child: Wrap(
              spacing: 20,
              runSpacing: 12,
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(
                      comparison.canCompare
                          ? 'Your comparison shortlist'
                          : 'Select one more stock to compare',
                      style: Theme.of(context).textTheme.titleSmall),
                  const SizedBox(height: 8),
                  Wrap(spacing: 8, runSpacing: 8, children: [
                    for (final symbol in comparison.selectedSymbols)
                      InputChip(
                          label: Text(symbol),
                          deleteButtonTooltipMessage: 'Remove $symbol',
                          onDeleted: () => ref
                              .read(comparisonProvider.notifier)
                              .toggleSymbol(symbol)),
                  ]),
                ]),
                FilledButton.icon(
                    onPressed: comparison.canCompare
                        ? () => context.pushNamed('tickerComparison')
                        : null,
                    icon: const Icon(Icons.compare_arrows_rounded, size: 18),
                    label: Text(
                        'Compare (${comparison.selectedSymbols.length}/3)')),
              ])));
}

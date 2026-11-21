import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../data/models/market_analysis.dart';
import 'analysis_widgets.dart';
import 'investment_ui.dart';

class StockWatchlistView extends StatelessWidget {
  const StockWatchlistView({
    super.key,
    required this.watchlist,
    required this.onRetry,
    required this.onDiscover,
    required this.onRemove,
    required this.updatingSymbol,
  });

  final AsyncValue<WatchlistResponse> watchlist;
  final VoidCallback onRetry, onDiscover;
  final ValueChanged<String>? onRemove;
  final String? updatingSymbol;

  @override
  Widget build(BuildContext context) {
    return watchlist.when(
      loading: () => const InvestmentLoading(),
      error: (error, _) => AnalysisErrorState(error: error, onRetry: onRetry),
      data: (data) => LayoutBuilder(builder: (context, constraints) {
        final inset = constraints.maxWidth < 600 ? 20.0 : 36.0;
        return ListView.separated(
          key: const PageStorageKey('stock-watchlist'),
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(inset, 0, inset, 36),
          itemCount: data.stocks.length + 1,
          separatorBuilder: (_, __) => const SizedBox(height: 12),
          itemBuilder: (context, index) {
            if (index == 0) {
              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  InvestmentHeading(
                    'Saved stocks',
                    subtitle:
                        'Prices and changes from the latest available market snapshot.',
                    trailing: Text(
                      '${data.stocks.length} saved',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ),
                  if (data.isDemoMode) const DemoModeBanner(),
                  if (data.stocks.isEmpty) ...[
                    const SizedBox(height: 16),
                    InvestmentPanel(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const InvestmentHeading(
                            'Your watchlist is empty',
                            subtitle:
                                'Tap the bookmark on a stock to follow its price here.',
                          ),
                          const SizedBox(height: 16),
                          FilledButton.tonal(
                            onPressed: onDiscover,
                            child: const Text('Discover stocks'),
                          ),
                        ],
                      ),
                    ),
                  ],
                ],
              );
            }
            final stock = data.stocks[index - 1];
            return _SavedStockRow(
              stock: stock,
              action: WatchlistButton(
                symbol: stock.symbol,
                saved: true,
                pending: stock.symbol == updatingSymbol,
                onPressed:
                    onRemove == null ? null : () => onRemove!(stock.symbol),
              ),
            );
          },
        );
      }),
    );
  }
}

class WatchlistButton extends StatelessWidget {
  const WatchlistButton({
    super.key,
    required this.symbol,
    required this.saved,
    required this.pending,
    required this.onPressed,
  });

  final String symbol;
  final bool saved, pending;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) => IconButton(
        style: IconButton.styleFrom(minimumSize: const Size(48, 48)),
        isSelected: saved && !pending,
        tooltip: pending
            ? 'Updating watchlist for $symbol'
            : saved
                ? 'Remove $symbol from watchlist'
                : 'Save $symbol to watchlist',
        onPressed: onPressed,
        selectedIcon: const Icon(Icons.bookmark_rounded),
        icon: pending
            ? const SizedBox.square(
                dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
            : const Icon(Icons.bookmark_border_rounded),
      );
}

class _SavedStockRow extends StatelessWidget {
  const _SavedStockRow({required this.stock, required this.action});

  final CandidateSummary stock;
  final WatchlistButton action;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final identity = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(stock.name, style: theme.textTheme.titleMedium),
        if (stock.name != stock.symbol)
          Text(stock.symbol, style: theme.textTheme.bodySmall),
      ],
    );
    final quote = Wrap(
      spacing: 20,
      runSpacing: 10,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(
          stock.latestPrice == null
              ? 'Price unavailable'
              : investmentMoney(stock.latestPrice!, currency: stock.currency),
          style: theme.textTheme.titleMedium
              ?.copyWith(fontFeatures: AppColors.tabularFigures),
        ),
        if (stock.priceChangePct != null)
          PriceChangeWidget(
            changePct: stock.priceChangePct,
            period: stock.priceChangePeriod,
          )
        else
          Text('Change unavailable', style: theme.textTheme.bodySmall),
      ],
    );

    return InvestmentPanel(
      padding: 0,
      child: Row(
        children: [
          Expanded(
            child: InkWell(
              onTap: () => context.pushNamed(
                'tickerDetail',
                pathParameters: {'symbol': stock.symbol},
              ),
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 18, 8, 18),
                child: LayoutBuilder(builder: (context, constraints) {
                  final quoteDetails = Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      quote,
                      if (stock.latestPrice != null) ...[
                        const SizedBox(height: 6),
                        Text(
                          [
                            if (stock.dataQuality == 'stale') 'Stale quote',
                            if (stock.dataTimestamp != null)
                              'As of ${formatTimestamp(stock.dataTimestamp)}'
                            else
                              'Quote time unavailable',
                          ].join(' · '),
                          style: theme.textTheme.bodySmall,
                        ),
                      ],
                    ],
                  );
                  if (constraints.maxWidth >= 600) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(child: identity),
                        const SizedBox(width: 20),
                        Expanded(child: quoteDetails),
                      ],
                    );
                  }
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      identity,
                      const SizedBox(height: 12),
                      quoteDetails
                    ],
                  );
                }),
              ),
            ),
          ),
          Padding(padding: const EdgeInsets.only(right: 8), child: action),
        ],
      ),
    );
  }
}

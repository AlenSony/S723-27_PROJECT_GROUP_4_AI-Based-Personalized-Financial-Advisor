import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../data/models/market_analysis.dart';
import '../models/stock_price_alert.dart';
import '../providers/market_analysis_provider.dart';
import 'analysis_widgets.dart';
import 'investment_ui.dart';
import 'stock_price_alert_dialog.dart';

class StockWatchlistView extends ConsumerWidget {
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

  Future<void> _editAlert(
    BuildContext context,
    WidgetRef ref,
    CandidateSummary stock,
    StockPriceAlert? alert,
  ) async {
    final repository = ref.read(marketAnalysisRepositoryProvider);
    final changed = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => StockPriceAlertDialog(
        stock: stock,
        alert: alert,
        onSave: (direction, target, currency) => repository.savePriceAlert(
          stock.symbol,
          direction: direction,
          targetPrice: target,
          currency: currency,
        ),
        onRemove: () => repository.removePriceAlert(stock.symbol),
      ),
    );
    if (context.mounted && changed == true) ref.invalidate(priceAlertsProvider);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final alerts = ref.watch(priceAlertsProvider);
    final alertsBySymbol = {
      if (!alerts.isReloading)
        for (final alert in alerts.valueOrNull ?? <StockPriceAlert>[])
          alert.symbol: alert,
    };
    final triggeredCount =
        alertsBySymbol.values.where((alert) => alert.triggered).length;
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
                  if (data.isDemoMode) ...[
                    const DemoModeBanner(),
                    const SizedBox(height: 8),
                    const Text('Price alerts wait for live quotes.'),
                  ],
                  if (data.stocks.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    if (alerts.hasError)
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton.icon(
                          onPressed: () => ref.invalidate(priceAlertsProvider),
                          icon: const Icon(Icons.refresh_rounded, size: 18),
                          label: const Text('Retry loading price alerts'),
                        ),
                      )
                    else if (triggeredCount > 0)
                      Align(
                        alignment: Alignment.centerLeft,
                        child: InvestmentTag(
                          '$triggeredCount triggered',
                          icon: Icons.notifications_active_outlined,
                        ),
                      ),
                  ],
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
            final alert = alertsBySymbol[stock.symbol];
            return _SavedStockRow(
              stock: stock,
              alert: alert,
              onAlert: !alerts.isLoading &&
                      !alerts.hasError &&
                      updatingSymbol == null
                  ? () => _editAlert(context, ref, stock, alert)
                  : null,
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
  const _SavedStockRow({
    required this.stock,
    required this.action,
    required this.alert,
    required this.onAlert,
  });

  final CandidateSummary stock;
  final WatchlistButton action;
  final StockPriceAlert? alert;
  final VoidCallback? onAlert;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final alert = this.alert;
    final identity = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(stock.name, style: theme.textTheme.titleMedium),
        if (stock.name != stock.symbol)
          Text(stock.symbol, style: theme.textTheme.bodySmall),
        if (alert != null) ...[
          const SizedBox(height: 10),
          InvestmentTag(
            '${alert.triggered ? 'Triggered' : 'Alert'} · ${alert.direction.name} '
            '${investmentMoney(alert.targetPrice, currency: alert.currency)}',
            icon: alert.triggered
                ? Icons.notifications_active_outlined
                : Icons.notifications_outlined,
          ),
          if (alert.triggered && alert.triggeredPrice != null) ...[
            const SizedBox(height: 6),
            Text(
              '${investmentMoney(alert.triggeredPrice!, currency: alert.currency)} '
              'on ${formatTimestamp(alert.triggeredAt)}',
              style: theme.textTheme.bodySmall,
            ),
          ],
        ],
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
    final actions = Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        IconButton(
          style: IconButton.styleFrom(minimumSize: const Size(48, 48)),
          tooltip: alert == null
              ? 'Set price alert for ${stock.symbol}'
              : 'Manage price alert for ${stock.symbol}',
          icon: Icon(alert == null
              ? Icons.add_alert_outlined
              : Icons.notifications_active_outlined),
          onPressed: onAlert,
        ),
        action,
      ],
    );
    return InvestmentPanel(
      padding: 0,
      child: InkWell(
        onTap: () => context.pushNamed(
          'tickerDetail',
          pathParameters: {'symbol': stock.symbol},
        ),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 14, 12, 18),
          child: LayoutBuilder(builder: (context, constraints) {
            if (constraints.maxWidth >= 660) {
              return Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: identity),
                  const SizedBox(width: 20),
                  Expanded(child: quoteDetails),
                  actions,
                ],
              );
            }
            return Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [Expanded(child: identity), actions],
                ),
                const SizedBox(height: 12),
                quoteDetails,
              ],
            );
          }),
        ),
      ),
    );
  }
}

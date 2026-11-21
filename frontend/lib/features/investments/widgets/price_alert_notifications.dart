import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../auth/providers/auth_provider.dart';
import '../models/stock_price_alert.dart';
import '../providers/market_analysis_provider.dart';
import 'investment_ui.dart';

/// Delivers server-recorded price alerts while the app is in the foreground.
class PriceAlertNotifications extends ConsumerStatefulWidget {
  const PriceAlertNotifications({
    super.key,
    required this.child,
    required this.messengerKey,
    required this.onView,
  });

  final Widget child;
  final GlobalKey<ScaffoldMessengerState> messengerKey;
  final ValueChanged<StockPriceAlert> onView;

  @override
  ConsumerState<PriceAlertNotifications> createState() =>
      _PriceAlertNotificationsState();
}

class _PriceAlertNotificationsState
    extends ConsumerState<PriceAlertNotifications> {
  final _announced = <String>{};
  late final AppLifecycleListener _lifecycle;
  late final Timer _timer;
  ScaffoldFeatureController<SnackBar, SnackBarClosedReason>? _notification;

  bool get _isForeground =>
      WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed;

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _poll);
    _timer = Timer.periodic(const Duration(minutes: 1), (_) {
      if (_isForeground) _poll();
    });
  }

  void _poll() {
    if (ref.read(authSessionTokenProvider) != null &&
        !ref.read(priceAlertsProvider).isLoading) {
      ref.invalidate(priceAlertsProvider);
    }
  }

  void _announce(List<StockPriceAlert> alerts) {
    if (!_isForeground) return;
    final newAlerts = alerts
        .where((alert) =>
            alert.triggered && !alert.seen && !_announced.contains(alert.id))
        .toList();
    if (newAlerts.isEmpty) return;
    final session = ref.read(authSessionTokenProvider);
    if (session == null) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted ||
          !_isForeground ||
          ref.read(authSessionTokenProvider) != session) {
        return;
      }
      final messenger = widget.messengerKey.currentState;
      if (messenger == null) return;
      final pending =
          newAlerts.where((alert) => _announced.add(alert.id)).toList();
      if (pending.isEmpty) return;
      final first = pending.first;
      final target =
          investmentMoney(first.targetPrice, currency: first.currency);
      _notification = messenger.showSnackBar(SnackBar(
        content: Text(pending.length == 1
            ? '${first.symbol} went ${first.direction.name} $target.'
            : '${pending.length} watchlist price alerts triggered.'),
        action: SnackBarAction(
            label: 'View',
            onPressed: () {
              if (!mounted || ref.read(authSessionTokenProvider) != session) {
                return;
              }
              widget.onView(first);
              unawaited(_markSeen(pending, session));
            }),
      ));
    });
    WidgetsBinding.instance.ensureVisualUpdate();
  }

  Future<void> _markSeen(List<StockPriceAlert> alerts, String session) async {
    try {
      final repository = ref.read(marketAnalysisRepositoryProvider);
      await Future.wait(alerts.map(repository.markPriceAlertSeen));
      if (mounted && ref.read(authSessionTokenProvider) == session) {
        ref.invalidate(priceAlertsProvider);
      }
    } catch (_) {
      // The triggered alerts remain visible in the watchlist.
    }
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(authSessionTokenProvider, (_, __) {
      _announced.clear();
      // Remove any queued content from the previous account.
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && _notification != null) {
          widget.messengerKey.currentState?.clearSnackBars();
          _notification = null;
        }
      });
    });
    if (ref.watch(authSessionTokenProvider) != null) {
      ref.listen(priceAlertsProvider, (_, next) {
        if (next is AsyncData<List<StockPriceAlert>>) _announce(next.value);
      });
    }
    return widget.child;
  }

  @override
  void dispose() {
    _timer.cancel();
    _lifecycle.dispose();
    super.dispose();
  }
}

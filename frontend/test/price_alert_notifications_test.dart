import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/models/stock_price_alert.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/repositories/market_analysis_repository.dart';
import 'package:frontend/features/investments/widgets/price_alert_notifications.dart';

class _AlertsRepository extends MarketAnalysisRepository {
  StockPriceAlert? alert;
  final seen = <String>[];

  @override
  Future<List<StockPriceAlert>> fetchPriceAlerts() async =>
      alert == null ? [] : [alert!];

  @override
  Future<void> markPriceAlertSeen(StockPriceAlert alert) async {
    seen.add(alert.id);
  }
}

void main() {
  testWidgets('foreground alerts link to the watchlist and are not repeated',
      (tester) async {
    final repository = _AlertsRepository();
    final messengerKey = GlobalKey<ScaffoldMessengerState>();
    StockPriceAlert? opened;
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpWidget(ProviderScope(
      overrides: [
        authSessionTokenProvider.overrideWith((ref) => 'test-session'),
        marketAnalysisRepositoryProvider.overrideWithValue(repository),
      ],
      child: MaterialApp(
        scaffoldMessengerKey: messengerKey,
        builder: (context, child) => PriceAlertNotifications(
          messengerKey: messengerKey,
          onView: (alert) => opened = alert,
          child: child!,
        ),
        home: const Scaffold(body: Text('Dashboard')),
      ),
    ));
    await tester.pumpAndSettle();
    repository.alert = StockPriceAlert(
      id: 'alert-id',
      symbol: 'INFY.NS',
      direction: PriceAlertDirection.above,
      targetPrice: 1800,
      currency: 'INR',
      triggeredPrice: 1810,
      triggeredAt: DateTime.utc(2026, 11, 20),
    );
    await tester.pump(const Duration(minutes: 1));
    await tester.pumpAndSettle();
    expect(find.text('INFY.NS went above ₹1,800.00.'), findsOneWidget);
    await tester.tap(find.text('View'));
    await tester.pumpAndSettle();
    expect(opened?.symbol, 'INFY.NS');
    expect(repository.seen, ['alert-id']);
    await tester.pump(const Duration(minutes: 2));
    await tester.pumpAndSettle();
    expect(find.byType(SnackBar), findsNothing);
    await tester.pumpWidget(const SizedBox());
  });
}

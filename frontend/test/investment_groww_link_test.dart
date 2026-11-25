import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/screens/ticker_detail_screen.dart';

void main() {
  for (final appAvailable in [true, false]) {
    testWidgets(
      appAvailable
          ? 'opens the exact Groww stock in an app when supported'
          : 'opens the same Groww stock in the browser when no app handles it',
      (tester) async {
        const channel = MethodChannel('plugins.flutter.io/url_launcher');
        final messenger = tester.binding.defaultBinaryMessenger;
        final launches = <(String, bool)>[];
        messenger.setMockMethodCallHandler(channel, (call) async {
          final url = call.arguments['url'] as String;
          final appOnly = call.arguments['universalLinksOnly'] as bool;
          launches.add((url, appOnly));
          if (appOnly && !appAvailable) {
            throw PlatformException(code: 'ACTIVITY_NOT_FOUND');
          }
          return true;
        });
        addTearDown(() => messenger.setMockMethodCallHandler(channel, null));

        await tester.pumpWidget(
          ProviderScope(
            overrides: [
              tickerDetailProvider.overrideWith(
                (ref, symbol) async => TickerAnalysis.fromJson({
                  'symbol': symbol,
                  'name': 'Tata Consumer Products Ltd',
                }),
              ),
              priceHistoryProvider.overrideWith(
                (ref, params) async => PriceHistoryResponse.fromJson({}),
              ),
            ],
            child: const MaterialApp(
              home: TickerDetailScreen(symbol: 'TATACONSUM.NS'),
            ),
          ),
        );
        await tester.pumpAndSettle();
        await tester.tap(find.text('View on Groww'));
        await tester.pumpAndSettle();

        const stockUrl = 'https://groww.in/stocks/tata-global-beverages-ltd';
        expect(
            launches, [(stockUrl, true), if (!appAvailable) (stockUrl, false)]);
      },
      variant: const TargetPlatformVariant({
        TargetPlatform.android,
        TargetPlatform.iOS,
      }),
    );
  }
}

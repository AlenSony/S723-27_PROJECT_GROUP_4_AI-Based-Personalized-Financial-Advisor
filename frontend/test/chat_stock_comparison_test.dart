import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/features/advisor_chat/models/chat_message.dart';
import 'package:frontend/features/advisor_chat/widgets/chat_bubble.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/repositories/market_analysis_repository.dart';

class _MetricsRepository extends MarketAnalysisRepository {
  List<String>? compared;

  @override
  Future<CompareResponse> fetchComparison(List<String> symbols) async {
    compared = List.of(symbols);
    return CompareResponse.fromJson({
      'symbols': symbols,
      'fields': [
        {
          'field_name': 'pe_ratio',
          'label': 'P/E Ratio',
          'values': {'TCS.NS': 20, 'INFY.NS': null},
        }
      ],
    });
  }
}

void main() {
  testWidgets('chat shows aligned price changes, range controls and metrics',
      (tester) async {
    tester.view.physicalSize = const Size(360, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final repository = _MetricsRepository();
    final requests = <(String, String)>[];
    final message = ChatMessage.fromJson({
      'role': 'assistant',
      'content': 'Here is the comparison.',
      'structured_response': {
        'stock_comparison': {
          'symbols': ['TCS.NS', 'INFY.NS'],
          'period': '3mo',
        },
      },
    });
    await tester.pumpWidget(ProviderScope(
      overrides: [
        marketAnalysisRepositoryProvider.overrideWithValue(repository),
        priceHistoryProvider.overrideWith((ref, params) async {
          requests.add((params.symbol, params.period));
          if (params.period == '1mo' && params.symbol == 'INFY.NS') {
            throw StateError('History unavailable');
          }
          final isTcs = params.symbol == 'TCS.NS';
          return PriceHistoryResponse.fromJson({
            'symbol': params.symbol,
            'warnings': ['Demo data'],
            'observations': [
              if (isTcs) {'date': '2026-11-01', 'close': 50},
              {'date': '2026-11-02', 'close': isTcs ? 100 : 200},
              {'date': '2026-11-03', 'close': isTcs ? 110 : 180},
            ],
          });
        }),
      ],
      child: MaterialApp(
          home: Scaffold(
              body: ListView(children: [
        ChatBubble(message: message),
      ]))),
    ));
    await tester.pumpAndSettle();

    List<LineChartBarData> lines() =>
        tester.widget<LineChart>(find.byType(LineChart)).data.lineBarsData;

    expect(lines(), hasLength(2));
    expect(lines()[0].spots.last.y, closeTo(10, .01));
    expect(lines()[1].spots.last.y, closeTo(-10, .01));
    expect(find.text('Demo data'), findsOneWidget);
    expect(repository.compared, isNull);

    await tester.tap(find.text('TCS.NS +10.00%'));
    await tester.pumpAndSettle();
    expect(lines(), hasLength(1));
    expect(lines().single.spots.last.y, closeTo(-10, .01));
    await tester.tap(find.text('1M'));
    await tester.pumpAndSettle();
    expect(requests, containsAll([('TCS.NS', '1mo'), ('INFY.NS', '1mo')]));
    expect(find.text('Price history unavailable for INFY.NS.'), findsOneWidget);

    await tester.ensureVisible(find.text('Compare key metrics'));
    await tester.tap(find.text('Compare key metrics'));
    await tester.pumpAndSettle();
    expect(repository.compared, ['TCS.NS', 'INFY.NS']);
    expect(find.text('P/E Ratio'), findsOneWidget);
    expect(find.text('N/A'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

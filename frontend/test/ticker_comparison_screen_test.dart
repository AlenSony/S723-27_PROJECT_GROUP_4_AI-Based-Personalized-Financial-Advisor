import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/data/models/market_analysis.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/repositories/market_analysis_repository.dart';
import 'package:frontend/features/investments/screens/ticker_comparison_screen.dart';

class _ComparisonRepository extends MarketAnalysisRepository {
  final response = Completer<CompareResponse>();
  List<String>? requestedSymbols;

  @override
  Future<CompareResponse> fetchComparison(List<String> symbols) {
    requestedSymbols = List.of(symbols);
    return response.future;
  }
}

void main() {
  testWidgets('selected stocks can run a comparison and display its results',
      (tester) async {
    final repository = _ComparisonRepository();
    final container = ProviderContainer(overrides: [
      marketAnalysisRepositoryProvider.overrideWithValue(repository),
    ]);
    addTearDown(container.dispose);
    final notifier = container.read(comparisonProvider.notifier);
    notifier.toggleSymbol('INFY.NS');

    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: const MaterialApp(home: TickerComparisonScreen()),
    ));
    expect(find.widgetWithText(ElevatedButton, 'Run Comparison'), findsNothing);

    notifier.toggleSymbol('TCS.NS');
    await tester.pump();
    expect(
        find.widgetWithText(ElevatedButton, 'Run Comparison'), findsOneWidget);
    await tester.tap(find.text('Run Comparison'));
    await tester.pump();

    expect(repository.requestedSymbols, ['INFY.NS', 'TCS.NS']);
    expect(
      tester
          .widget<ElevatedButton>(
            find.widgetWithText(ElevatedButton, 'Comparing…'),
          )
          .onPressed,
      isNull,
    );

    repository.response.complete(CompareResponse.fromJson({
      'symbols': ['INFY.NS', 'TCS.NS'],
      'period': '1y',
      'fields': [
        {
          'field_name': 'latest_price',
          'label': 'Latest price',
          'values': {'INFY.NS': 1800.0, 'TCS.NS': 4000.0},
        },
      ],
    }));
    await tester.pumpAndSettle();
    expect(find.text('Latest price'), findsOneWidget);
    expect(find.text('Run Comparison'), findsNothing);

    notifier.toggleSymbol('RELIANCE.NS');
    await tester.pump();
    expect(
        find.widgetWithText(ElevatedButton, 'Run Comparison'), findsOneWidget);
    expect(find.text('Latest price'), findsNothing);
  });
}

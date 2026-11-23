import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/widgets/dashboard/bottom_sheet_panel.dart';

void main() {
  testWidgets('panel opens with content and closes using its close button',
      (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: Builder(builder: (context) {
          return TextButton(
            onPressed: () => BottomSheetPanel.show<void>(
              context: context,
              title: 'Monthly details',
              subtitle: 'May 2026',
              child: const Text('Statement totals'),
            ),
            child: const Text('Open details'),
          );
        }),
      ),
    ));

    await tester.tap(find.text('Open details'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    expect(find.text('Monthly details'), findsOneWidget);
    expect(find.text('May 2026'), findsOneWidget);
    expect(find.text('Statement totals'), findsOneWidget);

    await tester.tap(find.byTooltip('Close'));
    await tester.pumpAndSettle();
    expect(find.byType(BottomSheetPanel), findsNothing);
  });
}

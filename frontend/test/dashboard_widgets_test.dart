import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/theme/dashboard_theme_tokens.dart';
import 'package:frontend/core/utils/currency_formatter.dart';
import 'package:frontend/core/widgets/dashboard/delta_chip.dart';
import 'package:frontend/core/widgets/dashboard/metric_card.dart';
import 'package:frontend/core/widgets/dashboard/widget_shell.dart';

void main() {
  group('CurrencyFormatter Tests', () {
    test('formatRupees formats Indian currency with comma grouping', () {
      expect(CurrencyFormatter.formatRupees(125000), '₹1,25,000');
      expect(CurrencyFormatter.formatRupees(1000), '₹1,000');
      expect(CurrencyFormatter.formatRupees(50), '₹50');
    });

    test('formatSigned adds positive/negative signs correctly', () {
      expect(CurrencyFormatter.formatSigned(5000), '+₹5,000');
      expect(CurrencyFormatter.formatSigned(-2500), '-₹2,500');
    });

    test('formatCompact converts to Lakhs and Crores', () {
      expect(CurrencyFormatter.formatCompact(15000000), '₹1.5 Cr');
      expect(CurrencyFormatter.formatCompact(250000), '₹2.5 L');
      expect(CurrencyFormatter.formatCompact(5000), '₹5k');
    });
  });

  Widget wrapWithTheme(Widget child) {
    return MaterialApp(
      theme: ThemeData.light().copyWith(
        extensions: const [DashboardThemeTokens()],
      ),
      home: Scaffold(body: child),
    );
  }

  group('DeltaChip Widget Tests', () {
    testWidgets('renders positive delta correctly', (tester) async {
      await tester.pumpWidget(
        wrapWithTheme(
          DeltaChip.fromValue(
            delta: 15.5,
            suffix: 'vs last mo',
            isPositiveGood: true,
          ),
        ),
      );

      expect(find.text('+15.5% vs last mo'), findsOneWidget);
      expect(find.byIcon(Icons.arrow_upward_rounded), findsOneWidget);
    });

    testWidgets('renders neutral 0 delta correctly', (tester) async {
      await tester.pumpWidget(
        wrapWithTheme(
          DeltaChip.fromValue(
            delta: 0.0,
            suffix: 'change',
          ),
        ),
      );

      expect(find.text('0.0change'), findsOneWidget);
    });
  });

  group('MetricCard Widget Tests', () {
    testWidgets('renders label and value', (tester) async {
      await tester.pumpWidget(
        wrapWithTheme(
          const MetricCard(
            label: 'Total Inflow',
            value: '₹1,25,000',
            caption: 'All sources',
          ),
        ),
      );

      expect(find.text('Total Inflow'), findsOneWidget);
      expect(find.text('₹1,25,000'), findsOneWidget);
      expect(find.text('All sources'), findsOneWidget);
    });
  });

  group('WidgetShell Widget Tests', () {
    testWidgets('renders child on ok status', (tester) async {
      await tester.pumpWidget(
        wrapWithTheme(
          const WidgetShell(
            title: 'Sample Shell',
            child: Text('Content loaded'),
          ),
        ),
      );

      expect(find.text('Sample Shell'), findsOneWidget);
      expect(find.text('Content loaded'), findsOneWidget);
    });

    testWidgets('renders insufficient data UI', (tester) async {
      await tester.pumpWidget(
        wrapWithTheme(
          const WidgetShell(
            title: 'Sample Shell',
            status: WidgetStatus.insufficientData,
            insufficientDataMessage: 'Upload a statement first',
            child: Text('Hidden content'),
          ),
        ),
      );

      expect(find.text('Insufficient Data'), findsOneWidget);
      expect(find.text('Upload a statement first'), findsOneWidget);
      expect(find.text('Hidden content'), findsNothing);
    });
  });
}

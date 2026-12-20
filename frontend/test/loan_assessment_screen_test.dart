import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/loan_based_recommendation_agent/models/loan_assessment.dart';
import 'package:frontend/features/loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loan_assessment_screen.dart';

void main() {
  testWidgets('compares the selected tenure with a term five years shorter',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(const ProviderScope(
      child: MaterialApp(home: LoanAssessmentScreen()),
    ));

    await tester.tap(find.text('Use example'));
    await tester.pumpAndSettle();
    final hint = find.text(
        'Enter a tenure over 60 months to compare it with a term five years shorter.');
    expect(hint, findsOneWidget);
    expect(find.byType(Table), findsNothing);

    final fields = find.byType(TextFormField);
    await tester.enterText(fields.at(2), '360');
    await tester.pumpAndSettle();
    final table = find.byType(Table);
    expect(table, findsOneWidget);
    Finder cell(String text) =>
        find.descendant(of: table, matching: find.text(text));
    expect(cell('Selected tenure\n360 months'), findsOneWidget);
    expect(cell('5 years shorter\n300 months'), findsOneWidget);
    for (final (selected, shorter) in [
      ('₹7,898.14', '₹8,178.31'),
      ('₹19,43,331.89', '₹15,53,492.01'),
      ('₹8,18,442.17', '₹7,61,052.28'),
    ]) {
      expect(cell(selected), findsOneWidget);
      expect(cell(shorter), findsOneWidget);
      expect(tester.getTopLeft(cell(selected)).dx,
          lessThan(tester.getTopLeft(cell(shorter)).dx));
    }

    await tester.enterText(fields.at(0), '8,00,000');
    await tester.enterText(fields.at(1), '8');
    await tester.enterText(fields.at(2), '180');
    await tester.pumpAndSettle();
    expect(cell('5 years shorter\n120 months'), findsOneWidget);
    expect(cell('₹7,645.22'), findsOneWidget);
    expect(cell('₹9,706.21'), findsOneWidget);
    expect(cell('₹3,77,050.11'), findsOneWidget);
    expect(cell('₹0.00'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('warns when a long tenure leaves most of the principal unpaid',
      (tester) async {
    await tester.pumpWidget(const ProviderScope(
      child: MaterialApp(home: LoanAssessmentScreen()),
    ));
    await tester.tap(find.text('Use example'));
    await tester.pumpAndSettle();
    final warning = find.text('Long-tenure interest warning');
    expect(warning, findsNothing);

    final fields = find.byType(TextFormField);
    await tester.enterText(fields.at(2), '360');
    await tester.pumpAndSettle();

    expect(warning, findsOneWidget);
    expect(find.textContaining('95.0% of the first EMI'), findsOneWidget);
    expect(find.textContaining('₹8,18,442 (90.9%'), findsOneWidget);
    expect(find.textContaining('₹3,89,840 more in interest'), findsOneWidget);
    final chart = tester.widget<LineChart>(find.byType(LineChart));
    final firstDecadeRepaid = chart.data.lineBarsData.first.spots
        .take(120)
        .fold(0.0, (sum, spot) => sum + spot.y);
    expect(900000 - firstDecadeRepaid, closeTo(818442.17, 0.01));

    for (final rate in ['1', '0']) {
      await tester.enterText(fields.at(1), rate);
      await tester.pumpAndSettle();
      expect(warning, findsNothing);
    }
  });

  testWidgets(
      'loan assessment submits the simulator terms and clears stale results',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final assessments = <Map<String, dynamic>>[];

    await tester.pumpWidget(ProviderScope(
      overrides: [
        loanAssessmentProvider.overrideWith((ref, terms) async {
          assessments.add(terms);
          return LoanAssessResponse.fromJson({
            'emi': 19530.34,
            'verdict': 'recommended',
            'disclaimer': 'This is an affordability estimate.',
            'evidence': {
              'monthly_reliable_income': 90000.0,
              'essential_expense': 25000.0,
              'hypothetical_emi': 19530.34,
              'foir': 0.217,
              'disposable_income_after_loan': 45469.66,
            },
          });
        }),
      ],
      child: const MaterialApp(home: LoanAssessmentScreen()),
    ));

    await tester.tap(find.text('Use example'));
    await tester.pumpAndSettle();
    final chart = find.byType(LineChart);
    expect(chart, findsOneWidget);
    expect(find.byType(BarChart), findsNothing);
    expect(find.text('Principal repaid'), findsOneWidget);
    expect(find.text('Interest paid'), findsOneWidget);
    final chartData = tester.widget<LineChart>(chart).data;
    final [principalLine, interestLine] = chartData.lineBarsData;
    final principal = principalLine.spots;
    final interest = interestLine.spots;
    expect(principal.map((spot) => spot.x), List.generate(60, (i) => i + 1));
    expect(interest.first.y, closeTo(7500, 0.01));
    expect(principal.first.y, closeTo(11622.34, 0.01));
    expect(interest.last.y, lessThan(interest.first.y));
    expect(principal.last.y, greaterThan(principal.first.y));
    expect(principal.fold(0.0, (sum, spot) => sum + spot.y),
        closeTo(900000, 0.01));
    expect(interest.fold(0.0, (sum, spot) => sum + spot.y),
        closeTo(247340.41, 0.01));

    final tooltip = chartData.lineTouchData.touchTooltipData.getTooltipItems([
      LineBarSpot(principalLine, 0, principal.first),
      LineBarSpot(interestLine, 1, interest.first),
    ]);
    expect(tooltip.first!.text, contains('Installment 1'));
    expect(tooltip.first!.text, contains('Total payment ₹19,122.34'));
    expect(find.text('₹19,122.34'), findsOneWidget);
    final fields = find.byType(TextFormField);
    expect(fields, findsNWidgets(3));
    expect(assessments, isEmpty);

    await tester.enterText(fields.at(0), '8,00,000');
    await tester.enterText(fields.at(1), '8');
    await tester.enterText(fields.at(2), '48');
    await tester.pumpAndSettle();
    expect(find.text('₹19,530.34'), findsOneWidget);
    expect(find.text('₹1,37,456.22'), findsOneWidget);
    expect(tester.widget<LineChart>(chart).data.lineBarsData.first.spots,
        hasLength(48));
    expect(assessments, isEmpty);

    final assess = find.widgetWithText(FilledButton, 'Assess Affordability');
    await tester.ensureVisible(assess);
    await tester.tap(assess);
    await tester.pumpAndSettle();

    expect(assessments, [
      {
        'loan_amount': 800000.0,
        'annual_interest_rate': 8.0,
        'tenure_months': 48
      },
    ]);
    expect(find.text('Looks Affordable'), findsOneWidget);
    final evidence = find.text('Show the Numbers');
    await tester.ensureVisible(evidence);
    await tester.tap(evidence);
    await tester.pumpAndSettle();
    expect(find.text('Hypothetical New EMI'), findsOneWidget);
    expect(find.text('21.7%'), findsOneWidget);

    await tester.ensureVisible(fields.at(2));
    await tester.enterText(fields.at(2), '0');
    await tester.pumpAndSettle();
    expect(find.text('Looks Affordable'), findsNothing);
    expect(tester.widget<FilledButton>(assess).onPressed, isNull);
    expect(assessments, hasLength(1));

    await tester.enterText(fields.at(2), '60');
    await tester.pumpAndSettle();
    expect(chart, findsOneWidget);
    expect(tester.widget<FilledButton>(assess).onPressed, isNotNull);
    expect(assessments, hasLength(1));

    await tester.ensureVisible(assess);
    await tester.tap(assess);
    await tester.pumpAndSettle();
    expect(assessments, hasLength(2));
    expect(assessments.last['tenure_months'], 60);

    await tester.ensureVisible(fields.at(1));
    await tester.enterText(fields.at(1), '0');
    await tester.enterText(fields.at(2), '1');
    await tester.pumpAndSettle();
    final lines = tester.widget<LineChart>(chart).data.lineBarsData;
    expect(lines[0].spots, [const FlSpot(1, 800000)]);
    expect(lines[1].spots, [const FlSpot(1, 0)]);
    expect(tester.takeException(), isNull);
  });
}

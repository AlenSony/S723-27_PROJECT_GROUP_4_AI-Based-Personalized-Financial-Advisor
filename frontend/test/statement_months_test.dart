import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/monthly_report/widgets/statement_months.dart';
import 'package:frontend/features/statement_upload/providers/statement_upload_provider.dart';

void main() {
  testWidgets(
      'statement history switches months and opens scoped category rows',
      (tester) async {
    final result = StatementResult.fromJson({
      'monthly_report': {
        'monthly': [
          {'month': '2026-05', 'total_income': 5200, 'total_expenditure': 2300},
          {'month': '2026-06', 'total_income': 4300, 'total_expenditure': 1200},
        ],
      },
      'transactions': [
        {'date': '2026-05-15', 'category': 'Rent', 'description': 'May rent'},
        {'date': '2026-06-15', 'category': 'Rent', 'description': 'June rent'},
        {
          'date': '2026-05-02',
          'category': 'Salary',
          'description': 'May salary'
        },
      ],
    });
    await tester.pumpWidget(MaterialApp(home: StatementMonths(result: result)));
    expect(find.text('June 2026'), findsOneWidget);
    expect(find.text('Salary'), findsNothing);

    await tester.tap(find.byType(DropdownButtonFormField<String>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('May 2026').last);
    await tester.pumpAndSettle();
    expect(find.text('May 2026'), findsOneWidget);
    await tester.ensureVisible(find.text('Rent'));
    await tester.tap(find.text('Rent'));
    await tester.pumpAndSettle();
    expect(find.text('May rent'), findsOneWidget);
    expect(find.text('June rent'), findsNothing);
    expect(find.text('May salary'), findsNothing);
  });
}

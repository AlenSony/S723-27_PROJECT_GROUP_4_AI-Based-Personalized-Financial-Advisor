import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/profile/providers/profile_provider.dart';

Map<String, dynamic> report() => {
      'monthly': [
        {
          'month': '2026-04',
          'is_partial_month': true,
          'total_income': 75000,
          'salary_income': 75000,
          'other_income': 0,
          'total_expenditure': 4149,
          'net': 70851,
          'expenditure_by_category': {'Shopping': 4149},
        },
      ],
      'recurring_income_sources': <String, dynamic>{},
    };

void main() {
  test('overlapping upload history never multiplies cumulative monthly totals',
      () async {
    final requests = <String>[];
    final notifier = ProfileNotifier((path) async {
      requests.add(path);
      if (path == '/statements/history?limit=50') {
        return {
          'total': 55,
          'items': List.generate(
              50,
              (i) => {
                    'job_id': 'upload-$i',
                    'status': 'done',
                    'filename': 'overlap.csv',
                    'created_at': '2026-04-30T00:00:00Z',
                  }),
        };
      }
      if (path == '/statements/summary') return report();
      throw StateError('Unexpected request: $path');
    });
    addTearDown(notifier.dispose);

    await notifier.refresh();
    expect(requests, ['/statements/history?limit=50', '/statements/summary']);
    expect(notifier.state.history, hasLength(50));
    expect(notifier.state.cumulativeMonthly, hasLength(1));
    final month = notifier.state.cumulativeMonthly.single;
    expect(month.totalIncome, 75000);
    expect(month.totalExpenditure, 4149);
    expect(month.expenditureByCategory, {'Shopping': 4149});
    expect(month.net, 70851);
    expect(notifier.state.isAggregating, isFalse);
    expect(notifier.state.errorMessage, isNull);
  });

  test(
      'summary failure is visible and retry clears the error without partial totals',
      () async {
    var fail = true;
    final notifier = ProfileNotifier((path) async {
      if (path.startsWith('/statements/history')) return {'items': <dynamic>[]};
      if (fail) throw StateError('Summary unavailable');
      return report();
    });
    addTearDown(notifier.dispose);
    await notifier.refresh();
    expect(notifier.state.errorMessage, contains('Summary unavailable'));
    expect(notifier.state.cumulativeMonthly, isEmpty);
    expect(notifier.state.isAggregating, isFalse);

    fail = false;
    await notifier.refresh();
    expect(notifier.state.errorMessage, isNull);
    expect(notifier.state.cumulativeMonthly.single.totalExpenditure, 4149);

    fail = true;
    await notifier.refresh();
    expect(notifier.state.cumulativeMonthly, isEmpty);
    expect(notifier.state.errorMessage, isNotNull);
  });
}

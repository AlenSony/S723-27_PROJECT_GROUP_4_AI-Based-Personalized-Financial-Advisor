import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/network/api_client.dart';
import 'package:frontend/features/advisor_chat/models/chat_message.dart';
import 'package:frontend/features/advisor_chat/widgets/chat_bubble.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/providers/fund_history_provider.dart';
import 'package:frontend/features/investments/providers/fund_holdings_provider.dart';
import 'package:frontend/features/investments/providers/investment_plan_provider.dart';
import 'package:frontend/features/investments/screens/fund_history_screen.dart';
import 'package:frontend/features/investments/screens/fund_holdings_screen.dart';
import 'package:frontend/features/investments/screens/sip_scenarios_screen.dart';
import 'package:frontend/features/investments/widgets/sip_scenarios_chart.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';
import 'support/investment_plan_fixtures.dart';
import 'fund_history_test.dart' show sample, history;

class _Api implements ApiClient {
  Map<String, dynamic>? saved;
  @override
  Future<Map<String, dynamic>> get(String path) async {
    expect(path, holdingsPath);
    return {
      'holdings': [
        if (saved != null)
          {
            ...saved!,
            'name': 'Example Liquid Fund',
            'value': 1250,
            'nav': 100,
            'nav_date': '2026-12-18',
            'gain': 250,
            'risk_flag': true
          }
      ],
      'categories': [
        if (saved != null)
          {
            'category': 'Liquid',
            'actual_pct': 100,
            'target_pct': 40,
            'drift': 60,
            'amount': 0
          },
        if (saved != null)
          {
            'category': 'Overnight',
            'name': 'Example Overnight',
            'actual_pct': 0,
            'target_pct': 60,
            'drift': -60,
            'amount': 5000
          }
      ],
      'status': saved == null ? 'empty' : 'review',
      'notes': <String>[],
      if (saved != null) ...{
        'total': 1250,
        'cost': 1000,
        'gain': 250,
        'budget': 5000,
        'unallocated': 0,
        'profile': 'Conservative'
      },
    };
  }

  @override
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    expect(path, holdingsPath);
    saved = data;
    return {'saved': true};
  }

  @override
  Future<void> delete(String path, {Map<String, dynamic>? data}) async {
    expect(path, '$holdingsPath/119110');
    saved = null;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Future<void> _page(WidgetTester tester, _Api api, Widget home,
    {double width = 1100}) async {
  tester.view.physicalSize = Size(width, 1000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(ProviderScope(overrides: [
    authSessionTokenProvider.overrideWithValue('owner'),
    investmentPlanRepositoryProvider.overrideWithValue(MemoryPlanRepository()),
    riskProfileProvider.overrideWith((ref) => PlanRisk(ref)),
    fundCatalogueProvider.overrideWith((ref) async => [sample(119110)]),
    apiClientProvider.overrideWithValue(api),
    historyProvider.overrideWith((ref, _) async => history({
          'codes': [119110],
          'months': 12,
          'monthly_sip': 1500
        })),
  ], child: MaterialApp(home: home)));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
      'chat chart and editor reuse the exact scenario from conversation history',
      (tester) async {
    final message = ChatMessage.fromJson({
      'role': 'assistant',
      'content': 'Illustrative SIP outcomes',
      'structured_response': {
        'fund_action': {
          'kind': 'scenario',
          'months': 18,
          'monthly_sip': 5000,
          'from_funds': false,
          'goal_name': 'Goal',
          'initial_amount': 10000,
          'annual_income_growth_pct': 10,
          'inflation_pct': 6,
          'rates': [-4, 0, 8],
          'target_amount': 120000,
          'target_is_today': true,
        }
      }
    });
    await _page(
        tester,
        _Api(),
        Scaffold(
            body: SingleChildScrollView(child: ChatBubble(message: message))),
        width: 370);
    final chart = find.byType(SipScenariosChart);
    final original = tester.widget<SipScenariosChart>(chart).scenarios;
    expect(original.paths[1].futureValue, 103000);
    expect(original.futureTarget, greaterThan(120000));
    await tester.tap(find.text('Today’s rupees'));
    await tester.pumpAndSettle();
    expect(find.textContaining('6.0% annual inflation'), findsOneWidget);
    await tester.tap(find.byType(Slider));
    await tester.pumpAndSettle();
    expect(find.text('Month 9 of 18'), findsOneWidget);
    await tester.ensureVisible(find.text('Adjust assumptions'));
    await tester.tap(find.text('Adjust assumptions'));
    await tester.pumpAndSettle();
    final screen =
        tester.widget<SipScenariosScreen>(find.byType(SipScenariosScreen));
    expect(screen.plan.monthlySip, 5000);
    expect(screen.plan.months, 18);
    expect(screen.initialScenarios!.rates, [-4, 0, 8]);
    await tester.enterText(find.widgetWithText(TextField, 'Inflation'), '9');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Reset'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(chart, 200,
        scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    final restored = tester.widget<SipScenariosChart>(chart).scenarios;
    expect(restored.futureTarget, original.futureTarget);
    expect(restored.rates, original.rates);
    expect(restored.inflation, 6);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Month 9 of 18'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('invalid stored scenario leaves the reply readable',
      (tester) async {
    final msg = ChatMessage.fromJson({
      'role': 'assistant',
      'content': 'Saved reply',
      'structured_response': {
        'fund_action': {
          'kind': 'scenario',
          'rates': [1, 2]
        }
      }
    });
    await _page(tester, _Api(), Scaffold(body: ChatBubble(message: msg)));
    expect(find.byType(SipScenariosChart), findsNothing);
    expect(find.text('Saved reply', findRichText: true), findsOneWidget);
  });

  testWidgets('add, edit and confirm removal of fractional units',
      (tester) async {
    final api = _Api();
    await _page(tester, api, const FundHoldingsScreen(), width: 370);
    await tester.tap(find.text('Add holding'));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(DropdownButtonFormField<int>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Issuer119110 Liquid Direct Plan Growth').last);
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).first, '0');
    await tester.tap(find.text('Save holding'));
    await tester.pumpAndSettle();
    expect(api.saved, isNull);
    await tester.enterText(find.byType(TextFormField).first, '12.5');
    await tester.enterText(find.byType(TextFormField).last, '1000');
    await tester.tap(find.text('Save holding'));
    await tester.pumpAndSettle();
    expect(api.saved, {'code': 119110, 'units': 12.5, 'cost': 1000.0});
    expect(find.text('Review your allocation'), findsOneWidget);
    expect(find.textContaining('Example Overnight'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Edit holding'), 260,
        scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Edit holding'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).first, '20');
    await tester.tap(find.text('Save holding'));
    await tester.pumpAndSettle();
    expect(api.saved!['units'], 20);
    await tester.scrollUntilVisible(find.text('Remove'), 260,
        scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Remove'));
    await tester.pumpAndSettle();
    expect(api.saved, isNotNull);
    await tester.tap(find.text('Remove').last);
    await tester.pumpAndSettle();
    expect(api.saved, isNull);
    expect(tester.takeException(), isNull);
  });
  for (final kind in ['monitor', 'compare', 'sip']) {
    testWidgets('chat opens $kind from persisted response', (tester) async {
      final msg = ChatMessage.fromJson({
        'role': 'assistant',
        'content': 'Fund analysis',
        'structured_response': {
          'fund_action': {
            'kind': kind,
            'codes': [119110],
            'months': 12,
            'monthly_sip': 1500
          }
        }
      });
      await _page(tester, _Api(), Scaffold(body: ChatBubble(message: msg)));
      await tester.tap(find.text(switch (kind) {
        'monitor' => 'My holdings',
        'compare' => 'Compare funds',
        _ => 'Open SIP backtest'
      }));
      await tester.pumpAndSettle();
      if (kind == 'monitor') {
        expect(find.byType(FundHoldingsScreen), findsOneWidget);
      } else {
        final screen =
            tester.widget<FundHistoryScreen>(find.byType(FundHistoryScreen));
        expect(screen.codes, [119110]);
        expect(screen.months, 12);
        expect(screen.sip, 1500);
        expect(screen.startWithSip, kind == 'sip');
      }
      expect(tester.takeException(), isNull);
    });
  }
}

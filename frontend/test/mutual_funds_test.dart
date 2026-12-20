import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/models/fund_portfolio.dart';
import 'package:frontend/features/investments/providers/fund_provider.dart';
import 'package:frontend/features/investments/providers/investment_plan_provider.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/screens/investment_recommendations_screen.dart';
import 'package:frontend/features/investments/utils/groww_fund_links.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';
import 'risk_recommendation_refresh_test.dart' show SignedInAuth;
import 'support/investment_plan_fixtures.dart';

FundPortfolio example({bool ready = true, String? holdingsStatus}) =>
    FundPortfolio.fromJson({
      'holdings_status': holdingsStatus,
      'status': ready ? 'ready' : 'plan',
      'budget': 5000,
      'allocated': 5000,
      'remaining': 0,
      'profile': 'Conservative',
      'goal': 'Education',
      if (ready)
        'scenario': {
          'goal_name': 'Education',
          'months': 10,
          'monthly_sip': 5000,
          'annual_return_pct': 8,
          'target_amount': 60000,
        },
      'months': 10,
      'risk_limit': 'Low to Moderate',
      'coverage': 20,
      'catalogue': 20,
      'updated': ready ? '2026-12-18' : null,
      'warnings': <String>[if (!ready) 'Save a monthly SIP.'],
      'funds': [
        if (ready)
          {
            'code': 119110,
            'name': 'Example Overnight Fund Direct Growth',
            'category': 'Overnight',
            'monthly_amount': 5000,
            'weight_pct': 100,
            'min_sip': 100,
            'risk': 'Low',
            'score': 70,
            'peer_count': 2,
            'expense_pct': 0.12,
            'return_1y': 4.5,
            'cagr_3y': 5.4,
            'cagr_5y': null,
            'nav': 120.4,
            'nav_date': '2026-12-17',
            'expense_date': '2026-12-16',
            'disclosure_date': '2026-12-17',
            'drawdown_pct': 0.08,
            'reason': 'Short maturities.',
            'points': {'Cost': 15},
          }
      ],
    });

Future<void> open(WidgetTester tester, Future<FundPortfolio> Function() load,
    {double width = 1150, double scale = 1}) async {
  FlutterSecureStorage.setMockInitialValues({});
  tester.view.physicalSize = Size(width, 1000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(ProviderScope(
      overrides: [
        authProvider.overrideWith((ref) => SignedInAuth()),
        riskProfileProvider.overrideWith((ref) => PlanRisk(ref)),
        investmentPlanRepositoryProvider
            .overrideWithValue(MemoryPlanRepository()),
        recommendationsProvider
            .overrideWith((ref) async => planRecommendations()),
        fundPortfolioProvider.overrideWith((ref) => load()),
      ],
      child: MaterialApp(
        builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: TextScaler.linear(scale)),
            child: child!),
        home: const InvestmentRecommendationsScreen(isSection: true),
      )));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Mutual Funds'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('opens a projection for the allocated mix', (tester) async {
    await open(tester, () async => example());
    await tester.tap(find.text('Explore SIP scenarios'));
    await tester.pumpAndSettle();
    expect(find.text('10 months · Recommended mix'), findsOneWidget);
    expect(find.text('₹5,000'), findsOneWidget);
    expect(find.text('8'), findsOneWidget);
  });

  testWidgets('portfolio review is visible beside My holdings', (tester) async {
    await open(tester, () async => example(holdingsStatus: 'review'));
    expect(find.text('My holdings'), findsOneWidget);
    expect(find.textContaining('review your fund risk'), findsOneWidget);
  });

  for (final width in [360.0, 1200.0]) {
    testWidgets('SIP mix, disclosure and score details at $width',
        (tester) async {
      await open(tester, () async => example(),
          width: width, scale: width < 400 ? 1.4 : 1);
      expect(find.text('Monthly SIP mix'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Why this fund?'), 240,
          scrollable: find.byType(Scrollable).first);
      await tester.ensureVisible(find.text('Why this fund?'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Why this fund?'));
      await tester.pumpAndSettle();
      expect(find.text('Short maturities.'), findsOneWidget);
      expect(find.text('5.40%'), findsOneWidget);
      expect(find.text('—'), findsOneWidget);
      expect(find.text('View on Groww'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }
  testWidgets('retry a failed fetch and open My plan for an absent budget',
      (tester) async {
    var calls = 0;
    await open(tester, () async {
      if (++calls == 1) throw StateError('offline');
      return example(ready: false);
    });
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('Save a monthly SIP.'), findsOneWidget);
    expect(find.text('Explore SIP scenarios'), findsNothing);
    expect(find.text('View on Groww'), findsNothing);
    await tester.tap(find.text('Edit in My plan'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('plan-budget')), findsOneWidget);
  });
  test('Groww links use verified scheme IDs', () {
    expect(growwFundUrl(118955).toString(),
        'https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth');
    expect(growwFundUrl(900000), isNull);
  });
}

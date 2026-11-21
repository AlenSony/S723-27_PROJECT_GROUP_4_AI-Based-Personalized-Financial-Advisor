import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/auth/providers/auth_provider.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/screens/investment_recommendations_screen.dart';
import 'package:frontend/features/loan_based_recommendation_agent/providers/loan_recommendation_provider.dart';
import 'package:frontend/features/loan_based_recommendation_agent/screens/loans_screen.dart';
import 'package:frontend/features/profile/providers/profile_provider.dart';
import 'package:frontend/features/profile/providers/category_transactions_provider.dart';
import 'package:frontend/features/profile/screens/profile_screen.dart';
import 'package:frontend/features/risk_profile/providers/risk_profile_provider.dart';
import 'dashboard_reorganization_test.dart' as fixture;
import 'support/investment_plan_fixtures.dart';
import 'package:frontend/features/investments/providers/investment_plan_provider.dart';

void main() {
  for (final screen in <Widget>[
    const InvestmentRecommendationsScreen(isSection: true),
    const LoansScreen(),
    const ProfileScreen()
  ]) {
    for (final width in [360.0, 1280.0]) {
      testWidgets('${screen.runtimeType} fits $width', (tester) async {
        FlutterSecureStorage.setMockInitialValues({});
        tester.view.physicalSize = Size(width, 1000);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        await tester.pumpWidget(ProviderScope(overrides: [
          authProvider.overrideWith((ref) => fixture.TestAuth()),
          recommendationsProvider.overrideWith(
              (ref) async => PersonalizedRecommendationResponse.fromJson({})),
          investmentPlanRepositoryProvider
              .overrideWithValue(MemoryPlanRepository()),
          loanCapacityProvider.overrideWith((ref) async => null),
          schemeCatalogueProvider.overrideWith(
              (ref, type) async => SchemeRecommendationResponse.fromJson({
                    'schemes': [
                      {
                        'institution': 'Example bank',
                        'product_name': 'Personal loan'
                      }
                    ],
                    'verdict': 'catalogue'
                  })),
          profileProvider
              .overrideWith((ref) => ProfileNotifier((_) async => {})),
          transactionCategoriesProvider
              .overrideWith((ref) async => {'categories': []}),
          riskProfileProvider.overrideWith((ref) => fixture.EmptyRisk(ref)),
        ], child: MaterialApp(theme: AppTheme.light, home: screen)));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        final scrollable = find.byType(Scrollable).first;
        await tester.drag(scrollable, const Offset(0, -500));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
      });
    }
  }
}

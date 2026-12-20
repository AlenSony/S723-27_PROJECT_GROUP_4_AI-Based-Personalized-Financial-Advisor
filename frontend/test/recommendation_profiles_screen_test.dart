import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/data/models/recommendations.dart';
import 'package:frontend/features/investments/providers/market_analysis_provider.dart';
import 'package:frontend/features/investments/screens/investment_recommendations_screen.dart';
import 'package:frontend/features/investments/widgets/investment_ui.dart';

void main() {
  for (final (category, weights, levels) in [
    ('Conservative', [25, 5, 60, 10], ['low', 'moderate']),
    ('Moderate', [40, 15, 35, 10], ['low', 'moderate', 'high']),
    ('Aggressive', [50, 25, 15, 10], ['low', 'moderate', 'high', 'very_high']),
  ]) {
    for (final width in [390.0, 1280.0]) {
      testWidgets('$category recommendations display correctly at $width',
          (tester) async {
        tester.view.physicalSize = Size(width, 1000);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        final response = PersonalizedRecommendationResponse.fromJson({
          'has_risk_profile': true,
          'risk_category_used': category,
          'surplus': {
            'monthly_surplus': 20000,
            'sufficient_data': true,
            'emergency_fund_status': 'adequate',
          },
          'allocation': {
            'total_monthly': 20000,
            'risk_category_used': category,
            'regime_used': 'Uncertain',
            'allocations': [
              for (final (index, name) in [
                'Large-Cap Equity',
                'Mid/Small-Cap Equity',
                'Debt/Fixed Income',
                'Gold/Commodity',
              ].indexed)
                {
                  'asset_class': name,
                  'weight_pct': weights[index],
                  'monthly_amount': weights[index] * 200,
                },
            ],
          },
          'recommendations': [
            for (final (index, level) in levels.indexed)
              {
                'symbol': level,
                'name': 'Candidate $level',
                'rank': index + 1,
                'risk_level': level,
                'suitability_status':
                    index == levels.length - 1 ? 'caution' : 'suitable',
                'personalized_score': 80 - index,
              },
          ],
        });
        await tester.pumpWidget(ProviderScope(
          overrides: [
            recommendationsProvider.overrideWith((ref) async => response),
          ],
          child: MaterialApp(
            theme: AppTheme.light,
            home: const InvestmentRecommendationsScreen(),
          ),
        ));
        await tester.pumpAndSettle();
        expect(
          find.byWidgetPredicate((widget) =>
              widget is InvestmentTag && widget.label == '$category profile'),
          findsOneWidget,
        );
        expect(find.text('Risk profile needed'), findsNothing);

        final scrollable = find.byType(Scrollable).first;
        await tester.scrollUntilVisible(
          find.text('Recommended allocation'),
          200,
          scrollable: scrollable,
        );
        for (final weight in weights) {
          expect(find.text('$weight%'), findsWidgets);
        }
        await tester.scrollUntilVisible(
          find.text('Candidate ${levels.last}'),
          250,
          scrollable: scrollable,
        );
        expect(find.text('Caution'), findsOneWidget);
        expect(find.text('Unsuitable'), findsNothing);
        expect(find.text('Candidate unavailable'), findsNothing);
        expect(tester.takeException(), isNull);
      });
    }
  }
}

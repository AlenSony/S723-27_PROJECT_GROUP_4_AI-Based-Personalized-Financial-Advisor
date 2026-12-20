// Configures the application's routing and navigation.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/advisor_chat/screens/chat_screen.dart';
import '../features/loan_based_recommendation_agent/screens/loan_assessment_screen.dart';
import '../features/auth/providers/auth_provider.dart';
import '../features/auth/screens/login_screen.dart';
import '../features/auth/screens/signup_screen.dart';
import '../features/dashboard/screens/dashboard_screen.dart';
import '../features/dashboard/screens/cashflow_detail_screen.dart';
import '../features/financial_summary/screens/financial_summary_screen.dart';
import '../features/loan_based_recommendation_agent/screens/loans_screen.dart';
import '../features/loan_based_recommendation_agent/screens/repayment_screens.dart';
import '../features/loan_based_recommendation_agent/screens/payment_review_screen.dart';
import '../features/investments/screens/analysis_screen.dart';
import '../features/investments/screens/investment_recommendations_screen.dart';
import '../features/investments/screens/ticker_comparison_screen.dart';
import '../features/investments/screens/ticker_detail_screen.dart';
import '../features/monthly_report/screens/monthly_report_screen.dart';
import '../features/profile/screens/profile_screen.dart';
import '../features/profile/screens/category_transactions_screen.dart';
import '../features/risk_profile/screens/risk_profile_screen.dart';
import '../features/risk_profile/screens/risk_questionnaire_screen.dart';
import '../features/statement_upload/screens/statement_upload_screen.dart';

import '../core/navigation/app_navigation_shell.dart';

class _RouterRefreshNotifier extends ChangeNotifier {
  void refresh() => notifyListeners();
}

// Provider to expose the router, allowing it to react to auth state changes
final routerProvider = Provider<GoRouter>((ref) {
  final refreshNotifier = _RouterRefreshNotifier();
  ref.listen(authProvider, (_, __) => refreshNotifier.refresh());

  final router = GoRouter(
    refreshListenable: refreshNotifier,
    initialLocation: '/dashboard',
    debugLogDiagnostics: false,
    redirect: (context, state) {
      final authState = ref.read(authProvider);
      // If we are still initializing/authenticating from secure storage, wait
      if (authState is AuthAuthenticating) return null;

      final isAuth = authState is AuthAuthenticated;
      final isGoingToAuth = state.matchedLocation == '/login' ||
          state.matchedLocation == '/signup';

      if (!isAuth && !isGoingToAuth) {
        return '/login'; // Redirect to login if unauthenticated and trying to access a protected route
      }

      if (isAuth && isGoingToAuth) {
        return '/dashboard'; // Redirect to dashboard if authenticated and trying to access login/signup
      }

      return null;
    },
    routes: [
      GoRoute(
        path: '/login',
        name: 'login',
        builder: (context, state) => const LoginScreen(),
      ),
      GoRoute(
        path: '/signup',
        name: 'signup',
        builder: (context, state) => const SignupScreen(),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) {
          return AppNavigationShell(navigationShell: navigationShell);
        },
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/dashboard',
                name: 'dashboard',
                builder: (context, state) => const DashboardScreen(),
              ),
            ],
          ),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/investments',
              name: 'investments',
              builder: (context, state) =>
                  const InvestmentRecommendationsScreen(isSection: true),
            ),
            // ── Investment Analysis & Stock Discovery ─────────────────────────────
            GoRoute(
              path: '/analysis',
              name: 'analysis',
              builder: (context, state) => AnalysisScreen(
                key: ValueKey((state.uri.queryParameters['tab'], state.uri.queryParameters['alert'])),
                initialWatchlist: state.uri.queryParameters['tab'] == 'watchlist',
              ),
            ),
            GoRoute(
              path: '/analysis/compare',
              name: 'tickerComparison',
              builder: (context, state) => const TickerComparisonScreen(),
            ),
            GoRoute(
              path: '/analysis/:symbol',
              name: 'tickerDetail',
              builder: (context, state) {
                final symbol = state.pathParameters['symbol'] ?? '';
                return TickerDetailScreen(symbol: symbol);
              },
            ),
            GoRoute(
              path: '/recommendations',
              name: 'recommendations',
              builder: (context, state) =>
                  const InvestmentRecommendationsScreen(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
                path: '/loans',
                name: 'loans',
                builder: (context, state) => const LoansScreen(),
                routes: [
                  GoRoute(
                    path: 'mine',
                    builder: (context, state) => const MyLoansScreen(),
                    routes: [
                      GoRoute(
                        path: ':loanId',
                        builder: (context, state) => RepaymentScheduleScreen(
                            loanId: state.pathParameters['loanId']!),
                      ),
                    ],
                  ),
                  GoRoute(
                    path: 'review',
                    builder: (context, state) => const PaymentReviewScreen(),
                  ),
                ]),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/profile',
              name: 'profile',
              builder: (context, state) => const ProfileScreen(),
              routes: [
                GoRoute(
                    path: 'risk-profile',
                    name: 'riskProfile',
                    builder: (context, state) => const RiskProfileScreen()),
                GoRoute(
                    path: 'categories/:category',
                    name: 'categoryTransactions',
                    builder: (context, state) => CategoryTransactionsScreen(
                        category: state.pathParameters['category']!)),
              ],
            ),
          ]),
        ],
      ),
      GoRoute(
          path: '/risk-profile', redirect: (_, __) => '/profile/risk-profile'),
      GoRoute(
        path: '/statement-upload',
        name: 'statementUpload',
        builder: (context, state) => const StatementUploadScreen(),
      ),
      GoRoute(
        path: '/loan-statement/:month',
        builder: (context, state) => CategoryTransactionsScreen(
          month: state.pathParameters['month']!,
        ),
      ),
      GoRoute(
        path: '/loan-assessment',
        name: 'loanAssessment',
        builder: (context, state) => LoanAssessmentScreen(
          productTerms: state.extra as Map<String, dynamic>?,
        ),
      ),
      GoRoute(
        path: '/financial-summary',
        name: 'financialSummary',
        builder: (context, state) => const FinancialSummaryScreen(),
      ),
      GoRoute(
        path: '/monthly-report',
        name: 'monthlyReport',
        builder: (context, state) {
          final extra = state.extra as Map<String, dynamic>?;
          final jobId = extra?['job_id'] as String?;
          return MonthlyReportScreen(jobId: jobId);
        },
      ),
      GoRoute(
        path: '/chat',
        name: 'chat',
        builder: (context, state) {
          // Extract optional recommendation context passed from
          // RecommendationCard's "Ask about this" button.
          final extra = state.extra as Map<String, dynamic>?;
          return ChatScreen(
            recommendationId: extra?['recommendation_id'] as String?,
            recommendationTitle: extra?['recommendation_title'] as String?,
          );
        },
      ),
      GoRoute(
        path: '/cashflow',
        name: 'cashflow',
        builder: (context, state) => const CashflowDetailScreen(),
      ),
      GoRoute(
        path: '/risk-questionnaire',
        name: 'riskQuestionnaire',
        builder: (context, state) => const RiskQuestionnaireScreen(),
      ),
    ],
    errorBuilder: (context, state) => Scaffold(
      body: Center(
        child: Text('Page not found: ${state.uri}',
            style: Theme.of(context).textTheme.bodyLarge),
      ),
    ),
  );
  ref.onDispose(() {
    router.dispose();
    refreshNotifier.dispose();
  });
  return router;
});

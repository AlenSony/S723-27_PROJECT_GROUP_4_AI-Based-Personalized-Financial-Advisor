// Configures the application's routing and navigation.
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../features/dashboard/screens/dashboard_screen.dart';
import '../features/financial_summary/screens/financial_summary_screen.dart';
import '../features/statement_upload/screens/statement_upload_screen.dart';
import '../features/monthly_report/screens/monthly_report_screen.dart';

class AppRouter {
  AppRouter._();

  static final GoRouter router = GoRouter(
    initialLocation: '/',
    debugLogDiagnostics: false,
    routes: [
      GoRoute(
        path: '/',
        name: 'dashboard',
        builder: (context, state) => const DashboardScreen(),
      ),
      GoRoute(
        path: '/statement-upload',
        name: 'statementUpload',
        builder: (context, state) => const StatementUploadScreen(),
      ),
      GoRoute(
        path: '/financial-summary',
        name: 'financialSummary',
        builder: (context, state) => const FinancialSummaryScreen(),
      ),
      GoRoute(
        path: '/monthly-report',
        name: 'monthlyReport',
        builder: (context, state) => const MonthlyReportScreen(),
      ),
    ],
    errorBuilder: (context, state) => Scaffold(
      body: Center(
        child: Text('Page not found: ${state.uri}',
            style: Theme.of(context).textTheme.bodyLarge),
      ),
    ),
  );
}

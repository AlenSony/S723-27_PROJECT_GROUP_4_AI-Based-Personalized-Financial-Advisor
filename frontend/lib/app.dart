// Defines the root widget and app-wide configurations.
import 'package:flutter/material.dart';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/theme/app_theme.dart';
import 'features/investments/widgets/price_alert_notifications.dart';
import 'routes/app_router.dart';

class FinancialAdvisorApp extends ConsumerStatefulWidget {
  const FinancialAdvisorApp({super.key});

  @override
  ConsumerState<FinancialAdvisorApp> createState() =>
      _FinancialAdvisorAppState();
}

class _FinancialAdvisorAppState extends ConsumerState<FinancialAdvisorApp> {
  final _messengerKey = GlobalKey<ScaffoldMessengerState>();

  @override
  Widget build(BuildContext context) {
    final router = ref.watch(routerProvider);

    return MaterialApp.router(
      title: 'Financial Advisor',
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      themeMode: ThemeMode.light,
      routerConfig: router,
      scaffoldMessengerKey: _messengerKey,
      builder: (context, child) => PriceAlertNotifications(
        messengerKey: _messengerKey,
        onView: (alert) => router.goNamed('analysis', queryParameters: {
          'tab': 'watchlist',
          'alert': alert.id,
        }),
        child: child!,
      ),
      debugShowCheckedModeBanner: false,
    );
  }
}

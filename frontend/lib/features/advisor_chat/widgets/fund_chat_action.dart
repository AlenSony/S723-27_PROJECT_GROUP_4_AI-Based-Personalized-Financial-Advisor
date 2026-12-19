import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../investments/models/investment_plan.dart';
import '../../investments/models/sip_scenarios.dart';
import '../../investments/screens/fund_history_screen.dart';
import '../../investments/screens/fund_holdings_screen.dart';
import '../../investments/screens/sip_scenarios_screen.dart';
import '../../investments/widgets/investment_ui.dart';
import '../../investments/widgets/sip_scenarios_chart.dart';

class FundChatAction extends StatelessWidget {
  const FundChatAction({super.key, required this.action});
  final Map action;

  @override
  Widget build(BuildContext context) {
    final kind = action['kind'];
    if (kind == 'scenario') return _scenario(context);
    final label = switch (kind) {
      'plan' => 'Open My plan',
      'compare' => 'Compare funds',
      'sip' => 'Open SIP backtest',
      'monitor' => 'My holdings',
      _ => null,
    };
    if (label == null) return const SizedBox.shrink();
    final codes = action['codes'];
    final split = action['split'];
    final monthly = action['monthly_sip'];
    final months = action['months'];
    if (kind == 'compare' || kind == 'sip') {
      if (codes is! List ||
          codes.length > 4 ||
          codes.any((v) => v is! int) ||
          monthly is! int ||
          monthly < 1 ||
          !const [12, 36, 60].contains(months) ||
          (split != null &&
              (split is! List ||
                  split.length != codes.length ||
                  split.any((v) => v is! int || v <= 0)))) {
        return const SizedBox.shrink();
      }
    }
    return Padding(
        padding: const EdgeInsets.only(top: 12),
        child: FilledButton.tonalIcon(
          icon: Icon(kind == 'monitor'
              ? Icons.account_balance_wallet_outlined
              : Icons.show_chart),
          onPressed: () {
            if (kind == 'plan') {
              context.pushNamed('investments');
              return;
            }
            Navigator.of(context).push(MaterialPageRoute<void>(
                builder: (_) => kind == 'monitor'
                    ? const FundHoldingsScreen()
                    : FundHistoryScreen(
                        codes: List<int>.from(codes),
                        sip: monthly as int,
                        months: months as int,
                        startWithSip: kind == 'sip',
                        split: split == null ? null : List<int>.from(split))));
          },
          label: Text(label),
        ));
  }

  Widget _scenario(BuildContext context) {
    // Older or incomplete conversation data should leave the written answer intact.
    if (action
        case {
          'rates': [num lower, num baseline, num higher],
          'months': int months,
          'monthly_sip': int monthly,
          'initial_amount': num initial,
          'annual_income_growth_pct': num increase,
          'target_is_today': bool today,
          'inflation_pct': num inflation,
          'from_funds': bool fromFunds,
          'goal_name': String name,
        }) {
      final target = action['target_amount'];
      if (monthly <= 0 || (target != null && target is! num)) {
        return const SizedBox.shrink();
      }
      final plan = InvestmentPlan(
        goalName: name,
        monthlySip: monthly.toDouble(),
        initialAmount: initial.toDouble(),
        annualIncomeGrowthPct: increase.toDouble(),
        targetAmount: (target as num?)?.toDouble(),
        annualReturnPct: baseline.toDouble(),
        months: months,
      );
      final SipScenarios scenarios;
      try {
        scenarios = SipScenarios(
          plan: plan,
          rates: [lower.toDouble(), baseline.toDouble(), higher.toDouble()],
          inflation: inflation.toDouble(),
          target: plan.targetAmount,
          targetIsToday: today,
        );
      } on ArgumentError {
        return const SizedBox.shrink();
      }
      return Padding(
        padding: const EdgeInsets.only(top: 16),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 620),
          child: InvestmentPanel(
            padding: 16,
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SipScenariosChart(scenarios: scenarios),
                  const SizedBox(height: 12),
                  FilledButton.tonalIcon(
                    onPressed: () =>
                        Navigator.of(context).push(MaterialPageRoute<void>(
                      builder: (_) => SipScenariosScreen(
                          plan: plan,
                          fromFunds: fromFunds,
                          initialScenarios: scenarios),
                    )),
                    icon: const Icon(Icons.tune),
                    label: const Text('Adjust assumptions'),
                  ),
                ]),
          ),
        ),
      );
    }
    return const SizedBox.shrink();
  }
}

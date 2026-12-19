import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../investments/screens/fund_history_screen.dart';
import '../../investments/screens/fund_holdings_screen.dart';

class FundChatAction extends StatelessWidget {
  const FundChatAction({super.key, required this.action});
  final Map action;

  @override
  Widget build(BuildContext context) {
    final kind = action['kind'];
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
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/currency_format.dart';
import '../models/fund_portfolio.dart';
import '../providers/fund_provider.dart';
import '../screens/fund_history_screen.dart';
import '../screens/fund_holdings_screen.dart';
import '../screens/sip_scenarios_screen.dart';
import '../utils/groww_fund_links.dart';
import '../utils/groww_stock_links.dart';
import 'investment_ui.dart';

String _money(num n) => formatINR(n.toDouble());
String _date(String value) =>
    DateFormat('d MMM yyyy').format(DateTime.parse(value));
String _percent(num? n) => n == null ? '—' : '${n.toStringAsFixed(2)}%';

void _research(BuildContext context, FundHistoryScreen screen) {
  Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => screen));
}

class _HoldingsButton extends StatelessWidget {
  const _HoldingsButton();
  @override
  Widget build(BuildContext context) => OutlinedButton.icon(
      onPressed: () => Navigator.of(context).push(
          MaterialPageRoute<void>(builder: (_) => const FundHoldingsScreen())),
      icon: const Icon(Icons.account_balance_wallet_outlined),
      label: const Text('My holdings'));
}

class MutualFundsView extends ConsumerWidget {
  const MutualFundsView({super.key, required this.onPlan});
  final VoidCallback onPlan;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final result = ref.watch(fundPortfolioProvider);
    void retry() => ref.invalidate(fundPortfolioProvider);
    return result.when(
      skipLoadingOnRefresh: false,
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (_, __) => Center(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
        const Text('Could not load your SIP mix.'),
        const _HoldingsButton(),
        TextButton(onPressed: retry, child: const Text('Try again')),
        TextButton(
            onPressed: () => _research(context, const FundHistoryScreen()),
            child: const Text('Compare funds')),
      ])),
      data: (plan) => RefreshIndicator(
        onRefresh: () => ref.refresh(fundPortfolioProvider.future),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 72),
          children: [
            Wrap(spacing: 10, runSpacing: 8, children: [
              const _HoldingsButton(),
              FilledButton.tonalIcon(
                onPressed: () => _research(
                    context,
                    FundHistoryScreen(
                        codes: plan.funds.map((f) => f.code).toList(),
                        sip: plan.allocated > 0 ? plan.allocated : 5000)),
                icon: const Icon(Icons.compare_arrows),
                label: const Text('Compare funds'),
              ),
              if (plan.funds.isNotEmpty)
                OutlinedButton.icon(
                  onPressed: () => _research(
                      context,
                      FundHistoryScreen(
                          codes: plan.funds.map((f) => f.code).toList(),
                          split: plan.funds.map((f) => f.sip).toList(),
                          sip: plan.allocated,
                          startWithSip: true)),
                  icon: const Icon(Icons.history),
                  label: const Text('Backtest my mix'),
                ),
            ]),
            const SizedBox(height: 14),
            if (plan.holdingsStatus == 'review' ||
                plan.holdingsStatus == 'unpriced')
              Padding(
                padding: const EdgeInsets.only(bottom: 14),
                child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.info_outline,
                          color: Theme.of(context).colorScheme.primary),
                      const SizedBox(width: 10),
                      Expanded(
                          child: Text(plan.holdingsStatus == 'review'
                              ? 'Open My holdings to review your fund risk and allocation.'
                              : 'Some prices are unavailable. Open My holdings for details.')),
                    ]),
              ),
            InvestmentPanel(
                padding: 18,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    InvestmentHeading(
                        plan.funds.isEmpty
                            ? 'Your mutual fund plan'
                            : 'Monthly SIP mix',
                        subtitle: plan.goal == null
                            ? null
                            : '${plan.goal} · ${plan.months} months · ${plan.profile}'),
                    if (plan.funds.isNotEmpty) ...[
                      const SizedBox(height: 20),
                      Wrap(spacing: 26, runSpacing: 12, children: [
                        InvestmentMetric('Proposed SIP', _money(plan.allocated),
                            large: true),
                        InvestmentMetric('Monthly budget', _money(plan.budget)),
                        if (plan.remaining > 0)
                          InvestmentMetric(
                              'Unallocated', _money(plan.remaining)),
                      ]),
                      const SizedBox(height: 16),
                      _Allocation(plan),
                      const SizedBox(height: 14),
                      const Text(
                          'This mix uses the same budget as My plan. It places no orders.'),
                    ],
                    for (final warning in plan.warnings) ...[
                      const SizedBox(height: 12),
                      Text(warning),
                    ],
                    const SizedBox(height: 12),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      if (plan.status == 'ready' &&
                          plan.scenario != null &&
                          plan.allocated > 0)
                        FilledButton.tonalIcon(
                            onPressed: () => Navigator.of(context).push(
                                MaterialPageRoute<void>(
                                    builder: (_) => SipScenariosScreen(
                                        plan: plan.scenario!,
                                        fromFunds: true))),
                            icon: const Icon(Icons.insights),
                            label: const Text('Explore SIP scenarios')),
                      if (plan.status == 'profile')
                        FilledButton.tonal(
                            onPressed: () =>
                                context.pushNamed('riskQuestionnaire'),
                            child: const Text('Review risk profile')),
                      if (['statements', 'cash_flow', 'reserves', 'profile']
                          .contains(plan.status))
                        OutlinedButton(
                            onPressed: () => context.go('/profile'),
                            child: const Text('Open Profile')),
                      if (plan.status == 'data')
                        FilledButton.tonal(
                            onPressed: retry, child: const Text('Check again')),
                      if (['ready', 'unmatched', 'plan'].contains(plan.status))
                        OutlinedButton.icon(
                            onPressed: onPlan,
                            icon: const Icon(Icons.tune),
                            label: const Text('Edit in My plan')),
                    ]),
                  ],
                )),
            if (plan.updated != null) ...[
              const SizedBox(height: 24),
              InvestmentHeading('Direct growth funds',
                  subtitle:
                      '${plan.coverage} of ${plan.catalogue} schemes with current data · ${_date(plan.updated!)}\nRiskometer limit · ${plan.riskLimit}'),
            ],
            for (final fund in plan.funds) ...[
              const SizedBox(height: 14),
              _FundCard(fund, key: ValueKey(fund.code)),
            ],
            const SizedBox(height: 20),
            Text(
                'Source · AMFI data via TigZig. Scores compare selected peers in each category. '
                'Review current scheme documents, exit loads and SIP terms before investing. '
                'Returns are historical and can be negative. This illustration places no orders.',
                style: Theme.of(context).textTheme.bodySmall),
          ],
        ),
      ),
    );
  }
}

class _Allocation extends StatelessWidget {
  const _Allocation(this.plan);
  final FundPortfolio plan;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final palette = [
      colors.primary,
      const Color(0xff148578),
      const Color(0xffCE852E),
      const Color(0xff427BC5),
      colors.outline
    ];
    final portions = [
      for (final f in plan.funds) (f.category, f.sip),
      if (plan.remaining > 0) ('Unallocated', plan.remaining),
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: Row(children: [
            for (final (i, part) in portions.indexed)
              Expanded(
                  flex: part.$2,
                  child: Container(height: 12, color: palette[i])),
          ])),
      const SizedBox(height: 12),
      Wrap(spacing: 18, runSpacing: 8, children: [
        for (final (i, part) in portions.indexed)
          Row(mainAxisSize: MainAxisSize.min, children: [
            CircleAvatar(radius: 5, backgroundColor: palette[i]),
            const SizedBox(width: 6),
            Flexible(
                child: Text(
                    '${part.$1} · ${(100 * part.$2 / plan.budget).toStringAsFixed(1)}%')),
          ]),
      ]),
    ]);
  }
}

class _FundCard extends StatelessWidget {
  const _FundCard(this.fund, {super.key});
  final FundPick fund;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final url = growwFundUrl(fund.code);
    return InvestmentPanel(
        padding: 18,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(spacing: 8, runSpacing: 8, children: [
              InvestmentTag('${fund.category} · ${fund.weight}% target'),
              InvestmentTag('Risk · ${fund.risk}'),
              InvestmentTag('Score ${fund.score.toStringAsFixed(1)}/100',
                  color: theme.colorScheme.primary),
            ]),
            const SizedBox(height: 14),
            Text(fund.name, style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            Wrap(spacing: 24, runSpacing: 12, children: [
              InvestmentMetric('Monthly SIP', _money(fund.sip)),
              InvestmentMetric('Minimum for this term', _money(fund.minimum)),
              InvestmentMetric('Expense ratio', '${fund.expense}%'),
              InvestmentMetric('1Y return', _percent(fund.oneYear)),
              InvestmentMetric('3Y CAGR', _percent(fund.threeYears)),
              InvestmentMetric('5Y CAGR', _percent(fund.fiveYears)),
            ]),
            const SizedBox(height: 10),
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              childrenPadding: const EdgeInsets.only(bottom: 12),
              expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
              title: const Text('Why this fund?'),
              children: [
                Text(fund.reason),
                const SizedBox(height: 10),
                Text(
                    'The SIP meets the stated minimum and the scheme is within your risk limit. '
                    'The score compares ${fund.peerCount} schemes in this category using three years of returns, costs and fund house diversity.'),
                const SizedBox(height: 10),
                for (final point in fund.points.entries)
                  Row(children: [
                    Expanded(child: Text(point.key)),
                    Text('${point.value.toStringAsFixed(1)} pts'),
                  ]),
                const Divider(),
                const Text(
                    'Peer statistics use the group’s median monthly returns. Fund house diversity does not measure overlap in holdings.'),
                const SizedBox(height: 10),
                Text(
                    'Largest decline over 3 years · ${_percent(fund.drawdown)}'),
                if (fund.benchmark != null)
                  Text('Scheme benchmark · ${fund.benchmark}'),
                Text(
                    'AMFI ${fund.code} · NAV ₹${fund.nav} on ${_date(fund.date)}'),
                Text(
                    'Expense ratio · ${_date(fund.expenseDate)}\nRisk data · ${_date(fund.riskDate)}'),
              ],
            ),
            Wrap(spacing: 8, runSpacing: 8, children: [
              TextButton.icon(
                  onPressed: () => _research(context,
                      FundHistoryScreen(codes: [fund.code], sip: fund.sip)),
                  icon: const Icon(Icons.show_chart),
                  label: const Text('Chart & compare')),
              TextButton.icon(
                  onPressed: () => _research(
                      context,
                      FundHistoryScreen(
                          codes: [fund.code],
                          sip: fund.sip,
                          startWithSip: true)),
                  icon: const Icon(Icons.history),
                  label: const Text('Backtest SIP')),
              if (url != null)
                OutlinedButton.icon(
                    onPressed: () async {
                      if (!await openGrowwStock(url) && context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(
                              content: Text('Could not open Groww.')),
                        );
                      }
                    },
                    icon: const Icon(Icons.open_in_new, size: 18),
                    label: const Text('View on Groww')),
            ]),
          ],
        ));
  }
}

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/section_frame.dart';
import '../../../data/models/recommendations.dart';
import '../providers/market_analysis_provider.dart';
import '../providers/fund_provider.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/investment_ui.dart';
import '../widgets/my_plan_view.dart';
import '../widgets/mutual_funds_view.dart';

class InvestmentRecommendationsScreen extends ConsumerStatefulWidget {
  const InvestmentRecommendationsScreen({super.key, this.isSection = false});
  final bool isSection;

  @override
  ConsumerState<InvestmentRecommendationsScreen> createState() =>
      _InvestmentRecommendationsScreenState();
}

class _InvestmentRecommendationsScreenState
    extends ConsumerState<InvestmentRecommendationsScreen> {
  int _tab = 0;

  @override
  Widget build(BuildContext context) {
    final asyncRecs = ref.watch(recommendationsProvider);
    final isRefreshing = ref.watch(marketRefreshProvider);
    Future<void> refresh() => refreshMarketView(context, ref, () async {
          await ref.read(recommendationsProvider.future);
        });
    final recommendations = asyncRecs.when(
      loading: () => const InvestmentLoading(),
      error: (error, _) => AnalysisErrorState(
          error: error, onRetry: () => ref.invalidate(recommendationsProvider)),
      data: (data) => RefreshIndicator(
          onRefresh: refresh, child: _RecommendationsBody(data: data)),
    );

    return SectionFrame(
      title: widget.isSection ? 'Investments' : 'Recommendations',
      eyebrow: 'Grow with intention',
      description: 'Your finances. Your risk profile. Your next step.',
      showBack: !widget.isSection,
      actions: [
        OutlinedButton.icon(
            onPressed: () => context.pushNamed('analysis'),
            icon: const Icon(Icons.manage_search, size: 18),
            label: const Text('Explore stocks'),
            style: OutlinedButton.styleFrom(
                minimumSize: const Size(48, 48), shape: const StadiumBorder())),
        if (_tab == 2)
          IconButton(
              onPressed: () => ref.invalidate(fundPortfolioProvider),
              icon: const Icon(Icons.refresh),
              tooltip: 'Refresh fund recommendations')
        else
          IconButton(
              onPressed: isRefreshing ? null : refresh,
              icon: MarketRefreshIcon(isRefreshing: isRefreshing),
              tooltip: isRefreshing
                  ? 'Refreshing market data'
                  : 'Refresh recommendations'),
      ],
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if (widget.isSection)
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
            child: Wrap(spacing: 8, runSpacing: 4, children: [
              for (final (index, label) in const [
                'My plan',
                'Recommendations',
                'Mutual Funds'
              ].indexed)
                ChoiceChip(
                  label: Text(label),
                  showCheckmark: false,
                  selected: _tab == index,
                  onSelected: (_) => setState(() => _tab = index),
                ),
            ]),
          ),
        Expanded(
            child: widget.isSection
                ? IndexedStack(index: _tab, children: [
                    TickerMode(
                        enabled: _tab == 0,
                        child: MyPlanView(onRefresh: refresh)),
                    TickerMode(enabled: _tab == 1, child: recommendations),
                    if (_tab == 2)
                      MutualFundsView(onPlan: () => setState(() => _tab = 0)),
                  ])
                : recommendations),
      ]),
    );
  }
}

class _RecommendationsBody extends StatelessWidget {
  const _RecommendationsBody({required this.data});
  final PersonalizedRecommendationResponse data;

  @override
  Widget build(BuildContext context) =>
      LayoutBuilder(builder: (context, bounds) {
        final wide = bounds.maxWidth >= 900;
        final overview = _FinancialContext(data: data);
        final allocation = _AllocationSection(allocation: data.allocation);
        return ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(bounds.maxWidth < 600 ? 20 : 36, 0,
              bounds.maxWidth < 600 ? 20 : 36, 80),
          children: [
            Wrap(
                spacing: 12,
                runSpacing: 12,
                alignment: WrapAlignment.spaceBetween,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  InvestmentTag(
                      data.hasRiskProfile
                          ? '${data.riskCategoryUsed} profile'
                          : 'Risk profile needed',
                      icon: Icons.tune_rounded),
                  AsOfStatusChip(
                      timestamp: DateTime.tryParse(
                          data.scanCompletedAt ?? data.generatedAt ?? ''),
                      isDemoMode: data.isDemoMode,
                      isStale: data.isStale),
                ]),
            if (data.warnings.isNotEmpty) ...[
              const SizedBox(height: 16),
              InvestmentPanel(
                  padding: 20,
                  child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Before you invest',
                            style: Theme.of(context).textTheme.titleSmall),
                        for (final note in data.warnings) ...[
                          const SizedBox(height: 8),
                          Text(note),
                        ],
                      ])),
            ],
            if (!data.hasRiskProfile) ...[
              const SizedBox(height: 16),
              InvestmentPanel(
                  child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                    const InvestmentHeading('Make it personal',
                        subtitle:
                            'Complete your risk profile to tailor these recommendations.'),
                    const SizedBox(height: 16),
                    FilledButton.tonal(
                        onPressed: () => context.pushNamed('riskQuestionnaire'),
                        child: const Text('Take Risk Questionnaire')),
                  ])),
            ],
            const SizedBox(height: 20),
            if (wide && data.allocation.allocations.isNotEmpty)
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(flex: 4, child: overview),
                const SizedBox(width: 20),
                Expanded(flex: 6, child: allocation),
              ])
            else ...[
              overview,
              if (data.allocation.allocations.isNotEmpty) ...[
                const SizedBox(height: 20),
                allocation,
              ],
            ],
            const SizedBox(height: 36),
            InvestmentHeading('Your investment shortlist',
                subtitle: 'Ranked by fit with your profile.',
                trailing:
                    InvestmentTag('${data.recommendations.length} ideas')),
            const SizedBox(height: 16),
            if (data.recommendations.isEmpty)
              const InvestmentPanel(
                  child: AnalysisEmptyState(
                      message: 'No recommendations available yet.',
                      subMessage:
                          'Check your risk profile and refresh market data.'))
            else
              InvestmentPanel(
                  padding: 0,
                  child: Column(children: [
                    for (var i = 0; i < data.recommendations.length; i++) ...[
                      if (i > 0) const Divider(height: 1),
                      _RecommendationRow(rec: data.recommendations[i]),
                    ],
                  ])),
            if (data.nonEquityGuidance.isNotEmpty) ...[
              const SizedBox(height: 36),
              const InvestmentHeading('Beyond equities',
                  subtitle: 'The other building blocks of your allocation.'),
              const SizedBox(height: 16),
              InvestmentPanel(
                  child: Column(children: [
                for (var i = 0; i < data.nonEquityGuidance.length; i++) ...[
                  if (i > 0) const Divider(height: 32),
                  _NonEquityRow(guidance: data.nonEquityGuidance[i]),
                ],
              ])),
            ],
            if (data.narrative.isNotEmpty) ...[
              const SizedBox(height: 32),
              const InvestmentHeading('The reasoning'),
              const SizedBox(height: 12),
              Align(
                  alignment: Alignment.centerLeft,
                  child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 760),
                      child: Text(data.narrative,
                          style: Theme.of(context)
                              .textTheme
                              .bodyMedium
                              ?.copyWith(height: 1.7)))),
            ],
            if (data.disclaimer.isNotEmpty) ...[
              const SizedBox(height: 28),
              const Divider(),
              const SizedBox(height: 16),
              Text(data.disclaimer,
                  style: Theme.of(context).textTheme.bodySmall),
            ],
          ],
        );
      });
}

class _FinancialContext extends StatelessWidget {
  const _FinancialContext({required this.data});
  final PersonalizedRecommendationResponse data;

  @override
  Widget build(BuildContext context) {
    final surplus = data.surplus;
    final emergency = switch (surplus.emergencyFundStatus) {
      'adequate' => 'Emergency fund adequate',
      'inadequate' => 'Build your emergency fund first',
      _ => 'Emergency fund not assessed',
    };
    return InvestmentPanel(
        child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const InvestmentHeading('Your investing capacity'),
        const SizedBox(height: 24),
        InvestmentMetric(
            'Estimated monthly surplus',
            surplus.sufficientData
                ? investmentMoney(surplus.monthlySurplus)
                : 'Not available',
            large: true),
        const SizedBox(height: 16),
        InvestmentTag(emergency,
            color: surplus.emergencyFundStatus == 'adequate'
                ? AppColors.success
                : null,
            icon: Icons.shield_outlined),
        if (surplus.emergencyMonthsCovered != null) ...[
          const SizedBox(height: 8),
          Text(
              '${surplus.emergencyMonthsCovered!.toStringAsFixed(1)} months of expenses covered',
              style: Theme.of(context).textTheme.bodySmall),
        ],
        if (!surplus.sufficientData) ...[
          const SizedBox(height: 12),
          const Text('Add statement history to estimate what you can invest.'),
          TextButton.icon(
              onPressed: () => context.pushNamed('statementUpload'),
              icon: const Icon(Icons.upload_file_outlined, size: 18),
              label: const Text('Upload statement')),
        ] else if (surplus.monthlySurplus <= 0) ...[
          const SizedBox(height: 12),
          const Text(
              'No investable surplus currently. Review your cash flow first.'),
        ],
        for (final note in surplus.constraintsApplied) ...[
          const SizedBox(height: 8),
          Text(note, style: Theme.of(context).textTheme.bodySmall),
        ],
        const Divider(height: 36),
        Wrap(
            spacing: 12,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text('Market context',
                  style: Theme.of(context).textTheme.titleSmall),
              InvestmentTag(data.regime.regime, icon: Icons.insights_outlined),
            ]),
        if (data.regime.description.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(data.regime.description,
              style: Theme.of(context)
                  .textTheme
                  .bodyMedium
                  ?.copyWith(height: 1.5)),
        ],
      ],
    ));
  }
}

class _AllocationSection extends StatelessWidget {
  const _AllocationSection({required this.allocation});
  final AllocationInfo allocation;
  static const _colors = [
    Color(0xFF7454B5),
    Color(0xFFA995E8),
    Color(0xFF5A897F),
    Color(0xFFBF9654)
  ];

  @override
  Widget build(BuildContext context) {
    final illustrative = allocation.totalMonthly <= 0;
    final buckets = allocation.allocations;
    final chart = SizedBox(
        width: 164,
        height: 164,
        child: Stack(alignment: Alignment.center, children: [
          ExcludeSemantics(
              child: PieChart(
                  PieChartData(
                      startDegreeOffset: -90,
                      centerSpaceRadius: 58,
                      sectionsSpace: 4,
                      pieTouchData: PieTouchData(enabled: false),
                      sections: [
                        for (var i = 0; i < buckets.length; i++)
                          if (buckets[i].weightPct > 0)
                            PieChartSectionData(
                                value: buckets[i].weightPct,
                                color: _colors[i % _colors.length],
                                radius: 20,
                                showTitle: false),
                      ]),
                  duration: Duration.zero)),
          Column(mainAxisSize: MainAxisSize.min, children: [
            Text('${buckets.where((b) => b.weightPct > 0).length}',
                style: Theme.of(context)
                    .textTheme
                    .headlineMedium
                    ?.copyWith(fontWeight: FontWeight.w600)),
            Text('asset classes', style: Theme.of(context).textTheme.bodySmall),
          ]),
        ]));
    final legend = Column(children: [
      for (var i = 0; i < buckets.length; i++)
        Padding(
            padding: const EdgeInsets.symmetric(vertical: 10),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Container(
                  width: 8,
                  height: 8,
                  margin: const EdgeInsets.only(top: 6),
                  decoration: BoxDecoration(
                      color: _colors[i % _colors.length],
                      shape: BoxShape.circle)),
              const SizedBox(width: 10),
              Expanded(
                  child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                    Text(buckets[i].assetClass,
                        style: Theme.of(context)
                            .textTheme
                            .bodyMedium
                            ?.copyWith(fontWeight: FontWeight.w600)),
                    const SizedBox(height: 4),
                    Text(
                        investmentMoney(illustrative
                            ? 10000 * buckets[i].weightPct / 100
                            : buckets[i].monthlyAmount),
                        style: Theme.of(context).textTheme.bodySmall),
                  ])),
              const SizedBox(width: 8),
              Text('${buckets[i].weightPct.toStringAsFixed(0)}%',
                  style: Theme.of(context).textTheme.titleSmall),
            ])),
    ]);
    return InvestmentPanel(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const InvestmentHeading('Recommended allocation'),
      const SizedBox(height: 8),
      Text(
          illustrative
              ? 'Illustrative amounts per ₹10,000'
              : '${investmentMoney(allocation.totalMonthly)} per month',
          style: Theme.of(context).textTheme.bodyMedium),
      const SizedBox(height: 20),
      LayoutBuilder(
          builder: (context, bounds) => bounds.maxWidth >= 440
              ? Row(children: [
                  chart,
                  const SizedBox(width: 28),
                  Expanded(child: legend)
                ])
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                      Center(child: chart),
                      const SizedBox(height: 12),
                      legend
                    ])),
      const Divider(height: 28),
      Text(
          'Based on a ${allocation.riskCategoryUsed} profile and a ${allocation.regimeUsed.toLowerCase()} market.',
          style: Theme.of(context).textTheme.bodySmall),
      for (final note in allocation.constraints) ...[
        const SizedBox(height: 8),
        Text(note, style: Theme.of(context).textTheme.bodySmall),
      ],
    ]));
  }
}

class _RecommendationRow extends StatelessWidget {
  const _RecommendationRow({required this.rec});
  final RecommendationCandidate rec;

  @override
  Widget build(BuildContext context) {
    final (label, color) = switch (rec.suitabilityStatus) {
      'suitable' => ('Suitable', AppColors.success),
      'caution' => ('Caution', AppColors.warning),
      'unsuitable' => ('Unsuitable', AppColors.error),
      _ => ('Suitability unavailable', AppColors.textMuted),
    };
    return InkWell(
      onTap: () => context
          .pushNamed('tickerDetail', pathParameters: {'symbol': rec.symbol}),
      child: Padding(
          padding: const EdgeInsets.all(24),
          child:
              Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Padding(
                  padding: const EdgeInsets.only(top: 3, right: 16),
                  child: Text(rec.rank.toString().padLeft(2, '0'),
                      style: Theme.of(context)
                          .textTheme
                          .titleMedium
                          ?.copyWith(color: AppColors.textMuted))),
              Expanded(
                  child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                    Text(rec.name,
                        style: Theme.of(context)
                            .textTheme
                            .titleMedium
                            ?.copyWith(fontWeight: FontWeight.w600)),
                    const SizedBox(height: 6),
                    Text(
                        [
                          rec.symbol,
                          rec.assetClassBucket,
                          if (rec.sector != null) rec.sector!
                        ].where((s) => s.isNotEmpty).join(' · '),
                        style: Theme.of(context).textTheme.bodySmall),
                  ])),
              const SizedBox(width: 12),
              const Icon(Icons.arrow_outward_rounded, size: 20),
            ]),
            const SizedBox(height: 20),
            Wrap(
                spacing: 28,
                runSpacing: 18,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  InvestmentMetric('Profile fit',
                      '${rec.personalizedScore.toStringAsFixed(0)}/100'),
                  InvestmentMetric(
                      'Opportunity',
                      rec.opportunityScore == null
                          ? 'N/A'
                          : '${rec.opportunityScore!.toStringAsFixed(0)}/100'),
                  InvestmentMetric(
                      'Latest price',
                      rec.latestPrice == null
                          ? 'N/A'
                          : investmentMoney(rec.latestPrice!)),
                  if (rec.priceChangePct != null)
                    PriceChangeWidget(changePct: rec.priceChangePct),
                  InvestmentTag(label, color: color),
                  RiskLevelChip(rec.riskLevel),
                ]),
            if (rec.keySignals.isNotEmpty) ...[
              const SizedBox(height: 18),
              Text(rec.keySignals.join(' · '),
                  style: Theme.of(context)
                      .textTheme
                      .bodyMedium
                      ?.copyWith(height: 1.5)),
            ],
            for (final note in rec.suitabilityNotes) ...[
              const SizedBox(height: 8),
              Text(note, style: Theme.of(context).textTheme.bodySmall),
            ],
          ])),
    );
  }
}

class _NonEquityRow extends StatelessWidget {
  const _NonEquityRow({required this.guidance});
  final NonEquityGuidance guidance;

  @override
  Widget build(BuildContext context) =>
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Wrap(
            spacing: 16,
            runSpacing: 12,
            alignment: WrapAlignment.spaceBetween,
            children: [
              Text(guidance.assetClass,
                  style: Theme.of(context).textTheme.titleMedium),
              InvestmentTag('${guidance.weightPct.toStringAsFixed(0)}% · '
                  '${investmentMoney(guidance.monthlyAmount <= 0 ? 10000 * guidance.weightPct / 100 : guidance.monthlyAmount)}'
                  '${guidance.monthlyAmount <= 0 ? ' per ₹10,000 (illustrative)' : ' / month'}'),
            ]),
        const SizedBox(height: 12),
        Text(guidance.description,
            style: Theme.of(context).textTheme.bodyMedium),
        if (guidance.rationale.isNotEmpty) ...[
          const SizedBox(height: 8),
          Text(guidance.rationale,
              style: Theme.of(context).textTheme.bodySmall),
        ],
      ]);
}

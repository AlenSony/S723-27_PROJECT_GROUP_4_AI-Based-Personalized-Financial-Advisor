import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/theme/dashboard_theme_tokens.dart';
import '../../../core/utils/currency_formatter.dart';
import '../../../core/widgets/dashboard/delta_chip.dart';
import '../../../core/widgets/dashboard/metric_card.dart';
import '../../../core/widgets/dashboard/month_picker_chip.dart';
import '../../../core/widgets/dashboard/widget_shell.dart';
import '../models/dashboard_models.dart';
import '../providers/dashboard_provider.dart';

class CashflowDetailScreen extends ConsumerWidget {
  const CashflowDetailScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final tokens = DashboardThemeTokens.of(context);
    final selectedMonth = ref.watch(dashboardMonthProvider);
    final cashflowAsync = ref.watch(dashboardCashflowProvider);

    return Scaffold(
      backgroundColor: tokens.background,
      appBar: AppBar(
        backgroundColor: tokens.background,
        elevation: 0,
        scrolledUnderElevation: 0,
        title: Text(
          'Cash Flow Map',
          style: tokens.headlineMedium,
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16.0),
            child: MonthPickerChip(
              selectedMonth: selectedMonth,
              onMonthChanged: (newMonth) {
                ref.read(dashboardMonthProvider.notifier).state = newMonth;
              },
            ),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(dashboardCashflowProvider);
        },
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 20.0),
          child: cashflowAsync.when(
            data: (data) => _buildContent(context, tokens, data),
            loading: () => const Center(
              child: Padding(
                padding: EdgeInsets.symmetric(vertical: 80.0),
                child: CircularProgressIndicator(),
              ),
            ),
            error: (err, _) => WidgetShell(
              status: WidgetStatus.error,
              errorMessage: 'Failed to load cashflow: $err',
              onRetry: () => ref.invalidate(dashboardCashflowProvider),
              child: const SizedBox.shrink(),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildContent(
    BuildContext context,
    DashboardThemeTokens tokens,
    DashboardCashflowData data,
  ) {
    if (data.nodes.isEmpty || data.links.isEmpty) {
      return WidgetShell(
        status: WidgetStatus.insufficientData,
        insufficientDataMessage:
            'No categorized transactions found for ${data.month} to map cashflow.',
        child: const SizedBox.shrink(),
      );
    }

    final isPositiveFlow = data.netFlow >= 0;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Top 3 Cash Flow Summary Cards
        Row(
          children: [
            Expanded(
              child: MetricCard(
                label: 'Total Inflow',
                value: CurrencyFormatter.formatRupees(data.totalInflow),
                icon: Icons.south_west_rounded,
                backgroundColor: tokens.surfaceElevated,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: MetricCard(
                label: 'Total Outflow',
                value: CurrencyFormatter.formatRupees(data.totalOutflow),
                icon: Icons.north_east_rounded,
                backgroundColor: tokens.surfaceElevated,
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        MetricCard(
          isHero: true,
          label: isPositiveFlow ? 'Net Surplus' : 'Net Deficit',
          value: CurrencyFormatter.formatRupees(data.netFlow.abs()),
          icon: isPositiveFlow ? Icons.trending_up_rounded : Icons.trending_down_rounded,
          backgroundColor: isPositiveFlow ? tokens.accentYellow : tokens.surfaceElevated,
          delta: DeltaChip(
            label: isPositiveFlow ? 'SURPLUS' : 'DEFICIT',
            sentiment: isPositiveFlow ? DeltaSentiment.positive : DeltaSentiment.negative,
            showIcon: false,
          ),
          caption: 'Direct balance from ${data.nodes.length} nodes across inflows and expense categories.',
        ),
        const SizedBox(height: 24),

        // Sankey Flow Canvas Card
        WidgetShell(
          title: 'Flow Network',
          subtitle: 'Visual distribution from income sources to spending buckets and savings.',
          child: SizedBox(
            height: 520,
            child: _SankeyChart(data: data),
          ),
        ),
      ],
    );
  }
}

class _SankeyChart extends StatelessWidget {
  final DashboardCashflowData data;
  const _SankeyChart({required this.data});

  @override
  Widget build(BuildContext context) {
    final tokens = DashboardThemeTokens.of(context);
    final nodes = <String>{};
    for (var l in data.links) {
      nodes.add(l.source);
      nodes.add(l.target);
    }
    final nodeList = nodes.toList()..sort();
    const colors = Colors.primaries;

    final colorMap = <String, Color>{};
    for (var i = 0; i < nodeList.length; i++) {
      if (nodeList[i] == 'Total Inflow') {
        colorMap[nodeList[i]] = tokens.ink;
      } else if (nodeList[i].contains('Surplus') || nodeList[i].contains('Savings')) {
        colorMap[nodeList[i]] = tokens.positive;
      } else if (nodeList[i].contains('Deficit') || nodeList[i].contains('Burn')) {
        colorMap[nodeList[i]] = tokens.negative;
      } else {
        colorMap[nodeList[i]] = colors[i % colors.length];
      }
    }

    final requiredHeight = (nodeList.length * 36.0).clamp(320.0, 1200.0);

    return Column(
      children: [
        Expanded(
          child: SingleChildScrollView(
            scrollDirection: Axis.vertical,
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: SizedBox(
                width: 620,
                height: requiredHeight,
                child: CustomPaint(
                  painter: _SankeyPainter(
                    data: data,
                    context: context,
                    colorMap: colorMap,
                  ),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(height: 16),
        Wrap(
          spacing: 10,
          runSpacing: 6,
          children: nodeList.map((n) {
            return Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 10,
                  height: 10,
                  decoration: BoxDecoration(
                    color: colorMap[n],
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
                const SizedBox(width: 5),
                Text(
                  n,
                  style: tokens.bodySmall.copyWith(
                    color: tokens.ink,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            );
          }).toList(),
        ),
      ],
    );
  }
}

class _SankeyPainter extends CustomPainter {
  final DashboardCashflowData data;
  final BuildContext context;
  final Map<String, Color> colorMap;

  _SankeyPainter({
    required this.data,
    required this.context,
    required this.colorMap,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final sources = <String>{};
    final targets = <String>{};
    for (var link in data.links) {
      sources.add(link.source);
      targets.add(link.target);
    }

    final leftNodes = sources.where((s) => !targets.contains(s)).toList();
    final rightNodes = targets.toList();

    const nodeWidth = 18.0;
    const nodeSpacing = 12.0;

    double nodeVal(String id, bool isSource) {
      return data.links
          .where((l) => isSource ? l.source == id : l.target == id)
          .fold(0.0, (sum, l) => sum + l.value);
    }

    final leftTotal = leftNodes.fold(0.0, (s, n) => s + nodeVal(n, true));
    final rightTotal = rightNodes.fold(0.0, (s, n) => s + nodeVal(n, false));

    final maxTotal = leftTotal > rightTotal ? leftTotal : rightTotal;
    if (maxTotal == 0) return;

    final maxNodes = leftNodes.length > rightNodes.length ? leftNodes.length : rightNodes.length;
    final usableHeight = (size.height - (nodeSpacing * maxNodes)).clamp(10.0, double.infinity);
    final scale = usableHeight / maxTotal;

    final nodeRects = <String, Rect>{};

    double y = 0;
    for (var n in leftNodes) {
      final h = nodeVal(n, true) * scale;
      nodeRects[n] = Rect.fromLTWH(0, y, nodeWidth, h.clamp(4.0, double.infinity));
      y += h + nodeSpacing;
    }

    y = 0;
    for (var n in rightNodes) {
      final h = nodeVal(n, false) * scale;
      nodeRects[n] = Rect.fromLTWH(size.width - nodeWidth, y, nodeWidth, h.clamp(4.0, double.infinity));
      y += h + nodeSpacing;
    }

    final paintLink = Paint()..style = PaintingStyle.fill;
    final sourceOffsets = <String, double>{};
    final targetOffsets = <String, double>{};

    for (var link in data.links) {
      final sourceRect = nodeRects[link.source];
      final targetRect = nodeRects[link.target];
      if (sourceRect == null || targetRect == null) continue;

      final sy = sourceRect.top + (sourceOffsets[link.source] ?? 0);
      final ty = targetRect.top + (targetOffsets[link.target] ?? 0);
      final lh = (link.value * scale).clamp(2.0, double.infinity);

      final path = Path();
      path.moveTo(sourceRect.right, sy);
      path.cubicTo(
        sourceRect.right + size.width * 0.4, sy,
        targetRect.left - size.width * 0.4, ty,
        targetRect.left, ty,
      );
      path.lineTo(targetRect.left, ty + lh);
      path.cubicTo(
        targetRect.left - size.width * 0.4, ty + lh,
        sourceRect.right + size.width * 0.4, sy + lh,
        sourceRect.right, sy + lh,
      );
      path.close();

      paintLink.color = (colorMap[link.source] ?? Colors.blue).withValues(alpha: 0.35);
      canvas.drawPath(path, paintLink);

      sourceOffsets[link.source] = (sourceOffsets[link.source] ?? 0) + lh;
      targetOffsets[link.target] = (targetOffsets[link.target] ?? 0) + lh;
    }

    final paintNode = Paint();
    for (var entry in nodeRects.entries) {
      paintNode.color = colorMap[entry.key] ?? Colors.blue;
      canvas.drawRRect(
        RRect.fromRectAndRadius(entry.value, const Radius.circular(4)),
        paintNode,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}

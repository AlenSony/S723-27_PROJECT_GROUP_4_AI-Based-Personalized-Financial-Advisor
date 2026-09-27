import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/dashboard_provider.dart';
import '../models/dashboard_models.dart';

class SankeyFlowWidget extends ConsumerWidget {
  const SankeyFlowWidget({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final sankeyAsync = ref.watch(sankeyDataProvider);

    return Card(
      elevation: 2,
      margin: const EdgeInsets.all(16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Text(
                    'Cashflow Overview',
                    style: Theme.of(context).textTheme.titleLarge,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                _MonthSelector(),
              ],
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 500,
              child: sankeyAsync.when(
                data: (data) {
                  if (data.nodes.isEmpty || data.links.isEmpty) {
                    return const Center(
                      child: Text('No data for this period.'),
                    );
                  }
                  return _SankeyChart(data: data);
                },
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (e, st) => Center(child: Text('Error: $e')),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MonthSelector extends ConsumerWidget {
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final selectedMonth = ref.watch(dashboardMonthProvider);
    
    // Just generate last 12 months for simplicity
    final now = DateTime.now();
    final months = List.generate(12, (index) {
      final d = DateTime(now.year, now.month - index, 1);
      return '${d.year}-${d.month.toString().padLeft(2, '0')}';
    });

    if (!months.contains(selectedMonth)) {
      months.insert(0, selectedMonth);
    }

    return DropdownButton<String>(
      value: selectedMonth,
      items: months.map((m) {
        return DropdownMenuItem(value: m, child: Text(m));
      }).toList(),
      onChanged: (val) {
        if (val != null) {
          ref.read(dashboardMonthProvider.notifier).state = val;
        }
      },
    );
  }
}

class _SankeyChart extends StatelessWidget {
  final SankeyData data;
  const _SankeyChart({required this.data});

  @override
  Widget build(BuildContext context) {
    final nodes = <String>{};
    for (var l in data.links) {
      nodes.add(l.source);
      nodes.add(l.target);
    }
    final nodeList = nodes.toList()..sort();
    final colors = Colors.primaries;

    final colorMap = <String, Color>{};
    for (var i = 0; i < nodeList.length; i++) {
      colorMap[nodeList[i]] = colors[i % colors.length];
    }

    final requiredHeight = (nodeList.length * 40.0).clamp(300.0, 1500.0);

    return Column(
      children: [
        Expanded(
          child: SingleChildScrollView(
            scrollDirection: Axis.vertical,
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: SizedBox(
                width: 600,
                height: requiredHeight,
                child: CustomPaint(
                  painter: _SankeyPainter(data: data, context: context, colorMap: colorMap),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(height: 16),
        Wrap(
          spacing: 8,
          runSpacing: 4,
          children: nodeList.map((n) => Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(width: 12, height: 12, color: colorMap[n]),
              const SizedBox(width: 4),
              Text(n, style: const TextStyle(fontSize: 10)),
            ],
          )).toList(),
        )
      ],
    );
  }
}

class _SankeyPainter extends CustomPainter {
  final SankeyData data;
  final BuildContext context;
  final Map<String, Color> colorMap;

  _SankeyPainter({required this.data, required this.context, required this.colorMap});

  @override
  void paint(Canvas canvas, Size size) {
    // Basic 2-column Sankey layout
    final sources = <String>{};
    final targets = <String>{};
    double totalValue = 0;
    
    for (var link in data.links) {
      sources.add(link.source);
      targets.add(link.target);
      totalValue += link.value;
    }
    
    // In cashflow, some nodes might be purely sources, some purely targets.
    // Left column: purely sources
    // Right column: purely targets (or anything that is a target)
    final leftNodes = sources.where((s) => !targets.contains(s)).toList();
    final rightNodes = targets.toList();
    
    // Calculate node heights
    final nodeWidth = 20.0;
    final nodeSpacing = 10.0;
    
    // Function to calculate sum of values for a node (as source or target)
    double nodeVal(String id, bool isSource) {
      return data.links
          .where((l) => isSource ? l.source == id : l.target == id)
          .fold(0.0, (sum, l) => sum + l.value);
    }
    
    final leftTotal = leftNodes.fold(0.0, (s, n) => s + nodeVal(n, true));
    final rightTotal = rightNodes.fold(0.0, (s, n) => s + nodeVal(n, false));
    
    final maxTotal = leftTotal > rightTotal ? leftTotal : rightTotal;
    if (maxTotal == 0) return;
    
    final usableHeight = (size.height - (nodeSpacing * (leftNodes.length > rightNodes.length ? leftNodes.length : rightNodes.length))).clamp(10.0, double.infinity);
    final scale = usableHeight / maxTotal;
    
    // Layout nodes
    final nodeRects = <String, Rect>{};
    
    double y = 0;
    for (var n in leftNodes) {
      final h = nodeVal(n, true) * scale;
      nodeRects[n] = Rect.fromLTWH(0, y, nodeWidth, h);
      y += h + nodeSpacing;
    }
    
    y = 0;
    for (var n in rightNodes) {
      final h = nodeVal(n, false) * scale;
      nodeRects[n] = Rect.fromLTWH(size.width - nodeWidth, y, nodeWidth, h);
      y += h + nodeSpacing;
    }
    
    // Draw links
    final paintLink = Paint()..style = PaintingStyle.fill;
      
    // Track offsets for links
    final sourceOffsets = <String, double>{};
    final targetOffsets = <String, double>{};
    
    for (var link in data.links) {
      final sourceRect = nodeRects[link.source];
      final targetRect = nodeRects[link.target];
      if (sourceRect == null || targetRect == null) continue;
      
      final sy = sourceRect.top + (sourceOffsets[link.source] ?? 0);
      final ty = targetRect.top + (targetOffsets[link.target] ?? 0);
      final lh = link.value * scale;
      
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
      
      paintLink.color = (colorMap[link.source] ?? Colors.blue).withOpacity(0.4);
      canvas.drawPath(path, paintLink);
      
      sourceOffsets[link.source] = (sourceOffsets[link.source] ?? 0) + lh;
      targetOffsets[link.target] = (targetOffsets[link.target] ?? 0) + lh;
    }
    
    // Draw nodes
    final paintNode = Paint();
    for (var entry in nodeRects.entries) {
      paintNode.color = colorMap[entry.key] ?? Colors.blue;
      canvas.drawRect(entry.value, paintNode);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}

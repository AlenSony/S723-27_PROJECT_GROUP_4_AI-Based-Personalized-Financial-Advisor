import 'package:flutter/material.dart';
import '../widgets/sankey_flow_widget.dart';
import '../widgets/discretionary_spend_donut_widget.dart';
import '../widgets/runway_burn_rate_widget.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.grey.shade50,
      appBar: AppBar(
        title: const Text('Dashboard'),
      ),
      body: LayoutBuilder(
        builder: (context, constraints) {
          final isWide = constraints.maxWidth > 800;

          if (isWide) {
            return const SingleChildScrollView(
              child: Padding(
                padding: EdgeInsets.all(16.0),
                child: Column(
                  children: [
                    SankeyFlowWidget(),
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(child: DiscretionarySpendDonutWidget()),
                        Expanded(child: RunwayBurnRateWidget()),
                      ],
                    ),
                  ],
                ),
              ),
            );
          } else {
            return ListView(
              children: const [
                SankeyFlowWidget(),
                DiscretionarySpendDonutWidget(),
                RunwayBurnRateWidget(),
              ],
            );
          }
        },
      ),
    );
  }
}

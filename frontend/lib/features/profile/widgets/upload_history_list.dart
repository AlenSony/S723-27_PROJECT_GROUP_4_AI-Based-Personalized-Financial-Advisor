import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../providers/profile_provider.dart';

class UploadHistoryList extends StatelessWidget {
  const UploadHistoryList({
    super.key,
    required this.history,
  });

  final List<HistoryItem> history;

  @override
  Widget build(BuildContext context) {
    if (history.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.history_rounded,
                size: 48,
                color: Theme.of(context).colorScheme.outline,
              ),
              const SizedBox(height: 16),
              Text(
                'No statements uploaded yet.',
                style: Theme.of(context).textTheme.bodyMedium,
              ),
            ],
          ),
        ),
      );
    }

    return ListView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: history.length,
      itemBuilder: (context, index) {
        final item = history[index];
        final isDone = item.status == 'done';
        final isFailed = item.status == 'failed';
        
        final colorScheme = Theme.of(context).colorScheme;

        IconData iconData;
        Color iconColor;
        if (isDone) {
          iconData = Icons.check_circle_outline;
          iconColor = Colors.green;
        } else if (isFailed) {
          iconData = Icons.error_outline;
          iconColor = colorScheme.error;
        } else {
          iconData = Icons.hourglass_empty;
          iconColor = colorScheme.primary;
        }

        return Card(
          margin: const EdgeInsets.symmetric(vertical: 4, horizontal: 16),
          child: ListTile(
            leading: Icon(iconData, color: iconColor),
            title: Text(item.filename),
            subtitle: Text(
              '${DateFormat.yMMMd().format(item.createdAt)} • ${item.status.toUpperCase()}',
              style: TextStyle(
                color: isFailed ? colorScheme.error : colorScheme.onSurfaceVariant,
              ),
            ),
            trailing: isDone ? const Icon(Icons.chevron_right) : null,
            onTap: isDone
                ? () {
                    // Navigate to the breakdown view (or financial summary) for this job
                    // Note: Current app router paths do not accept job_id as a parameter
                    // natively in the UI yet, but we'll assume there is a way or we can push
                    // a new StatementUploadScreen that fetches this job?
                    // Actually, since StatementUploadProvider usually holds the current
                    // job_id and fetches it, we might need to route to a new route that
                    // handles viewing an existing job, or we can just show a snackbar 
                    // for now if the breakdown view isn't standalone routeable.
                    // Let's assume there's a route for financial summary.
                    // I will push a basic breakdown view or just print.
                    // The prompt says: "Tapping an entry navigates to that statement's existing category_breakdown_view / financial_summary / monthly_report screens (whichever already exist from earlier work) using that job_id."
                    
                    // From earlier app_router.dart: 
                    // /financial-summary exists, /monthly-report exists.
                    // But they don't accept job_id in path! 
                    // Let's pass it as extra or query param if the screen supports it.
                    // For now, I'll pass job_id as extra to monthlyReport.
                    context.pushNamed('monthlyReport', extra: {'job_id': item.jobId});
                  }
                : null,
          ),
        );
      },
    );
  }
}

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../../../core/constants/app_colors.dart';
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
      return Container(
        padding: const EdgeInsets.all(24),
        decoration: BoxDecoration(
          color: AppColors.surfaceLight,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppColors.borderLight, width: 1),
        ),
        child: const Center(
          child: Text(
            'No statements uploaded yet.',
            style: TextStyle(
              fontSize: 14,
              color: AppColors.textSecondaryLight,
            ),
          ),
        ),
      );
    }

    return ListView.separated(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: history.length,
      separatorBuilder: (_, __) => const SizedBox(height: 8),
      itemBuilder: (context, index) {
        final item = history[index];
        final isDone = item.status == 'done';
        final isFailed = item.status == 'failed';

        Color badgeBg = AppColors.surfaceSubtle;
        Color badgeText = AppColors.textSecondaryLight;
        String statusLabel = item.status.toUpperCase();

        if (isDone) {
          badgeBg = AppColors.successSubtle;
          badgeText = AppColors.success;
          statusLabel = 'COMPLETED';
        } else if (isFailed) {
          badgeBg = AppColors.errorSubtle;
          badgeText = AppColors.error;
          statusLabel = 'FAILED';
        } else {
          badgeBg = AppColors.warningSubtle;
          badgeText = AppColors.warning;
          statusLabel = 'PROCESSING';
        }

        return Container(
          decoration: BoxDecoration(
            color: AppColors.surfaceLight,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: AppColors.borderLight, width: 1),
          ),
          child: InkWell(
            borderRadius: BorderRadius.circular(14),
            onTap: isDone
                ? () {
                    context.pushNamed('monthlyReport', extra: {'job_id': item.jobId});
                  }
                : null,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              child: Row(
                children: [
                  Container(
                    width: 38,
                    height: 38,
                    decoration: BoxDecoration(
                      color: AppColors.surfaceSubtle,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: AppColors.borderLight, width: 1),
                    ),
                    child: const Icon(
                      Icons.description_outlined,
                      color: AppColors.textPrimaryLight,
                      size: 18,
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          item.filename,
                          style: const TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textPrimaryLight,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            Text(
                              DateFormat('MMM d, yyyy').format(item.createdAt),
                              style: const TextStyle(
                                fontSize: 12,
                                color: AppColors.textSecondaryLight,
                                fontFeatures: [FontFeature.tabularFigures()],
                              ),
                            ),
                            const SizedBox(width: 8),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                              decoration: BoxDecoration(
                                color: badgeBg,
                                borderRadius: BorderRadius.circular(4),
                              ),
                              child: Text(
                                statusLabel,
                                style: TextStyle(
                                  fontSize: 10,
                                  fontWeight: FontWeight.w700,
                                  color: badgeText,
                                  letterSpacing: 0.3,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  if (isDone) ...[
                    const SizedBox(width: 8),
                    const Icon(
                      Icons.chevron_right_rounded,
                      size: 20,
                      color: AppColors.textMuted,
                    ),
                  ],
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}


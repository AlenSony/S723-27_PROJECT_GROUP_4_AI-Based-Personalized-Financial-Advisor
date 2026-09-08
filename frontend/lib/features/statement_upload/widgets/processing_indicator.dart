import 'dart:async';
import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';

/// Clean minimalist waiting indicator shown while the backend processes the statement.
///
/// Features a thin linear progress bar (height: 4) and cycling stage labels.
class ProcessingIndicator extends StatefulWidget {
  const ProcessingIndicator({super.key});

  @override
  State<ProcessingIndicator> createState() => _ProcessingIndicatorState();
}

class _ProcessingIndicatorState extends State<ProcessingIndicator> {
  static const _stages = [
    'Verifying document structure…',
    'Extracting transaction ledger…',
    'Categorizing expenses & income…',
    'Computing monthly cash flow…',
    'Finalizing financial overview…',
  ];

  int _stageIndex = 0;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(milliseconds: 2500), (_) {
      if (mounted) {
        setState(() {
          _stageIndex = (_stageIndex + 1) % _stages.length;
        });
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Center(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 36, vertical: 48),
        child: Container(
          padding: const EdgeInsets.all(32),
          decoration: BoxDecoration(
            color: AppColors.surfaceLight,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: AppColors.borderLight, width: 1),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Stylized processing icon badge
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(
                  color: AppColors.surfaceSubtle,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: AppColors.borderLight, width: 1),
                ),
                child: const Icon(
                  Icons.sync_rounded,
                  size: 26,
                  color: AppColors.textPrimaryLight,
                ),
              ),

              const SizedBox(height: 24),

              Text(
                'Analyzing Bank Statement',
                style: textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimaryLight,
                ),
                textAlign: TextAlign.center,
              ),

              const SizedBox(height: 20),

              // Thin linear progress bar
              ClipRRect(
                borderRadius: BorderRadius.circular(2),
                child: const SizedBox(
                  height: 4,
                  width: double.infinity,
                  child: LinearProgressIndicator(
                    backgroundColor: AppColors.borderLight,
                    valueColor: AlwaysStoppedAnimation<Color>(AppColors.primary),
                  ),
                ),
              ),

              const SizedBox(height: 20),

              // Cycling stage text
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 350),
                child: Text(
                  _stages[_stageIndex],
                  key: ValueKey(_stageIndex),
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w500,
                    color: AppColors.textSecondaryLight,
                  ),
                  textAlign: TextAlign.center,
                ),
              ),

              const SizedBox(height: 8),

              Text(
                'Your data is processed securely and in-memory.',
                style: textTheme.bodySmall?.copyWith(
                  color: AppColors.textMuted,
                  fontSize: 12,
                ),
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      ),
    );
  }
}


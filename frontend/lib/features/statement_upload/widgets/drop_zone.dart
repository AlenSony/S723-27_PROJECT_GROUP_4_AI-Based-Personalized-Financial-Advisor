import 'dart:io' show Platform;

import 'package:desktop_drop/desktop_drop.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/dashed_border_painter.dart';
import '../../auth/providers/auth_provider.dart';
import '../providers/statement_upload_provider.dart';

// Profile can stay mounted behind the upload route in the navigation shell.
// Keep both fields in sync with the alias sent by the shared upload notifier.
final _accountController = Provider.autoDispose<TextEditingController>((ref) {
  ref.watch(authSessionTokenProvider);
  final upload = ref.watch(statementUploadProvider.notifier);
  final controller = TextEditingController(text: upload.accountLabel);
  ref.onDispose(controller.dispose);
  return controller;
});

class StatementAccountField extends ConsumerWidget {
  const StatementAccountField({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) => TextField(
        controller: ref.watch(_accountController),
        maxLength: 128,
        decoration: const InputDecoration(
          labelText: 'Account label',
          helperText: 'Reuse this account’s label for every statement and its '
              'loans. Leave blank for the default account.',
          helperMaxLines: 3,
          counterText: '',
        ),
        onChanged: (value) =>
            ref.read(statementUploadProvider.notifier).accountLabel = value,
      );
}

class DropZone extends ConsumerStatefulWidget {
  const DropZone({super.key});

  @override
  ConsumerState<DropZone> createState() => _DropZoneState();
}

class _DropZoneState extends ConsumerState<DropZone> {
  bool _isDragging = false;

  bool get _supportsDragDrop =>
      kIsWeb || Platform.isWindows || Platform.isMacOS || Platform.isLinux;

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(statementUploadProvider);
    final notifier = ref.read(statementUploadProvider.notifier);

    Widget content;

    if (state is FileSelected) {
      content = _SelectedFileCard(
        file: state.file,
        onClear: notifier.reset,
        onCategorize: notifier.upload,
      );
    } else {
      content = _DropTarget(
        isDragging: _isDragging,
        supportsDragDrop: _supportsDragDrop,
        onPickFile: notifier.pickFile,
      );
    }

    if (!_supportsDragDrop || state is FileSelected) {
      return content;
    }

    return DropTarget(
      onDragEntered: (_) => setState(() => _isDragging = true),
      onDragExited: (_) => setState(() => _isDragging = false),
      onDragDone: (details) async {
        setState(() => _isDragging = false);
        if (details.files.isEmpty) return;
        final xFile = details.files.first;
        final name = xFile.name;
        final ext = name.split('.').last.toLowerCase();

        if (ext != 'pdf' && ext != 'csv') {
          ref.read(statementUploadProvider.notifier).setFailure(
                'Unsupported file format. Please drop a PDF or CSV bank statement.',
              );
          return;
        }

        final size = await xFile.length();
        final bytes = await xFile.readAsBytes();
        final platformFile = PlatformFile(
          path: xFile.path,
          name: name,
          size: size,
          bytes: bytes,
        );

        ref.read(statementUploadProvider.notifier).selectDroppedFile(platformFile);
      },
      child: content,
    );
  }
}

// ── Drop target area (idle state with dashed border) ─────────────────────────

class _DropTarget extends StatelessWidget {
  const _DropTarget({
    required this.isDragging,
    required this.supportsDragDrop,
    required this.onPickFile,
  });

  final bool isDragging;
  final bool supportsDragDrop;
  final VoidCallback onPickFile;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    final headline = supportsDragDrop
        ? 'Drag PDF or CSV statement here\nor click to browse files'
        : 'Tap to select bank statement';

    return DashedBorderContainer(
      color: isDragging ? AppColors.primary : const Color(0xFFCBD5E1),
      strokeWidth: isDragging ? 2.0 : 1.5,
      dashWidth: 7.0,
      dashSpace: 4.0,
      borderRadius: 16.0,
      fillColor: isDragging ? const Color(0xFFF1F5F9) : AppColors.surfaceSubtle,
      padding: EdgeInsets.zero,
      child: InkWell(
        onTap: onPickFile,
        borderRadius: BorderRadius.circular(16),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 44, horizontal: 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Dedicated upload icon badge
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: AppColors.borderLight, width: 1),
                ),
                child: const Icon(
                  Icons.cloud_upload_outlined,
                  size: 26,
                  color: AppColors.textPrimaryLight,
                ),
              ),

              const SizedBox(height: 20),

              Text(
                headline,
                style: textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                  color: AppColors.textPrimaryLight,
                  height: 1.3,
                ),
                textAlign: TextAlign.center,
              ),

              const SizedBox(height: 8),

              Text(
                'Supports PDF or CSV statements · Up to 15 MB',
                style: textTheme.bodySmall?.copyWith(
                  color: AppColors.textMuted,
                  fontFeatures: AppColors.tabularFigures,
                ),
              ),

              const SizedBox(height: 16),

              // Format pills
              const Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  _FormatPill(label: 'PDF'),
                  SizedBox(width: 8),
                  _FormatPill(label: 'CSV'),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _FormatPill extends StatelessWidget {
  const _FormatPill({required this.label});
  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: AppColors.borderLight, width: 1),
      ),
      child: Text(
        label,
        style: const TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w600,
          color: AppColors.textSecondaryLight,
          letterSpacing: 0.5,
        ),
      ),
    );
  }
}

// ── Selected file confirmation card (uploaded state) ──────────────────────────

class _SelectedFileCard extends StatelessWidget {
  const _SelectedFileCard({
    required this.file,
    required this.onClear,
    required this.onCategorize,
  });

  final PlatformFile file;
  final VoidCallback onClear;
  final VoidCallback onCategorize;

  String _formatSize(int bytes) {
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(1)} KB';
    return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final ext = file.extension?.toLowerCase() ?? '';
    final isPdf = ext == 'pdf';

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: AppColors.surfaceLight,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: isPdf ? AppColors.errorSubtle : AppColors.successSubtle,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: isPdf
                        ? AppColors.error.withValues(alpha: 0.2)
                        : AppColors.success.withValues(alpha: 0.2),
                    width: 1,
                  ),
                ),
                child: Icon(
                  isPdf ? Icons.picture_as_pdf_outlined : Icons.table_chart_outlined,
                  color: isPdf ? AppColors.error : AppColors.success,
                  size: 24,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      file.name,
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textPrimaryLight,
                      ),
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 3),
                    Row(
                      children: [
                        Text(
                          _formatSize(file.size),
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppColors.textSecondaryLight,
                            fontFeatures: [FontFeature.tabularFigures()],
                          ),
                        ),
                        const SizedBox(width: 8),
                        Container(
                          width: 3,
                          height: 3,
                          decoration: const BoxDecoration(
                            color: AppColors.textMuted,
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 8),
                        Text(
                          'Ready to process',
                          style: textTheme.bodySmall?.copyWith(
                            color: AppColors.success,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              // Delete / clear action
              IconButton(
                icon: const Icon(Icons.delete_outline_rounded, size: 20),
                onPressed: onClear,
                tooltip: 'Remove file',
                color: AppColors.textSecondaryLight,
              ),
            ],
          ),

          const SizedBox(height: 24),

          // Action button
          SizedBox(
            height: 52,
            child: ElevatedButton(
              onPressed: onCategorize,
              style: ElevatedButton.styleFrom(
                backgroundColor: AppColors.primary,
                foregroundColor: Colors.white,
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
              child: const Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(Icons.auto_awesome_rounded, size: 18),
                  SizedBox(width: 10),
                  Text(
                    'Process Statement',
                    style: TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}


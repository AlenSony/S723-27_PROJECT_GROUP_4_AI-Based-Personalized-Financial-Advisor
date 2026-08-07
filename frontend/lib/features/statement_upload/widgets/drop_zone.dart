/// File pick / drag-and-drop zone.
///
/// Platform behaviour:
///   Desktop / Web  → [DropTarget] from desktop_drop + tap-to-browse
///                    Copy: "Drag a file here or tap to browse"
///   Mobile         → Tap-to-browse only
///                    Copy: "Tap to select a file"
///
/// When a file is in [FileSelected] state, the zone switches to a confirmation
/// card showing the filename and size, with a "Categorize my statement" CTA.
/// Auto-upload is intentionally disabled — the user must confirm.
import 'dart:io' show Platform;

import 'package:desktop_drop/desktop_drop.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/statement_upload_provider.dart';

class DropZone extends ConsumerStatefulWidget {
  const DropZone({super.key});

  @override
  ConsumerState<DropZone> createState() => _DropZoneState();
}

class _DropZoneState extends ConsumerState<DropZone> {
  bool _isDragging = false;

  /// True on platforms where drag-and-drop is supported.
  bool get _supportsDragDrop =>
      kIsWeb || Platform.isWindows || Platform.isMacOS || Platform.isLinux;

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(statementUploadProvider);
    final notifier = ref.read(statementUploadProvider.notifier);
    final colorScheme = Theme.of(context).colorScheme;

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

    // Wrap with DropTarget on desktop/web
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
            'Unsupported file type. Please drop a PDF or CSV bank statement.',
          );
          return;
        }

        // Delegate to FilePicker for a consistent PlatformFile; on desktop we
        // can also directly build one from the dropped XFile path.
        // We use a helper to convert XFile → PlatformFile:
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
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: _isDragging
                ? colorScheme.primary
                : colorScheme.outline.withValues(alpha: 0.3),
            width: _isDragging ? 2 : 1.5,
          ),
          color: _isDragging
              ? colorScheme.primary.withValues(alpha: 0.06)
              : Colors.transparent,
        ),
        child: content,
      ),
    );
  }
}

// ── Drop target area (idle state) ─────────────────────────────────────────────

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
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    final headline = supportsDragDrop
        ? 'Drag a file here\nor tap to browse'
        : 'Tap to select a file';

    return InkWell(
      onTap: onPickFile,
      borderRadius: BorderRadius.circular(20),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 32),
        decoration: supportsDragDrop
            ? null
            : BoxDecoration(
                borderRadius: BorderRadius.circular(20),
                border: Border.all(
                  color: colorScheme.outline.withValues(alpha: 0.3),
                  width: 1.5,
                ),
              ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Upload icon
            AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              width: 72,
              height: 72,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: isDragging
                    ? colorScheme.primary.withValues(alpha: 0.15)
                    : colorScheme.primary.withValues(alpha: 0.08),
              ),
              child: Icon(
                isDragging
                    ? Icons.file_download_rounded
                    : Icons.upload_file_rounded,
                size: 36,
                color: colorScheme.primary,
              ),
            ),

            const SizedBox(height: 20),

            Text(
              headline,
              style: textTheme.titleMedium?.copyWith(
                color: isDragging ? colorScheme.primary : null,
              ),
              textAlign: TextAlign.center,
            ),

            const SizedBox(height: 8),

            Text(
              'PDF or CSV · up to 15 MB',
              style: textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

// ── Selected file confirmation card ──────────────────────────────────────────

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
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    final ext = file.extension?.toLowerCase() ?? '';
    final icon = ext == 'pdf'
        ? Icons.picture_as_pdf_rounded
        : Icons.table_chart_rounded;

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: colorScheme.primary.withValues(alpha: 0.06),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: colorScheme.primary.withValues(alpha: 0.25),
          width: 1.5,
        ),
      ),
      child: Column(
        children: [
          Row(
            children: [
              Icon(icon, color: colorScheme.primary, size: 32),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      file.name,
                      style: textTheme.titleSmall,
                      overflow: TextOverflow.ellipsis,
                    ),
                    Text(
                      _formatSize(file.size),
                      style: textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
              // Clear button
              IconButton(
                icon: const Icon(Icons.close_rounded),
                onPressed: onClear,
                tooltip: 'Remove file',
                color: colorScheme.onSurface.withValues(alpha: 0.5),
              ),
            ],
          ),

          const SizedBox(height: 16),

          ElevatedButton.icon(
            onPressed: onCategorize,
            icon: const Icon(Icons.auto_awesome_rounded, size: 18),
            label: const Text('Categorize my statement'),
            style: ElevatedButton.styleFrom(
              minimumSize: const Size(double.infinity, 48),
            ),
          ),
        ],
      ),
    );
  }
}

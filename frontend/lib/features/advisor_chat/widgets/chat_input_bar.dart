/// Input bar for typing chat messages to the financial advisor.
///
/// Features:
/// - Clean 1px border rounded text field with focused ink border (#0F172A).
/// - Secondary attachment action button.
/// - Flat circular ink action button with loading spinner when sending.
/// - High-clarity recommendation context pill with dismiss action.
import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';

class ChatInputBar extends StatefulWidget {
  const ChatInputBar({
    super.key,
    required this.onSend,
    required this.isSending,
    this.recommendationTitle,
    this.onClearContext,
    this.onAttachFile,
  });

  final void Function(String message) onSend;
  final bool isSending;
  final String? recommendationTitle;
  final VoidCallback? onClearContext;
  final VoidCallback? onAttachFile;

  @override
  State<ChatInputBar> createState() => _ChatInputBarState();
}

class _ChatInputBarState extends State<ChatInputBar> {
  final _controller = TextEditingController();
  final _focusNode = FocusNode();
  bool _hasText = false;

  @override
  void initState() {
    super.initState();
    _controller.addListener(_onTextChanged);
  }

  void _onTextChanged() {
    final hasText = _controller.text.trim().isNotEmpty;
    if (hasText != _hasText) {
      setState(() => _hasText = hasText);
    }
  }

  @override
  void dispose() {
    _controller.removeListener(_onTextChanged);
    _controller.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  void _handleSend() {
    final text = _controller.text.trim();
    if (text.isEmpty || widget.isSending) return;

    widget.onSend(text);
    _controller.clear();
    _focusNode.requestFocus();
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        color: AppColors.surface,
        border: Border(
          top: BorderSide(
            color: AppColors.border,
            width: 1,
          ),
        ),
      ),
      child: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // ── Recommendation Context Pill ─────────────────────────────────
            if (widget.recommendationTitle != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 10, 16, 2),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  decoration: BoxDecoration(
                    color: AppColors.surfaceLayer,
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: AppColors.border, width: 1),
                  ),
                  child: Row(
                    children: [
                      const Icon(
                        Icons.insights_rounded,
                        size: 15,
                        color: AppColors.primary,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          widget.recommendationTitle!,
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                            color: AppColors.textPrimary,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                      const SizedBox(width: 6),
                      if (widget.onClearContext != null)
                        InkWell(
                          onTap: widget.onClearContext,
                          borderRadius: BorderRadius.circular(12),
                          child: const Padding(
                            padding: EdgeInsets.all(2),
                            child: Icon(
                              Icons.close_rounded,
                              size: 16,
                              color: AppColors.textMuted,
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),

            // ── Input Row ───────────────────────────────────────────────────
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 10),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  // Attachment action button
                  Padding(
                    padding: const EdgeInsets.only(bottom: 2),
                    child: IconButton(
                      onPressed: widget.isSending
                          ? null
                          : (widget.onAttachFile ??
                              () {
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(
                                    content: Text('Attach financial document or statement'),
                                    duration: Duration(seconds: 2),
                                  ),
                                );
                              }),
                      icon: const Icon(
                        Icons.attach_file_rounded,
                        size: 20,
                        color: AppColors.textSecondary,
                      ),
                      splashRadius: 20,
                      tooltip: 'Attach statement',
                    ),
                  ),

                  // Text input container
                  Expanded(
                    child: Container(
                      decoration: BoxDecoration(
                        color: AppColors.surfaceLayer,
                        borderRadius: BorderRadius.circular(22),
                        border: Border.all(
                          color: _focusNode.hasFocus
                              ? AppColors.primary
                              : AppColors.border,
                          width: 1,
                        ),
                      ),
                      child: TextField(
                        controller: _controller,
                        focusNode: _focusNode,
                        enabled: !widget.isSending,
                        maxLines: 4,
                        minLines: 1,
                        textInputAction: TextInputAction.send,
                        onSubmitted: (_) => _handleSend(),
                        decoration: InputDecoration(
                          hintText: widget.isSending
                              ? 'Analyzing...'
                              : 'Ask about spending, savings, goals...',
                          hintStyle: const TextStyle(
                            fontSize: 13,
                            color: AppColors.textMuted,
                            fontWeight: FontWeight.w400,
                          ),
                          border: InputBorder.none,
                          enabledBorder: InputBorder.none,
                          focusedBorder: InputBorder.none,
                          contentPadding: const EdgeInsets.symmetric(
                            horizontal: 16,
                            vertical: 10,
                          ),
                          isDense: true,
                        ),
                        style: const TextStyle(
                          fontSize: 14,
                          color: AppColors.textPrimary,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),

                  // Solid Send button
                  Padding(
                    padding: const EdgeInsets.only(bottom: 2),
                    child: SizedBox(
                      width: 40,
                      height: 40,
                      child: Material(
                        color: (_hasText && !widget.isSending)
                            ? AppColors.primary
                            : AppColors.surfaceLayer,
                        shape: const CircleBorder(
                          side: BorderSide(color: AppColors.border, width: 1),
                        ),
                        child: InkWell(
                          customBorder: const CircleBorder(),
                          onTap: (_hasText && !widget.isSending) ? _handleSend : null,
                          child: Center(
                            child: widget.isSending
                                ? const SizedBox(
                                    width: 16,
                                    height: 16,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                      valueColor: AlwaysStoppedAnimation<Color>(
                                        AppColors.textSecondary,
                                      ),
                                    ),
                                  )
                                : Icon(
                                    Icons.arrow_upward_rounded,
                                    size: 20,
                                    color: (_hasText && !widget.isSending)
                                        ? Colors.white
                                        : AppColors.textMuted,
                                  ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

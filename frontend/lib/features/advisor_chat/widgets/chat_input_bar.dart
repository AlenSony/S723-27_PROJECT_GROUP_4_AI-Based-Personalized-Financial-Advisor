import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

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

  final ValueChanged<String> onSend;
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

  @override
  void dispose() {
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
    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.only(top: 8, bottom: 12),
        child: ListenableBuilder(
          listenable: _focusNode,
          builder: (context, child) => DecoratedBox(
            decoration: BoxDecoration(
              color: AppColors.surfaceLight,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(
                color: _focusNode.hasFocus
                    ? AppColors.primary
                    : AppColors.borderLight,
              ),
              boxShadow: [
                BoxShadow(
                  color: AppColors.textPrimaryLight.withValues(alpha: 0.07),
                  blurRadius: 16,
                  offset: const Offset(0, 4),
                ),
              ],
            ),
            child: child,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (widget.recommendationTitle case final title?)
                _buildContextRow(title),
              Padding(
                padding: const EdgeInsets.all(6),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    if (widget.onAttachFile != null)
                      IconButton(
                        tooltip: 'Attach a file',
                        onPressed:
                            widget.isSending ? null : widget.onAttachFile,
                        icon: const Icon(Icons.attach_file_rounded),
                      ),
                    Expanded(child: _buildTextField()),
                    ValueListenableBuilder<TextEditingValue>(
                      valueListenable: _controller,
                      builder: (context, value, child) => IconButton.filled(
                        tooltip: widget.isSending
                            ? 'Waiting for reply'
                            : 'Send message',
                        onPressed:
                            !widget.isSending && value.text.trim().isNotEmpty
                                ? _handleSend
                                : null,
                        style: IconButton.styleFrom(
                          minimumSize: const Size.square(48),
                          backgroundColor: AppColors.primary,
                          foregroundColor: AppColors.surfaceLight,
                          disabledBackgroundColor: AppColors.surfaceAlt,
                          disabledForegroundColor: AppColors.textSecondaryLight,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(12),
                          ),
                        ),
                        icon: Icon(
                          widget.isSending
                              ? Icons.hourglass_top_rounded
                              : Icons.arrow_upward_rounded,
                          size: 22,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildContextRow(String title) {
    return Container(
      margin: const EdgeInsets.fromLTRB(8, 8, 8, 0),
      padding: const EdgeInsets.only(left: 12, right: 2),
      decoration: BoxDecoration(
        color: AppColors.surfaceSubtle,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          const Icon(Icons.insights_rounded,
              size: 18, color: AppColors.primary),
          const SizedBox(width: 8),
          Expanded(
            child: Tooltip(
              message: title,
              child: Text(
                'Discussing: $title',
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  color: AppColors.textPrimaryLight,
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ),
          if (widget.onClearContext != null)
            IconButton(
              tooltip: 'Clear recommendation context',
              onPressed: widget.onClearContext,
              icon: const Icon(Icons.close_rounded, size: 18),
            )
          else
            const SizedBox(height: 44, width: 10),
        ],
      ),
    );
  }

  Widget _buildTextField() {
    return Focus(
      onKeyEvent: (node, event) {
        if (event is KeyDownEvent &&
            (event.logicalKey == LogicalKeyboardKey.enter ||
                event.logicalKey == LogicalKeyboardKey.numpadEnter) &&
            !HardwareKeyboard.instance.isShiftPressed &&
            !_controller.value.isComposingRangeValid) {
          _handleSend();
          return KeyEventResult.handled;
        }
        return KeyEventResult.ignored;
      },
      child: TextField(
        controller: _controller,
        focusNode: _focusNode,
        minLines: 1,
        maxLines: 4,
        textInputAction: TextInputAction.send,
        onSubmitted: (_) => _handleSend(),
        style: const TextStyle(
          color: AppColors.textPrimaryLight,
          fontSize: 15,
          height: 1.45,
        ),
        decoration: const InputDecoration(
          hintText: 'Ask a question…',
          hintStyle:
              TextStyle(color: AppColors.textSecondaryLight, fontSize: 15),
          filled: false,
          border: InputBorder.none,
          enabledBorder: InputBorder.none,
          focusedBorder: InputBorder.none,
          isDense: true,
          contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 13),
        ),
      ),
    );
  }
}

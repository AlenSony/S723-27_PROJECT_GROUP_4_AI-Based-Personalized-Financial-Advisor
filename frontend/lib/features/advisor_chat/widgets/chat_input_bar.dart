/// Input bar for typing chat messages to the financial advisor.
///
/// Modernized: entire input row lives in one capsule "pill" surface (like
/// current-gen chat apps), animated glow ring on focus, and the leading
/// icon morphs between attach/mic depending on whether there's text.
library;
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

  final void Function(String message) onSend;
  final bool isSending;
  final String? recommendationTitle;
  final VoidCallback? onClearContext;
  final VoidCallback? onAttachFile;

  @override
  State<ChatInputBar> createState() => _ChatInputBarState();
}

class _ChatInputBarState extends State<ChatInputBar>
    with SingleTickerProviderStateMixin {
  final _controller = TextEditingController();
  final _focusNode = FocusNode();

  bool _hasText = false;
  bool _isFocused = false;

  late final AnimationController _sendScaleCtrl;
  late final Animation<double> _sendScale;

  @override
  void initState() {
    super.initState();

    _sendScaleCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 220),
    );
    _sendScale = CurvedAnimation(
      parent: _sendScaleCtrl,
      curve: Curves.elasticOut,
      reverseCurve: Curves.easeIn,
    );

    _controller.addListener(_onTextChanged);
    _focusNode.addListener(_onFocusChanged);
  }

  @override
  void didUpdateWidget(covariant ChatInputBar oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Re-focus text input once sending completes so user can immediately type prompt 2
    if (oldWidget.isSending && !widget.isSending) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && !_focusNode.hasFocus) {
          _focusNode.requestFocus();
        }
      });
    }
  }

  void _onTextChanged() {
    final hasText = _controller.text.trim().isNotEmpty;
    if (hasText == _hasText) return;
    setState(() => _hasText = hasText);
    hasText ? _sendScaleCtrl.forward() : _sendScaleCtrl.reverse();
  }

  void _onFocusChanged() {
    setState(() => _isFocused = _focusNode.hasFocus);
  }

  @override
  void dispose() {
    _controller.removeListener(_onTextChanged);
    _focusNode.removeListener(_onFocusChanged);
    _controller.dispose();
    _focusNode.dispose();
    _sendScaleCtrl.dispose();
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
      decoration: BoxDecoration(
        color: Colors.white,
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.05),
            offset: const Offset(0, -3),
            blurRadius: 16,
          ),
        ],
      ),
      child: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (widget.recommendationTitle != null) _buildContextPill(),
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 10, 14, 14),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(child: _buildInputCapsule()),
                  const SizedBox(width: 10),
                  _buildSendButton(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildContextPill() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 2),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: AppColors.primary.withValues(alpha: 0.04),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: AppColors.primary.withValues(alpha: 0.12),
            width: 1,
          ),
        ),
        child: Row(
          children: [
            Container(
              width: 3,
              height: 28,
              decoration: BoxDecoration(
                color: AppColors.primary,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const SizedBox(width: 12),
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
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textPrimaryLight,
                  letterSpacing: -0.1,
                ),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ),
            if (widget.onClearContext != null) ...[
              const SizedBox(width: 10),
              GestureDetector(
                onTap: widget.onClearContext,
                child: Container(
                  padding: const EdgeInsets.all(4),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.06),
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    Icons.close_rounded,
                    size: 13,
                    color: AppColors.textSecondaryLight,
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  // ── Single capsule housing the leading icon + text field ─────────────────
  Widget _buildInputCapsule() {
    return AnimatedContainer(
      duration: const Duration(milliseconds: 200),
      curve: Curves.easeOut,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(26),
        boxShadow: _isFocused
            ? [
                BoxShadow(
                  color: AppColors.primary.withValues(alpha: 0.16),
                  blurRadius: 0,
                  spreadRadius: 2,
                ),
              ]
            : [],
      ),
      child: Container(
        constraints: const BoxConstraints(minHeight: 48),
        decoration: BoxDecoration(
          color: AppColors.backgroundLight,
          borderRadius: BorderRadius.circular(26),
          border: Border.all(
            color: _isFocused ? AppColors.primary : AppColors.borderLight,
            width: _isFocused ? 1.5 : 1.0,
          ),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            _buildLeadingIcon(),
            Expanded(child: _buildTextField()),
          ],
        ),
      ),
    );
  }

  // ── Leading icon: morphs between attach (idle) and mic (typing) ──────────
  Widget _buildLeadingIcon() {
    return Padding(
      padding: const EdgeInsets.only(left: 4, bottom: 2),
      child: AnimatedSwitcher(
        duration: const Duration(milliseconds: 180),
        transitionBuilder: (child, animation) => ScaleTransition(
          scale: animation,
          child: FadeTransition(opacity: animation, child: child),
        ),
        child: _hasText
            ? const SizedBox(key: ValueKey('spacer'), width: 4, height: 44)
            : Material(
                key: const ValueKey('attach'),
                color: Colors.transparent,
                child: InkWell(
                  borderRadius: BorderRadius.circular(20),
                  onTap: widget.isSending
                      ? null
                      : (widget.onAttachFile ??
                          () {
                            ScaffoldMessenger.of(context).showSnackBar(
                              const SnackBar(
                                content: Text(
                                    'Attach financial document or statement'),
                                duration: Duration(seconds: 2),
                              ),
                            );
                          }),
                  child: SizedBox(
                    width: 40,
                    height: 44,
                    child: Icon(
                      Icons.add_rounded,
                      size: 22,
                      color: widget.isSending
                          ? Colors.grey.shade300
                          : AppColors.textMuted,
                    ),
                  ),
                ),
              ),
      ),
    );
  }

  Widget _buildTextField() {
    return Focus(
      onKeyEvent: (node, event) {
        if (event is KeyDownEvent &&
            event.logicalKey == LogicalKeyboardKey.enter &&
            !HardwareKeyboard.instance.isShiftPressed) {
          _handleSend();
          return KeyEventResult.handled;
        }
        return KeyEventResult.ignored;
      },
      child: TextField(
        controller: _controller,
        focusNode: _focusNode,
        enabled: !widget.isSending,
        maxLines: 5,
        minLines: 1,
        textInputAction: TextInputAction.send,
        onSubmitted: (_) => _handleSend(),
      style: const TextStyle(
        fontSize: 15,
        fontWeight: FontWeight.w400,
        color: AppColors.textPrimaryLight,
        height: 1.45,
      ),
      decoration: InputDecoration(
        hintText: widget.isSending
            ? 'Analyzing your finances…'
            : 'Ask about spending, savings, goals…',
        hintStyle: TextStyle(
          fontSize: 15,
          fontWeight: FontWeight.w400,
          color: AppColors.textMuted,
          height: 1.45,
        ),
        filled: false,
        border: InputBorder.none,
        enabledBorder: InputBorder.none,
        focusedBorder: InputBorder.none,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 12,
          vertical: 13,
        ),
        isDense: true,
      ),
    ),
  );
}

  Widget _buildSendButton() {
    return Padding(
      padding: const EdgeInsets.only(bottom: 2),
      child: ScaleTransition(
        scale: _hasText ? _sendScale : const AlwaysStoppedAnimation(1.0),
        child: SizedBox(
          width: 48,
          height: 48,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 200),
            curve: Curves.easeOut,
            decoration: BoxDecoration(
              gradient: (_hasText && !widget.isSending)
                  ? LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [
                        AppColors.primary,
                        AppColors.primary.withValues(alpha: 0.85),
                      ],
                    )
                  : null,
              color: (_hasText && !widget.isSending)
                  ? null
                  : AppColors.surfaceSubtle,
              shape: BoxShape.circle,
              boxShadow: (_hasText && !widget.isSending)
                  ? [
                      BoxShadow(
                        color: AppColors.primary.withValues(alpha: 0.30),
                        blurRadius: 10,
                        offset: const Offset(0, 4),
                      ),
                    ]
                  : [],
            ),
            child: Material(
              color: Colors.transparent,
              shape: const CircleBorder(),
              child: InkWell(
                customBorder: const CircleBorder(),
                onTap: (_hasText && !widget.isSending) ? _handleSend : null,
                child: Center(
                  child: widget.isSending
                      ? SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            color: AppColors.primary.withValues(alpha: 0.5),
                          ),
                        )
                      : Icon(
                          _hasText
                              ? Icons.arrow_upward_rounded
                              : Icons.mic_none_rounded,
                          size: 22,
                          color: _hasText ? Colors.white : AppColors.textMuted,
                        ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
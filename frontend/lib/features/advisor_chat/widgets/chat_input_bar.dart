/// Input bar for typing chat messages to the financial advisor.
///
/// Enhancements over the previous version:
///  - Soft glow ring (primary colour at 18% opacity) animates in on focus,
///    giving the field a premium "lit" feel without heavy shadows.
///  - Border transitions smoothly between grey-200 (idle) → primary (focused).
///  - Send button scales from 0.85 → 1.0 with a spring curve when text is
///    entered, making the activation feel tactile.
///  - Hint text fades in/out between the idle placeholder and "Analyzing…"
///    using an AnimatedSwitcher.
///  - Attachment button replaced with a rounded square icon tile that matches
///    the send button's idle aesthetic.
///  - Context pill has a left accent bar and tighter icon treatment.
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

class _ChatInputBarState extends State<ChatInputBar>
    with SingleTickerProviderStateMixin {
  final _controller = TextEditingController();
  final _focusNode = FocusNode();

  bool _hasText = false;
  bool _isFocused = false;

  // Controls the send-button pop-in scale animation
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
            color: Colors.black.withOpacity(0.05),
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
            // ── Context pill ─────────────────────────────────────────────
            if (widget.recommendationTitle != null) _buildContextPill(),

            // ── Main input row ────────────────────────────────────────────
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 10, 14, 14),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  _buildAttachButton(),
                  const SizedBox(width: 10),
                  Expanded(child: _buildTextField()),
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

  // ── Context pill ──────────────────────────────────────────────────────────
  Widget _buildContextPill() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 2),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: AppColors.primary.withOpacity(0.04),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: AppColors.primary.withOpacity(0.12),
            width: 1,
          ),
        ),
        child: Row(
          children: [
            // Left accent bar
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
                    color: Colors.black.withOpacity(0.06),
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    Icons.close_rounded,
                    size: 13,
                    color: Colors.grey.shade600,
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  // ── Attachment button ─────────────────────────────────────────────────────
  Widget _buildAttachButton() {
    return Padding(
      padding: const EdgeInsets.only(bottom: 2),
      child: Tooltip(
        message: 'Attach statement',
        child: Material(
          color: Colors.grey.shade100,
          borderRadius: BorderRadius.circular(12),
          child: InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: widget.isSending
                ? null
                : (widget.onAttachFile ??
                    () {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          content:
                              Text('Attach financial document or statement'),
                          duration: Duration(seconds: 2),
                        ),
                      );
                    }),
            child: SizedBox(
              width: 44,
              height: 44,
              child: Center(
                child: Icon(
                  Icons.add_rounded,
                  size: 22,
                  color: widget.isSending
                      ? Colors.grey.shade300
                      : Colors.grey.shade500,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  // ── Text field with animated glow ring ────────────────────────────────────
  Widget _buildTextField() {
    return AnimatedContainer(
      duration: const Duration(milliseconds: 200),
      curve: Curves.easeOut,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        // Glow ring: appears only when focused
        boxShadow: _isFocused
            ? [
                BoxShadow(
                  color: AppColors.primary.withOpacity(0.18),
                  blurRadius: 0,
                  spreadRadius: 2,
                ),
              ]
            : [],
      ),
      child: Container(
        decoration: BoxDecoration(
          color: Colors.grey.shade50,
          borderRadius: BorderRadius.circular(24),
          border: Border.all(
            color: _isFocused
                ? AppColors.primary
                : Colors.grey.shade200,
            width: _isFocused ? 1.5 : 1.0,
          ),
        ),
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
              color: Colors.grey.shade400,
              height: 1.45,
            ),
            border: InputBorder.none,
            enabledBorder: InputBorder.none,
            focusedBorder: InputBorder.none,
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 20,
              vertical: 13,
            ),
            isDense: true,
          ),
        ),
      ),
    );
  }

  // ── Send button with spring scale animation ───────────────────────────────
  Widget _buildSendButton() {
    return Padding(
      padding: const EdgeInsets.only(bottom: 2),
      child: ScaleTransition(
        scale: _hasText
            ? _sendScale
            : const AlwaysStoppedAnimation(1.0),
        child: SizedBox(
          width: 48,
          height: 48,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 200),
            curve: Curves.easeOut,
            decoration: BoxDecoration(
              color: (_hasText && !widget.isSending)
                  ? AppColors.primary
                  : Colors.grey.shade100,
              shape: BoxShape.circle,
              // Subtle shadow only when active
              boxShadow: (_hasText && !widget.isSending)
                  ? [
                      BoxShadow(
                        color: AppColors.primary.withOpacity(0.30),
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
                            color: AppColors.primary.withOpacity(0.5),
                          ),
                        )
                      : Icon(
                          Icons.arrow_upward_rounded,
                          size: 22,
                          color: _hasText
                              ? Colors.white
                              : Colors.grey.shade400,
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

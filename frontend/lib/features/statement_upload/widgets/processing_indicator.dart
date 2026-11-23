import 'package:flutter/material.dart';

class ProcessingIndicator extends StatefulWidget {
  const ProcessingIndicator({super.key, this.uploading = false});

  final bool uploading;

  @override
  State<ProcessingIndicator> createState() => _ProcessingIndicatorState();
}

class _ProcessingIndicatorState extends State<ProcessingIndicator>
    with SingleTickerProviderStateMixin {
  late final _scan = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1600),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _scan.stop();
      _scan.value = 0.5;
    } else if (!_scan.isAnimating) {
      _scan.repeat(reverse: true);
    }
  }

  @override
  void dispose() {
    _scan.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final title = widget.uploading
        ? 'Uploading your statement'
        : 'Categorizing transactions';
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Container(
          width: 540,
          margin: const EdgeInsets.symmetric(horizontal: 12),
          padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 24),
          decoration: BoxDecoration(
            color: const Color(0xFF182923),
            borderRadius: BorderRadius.circular(24),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ExcludeSemantics(
                child: Container(
                  width: 76,
                  height: 92,
                  decoration: BoxDecoration(
                    color: const Color(0xFF283E34),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: const Color(0xFF537363)),
                  ),
                  child: Stack(
                    children: [
                      Center(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            for (final width in [36.0, 44.0, 30.0])
                              Container(
                                width: width,
                                height: 3,
                                margin: const EdgeInsets.symmetric(vertical: 6),
                                color: const Color(0xFF729181),
                              ),
                          ],
                        ),
                      ),
                      AnimatedBuilder(
                        animation: _scan,
                        builder: (_, __) => Positioned(
                          left: 7,
                          right: 7,
                          top:
                              10 + 68 * Curves.easeInOut.transform(_scan.value),
                          child: Container(
                            height: 3,
                            decoration: BoxDecoration(
                              color: const Color(0xFFB8F3C9),
                              borderRadius: BorderRadius.circular(2),
                              boxShadow: const [
                                BoxShadow(
                                    color: Color(0x8885EBAB), blurRadius: 10),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 24),
              Semantics(
                liveRegion: true,
                child: Text(
                  title,
                  textAlign: TextAlign.center,
                  style: theme.textTheme.titleLarge?.copyWith(
                    color: const Color(0xFFF3F8F3),
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              const SizedBox(height: 8),
              Text(
                widget.uploading
                    ? 'Sending your file for processing.'
                    : 'We’re reading the statement and grouping your income and expenses.',
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyMedium
                    ?.copyWith(color: const Color(0xFFC4D7CA)),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

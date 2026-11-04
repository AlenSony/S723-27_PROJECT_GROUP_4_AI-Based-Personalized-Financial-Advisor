import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

@immutable
class DashboardThemeTokens extends ThemeExtension<DashboardThemeTokens> {
  // Brand & Foundation Colors
  final Color accentYellow;
  final Color ink;
  final Color inkSecondary;
  final Color inkMuted;
  final Color background;
  final Color surface;
  final Color surfaceElevated;
  final Color border;

  // Status Colors (Distinct, NEVER yellow)
  final Color positive;
  final Color positiveSubtle;
  final Color warning;
  final Color warningSubtle;
  final Color negative;
  final Color negativeSubtle;

  // Radii
  final double cardRadius;
  final double heroSheetRadius;
  final double pillRadius;

  // Spacing Grid
  final double spacing16;
  final double spacing20;
  final double spacing24;

  const DashboardThemeTokens({
    this.accentYellow = const Color(0xFFFFE94A),
    this.ink = const Color(0xFF111111),
    this.inkSecondary = const Color(0xFF555552),
    this.inkMuted = const Color(0xFF7A7A76),
    this.background = const Color(0xFFE9E9E6),
    this.surface = const Color(0xFFF6F6F3),
    this.surfaceElevated = const Color(0xFFFFFFFF),
    this.border = const Color(0xFFD6D6D0),
    this.positive = const Color(0xFF16A34A),
    this.positiveSubtle = const Color(0xFFDCFCE7),
    this.warning = const Color(0xFFD97706),
    this.warningSubtle = const Color(0xFFFEF3C7),
    this.negative = const Color(0xFFDC2626),
    this.negativeSubtle = const Color(0xFFFEE2E2),
    this.cardRadius = 24.0,
    this.heroSheetRadius = 32.0,
    this.pillRadius = 999.0,
    this.spacing16 = 16.0,
    this.spacing20 = 20.0,
    this.spacing24 = 24.0,
  });

  // Dark variant factory for future switch without refactoring
  const DashboardThemeTokens.dark({
    this.accentYellow = const Color(0xFFFFE94A),
    this.ink = const Color(0xFFF6F6F3),
    this.inkSecondary = const Color(0xFFB5B5AF),
    this.inkMuted = const Color(0xFF8E8E88),
    this.background = const Color(0xFF121210),
    this.surface = const Color(0xFF1C1C19),
    this.surfaceElevated = const Color(0xFF262622),
    this.border = const Color(0xFF33332E),
    this.positive = const Color(0xFF22C55E),
    this.positiveSubtle = const Color(0xFF143823),
    this.warning = const Color(0xFFF59E0B),
    this.warningSubtle = const Color(0xFF3E2C0F),
    this.negative = const Color(0xFFEF4444),
    this.negativeSubtle = const Color(0xFF3D1616),
    this.cardRadius = 24.0,
    this.heroSheetRadius = 32.0,
    this.pillRadius = 999.0,
    this.spacing16 = 16.0,
    this.spacing20 = 20.0,
    this.spacing24 = 24.0,
  });

  static DashboardThemeTokens of(BuildContext context) {
    return Theme.of(context).extension<DashboardThemeTokens>() ??
        const DashboardThemeTokens();
  }

  // Typography helpers with GoogleFonts Plus Jakarta Sans
  TextStyle get headlineHero => GoogleFonts.plusJakartaSans(
        fontSize: 32,
        fontWeight: FontWeight.w700,
        color: ink,
        letterSpacing: -0.8,
        height: 1.15,
      );

  TextStyle get headlineLarge => GoogleFonts.plusJakartaSans(
        fontSize: 26,
        fontWeight: FontWeight.w700,
        color: ink,
        letterSpacing: -0.5,
        height: 1.2,
      );

  TextStyle get headlineMedium => GoogleFonts.plusJakartaSans(
        fontSize: 20,
        fontWeight: FontWeight.w600,
        color: ink,
        letterSpacing: -0.3,
        height: 1.25,
      );

  TextStyle get titleSmall => GoogleFonts.plusJakartaSans(
        fontSize: 15,
        fontWeight: FontWeight.w600,
        color: ink,
        letterSpacing: -0.1,
      );

  TextStyle get bodyMedium => GoogleFonts.plusJakartaSans(
        fontSize: 14,
        fontWeight: FontWeight.w400,
        color: inkSecondary,
        height: 1.4,
      );

  TextStyle get bodySmall => GoogleFonts.plusJakartaSans(
        fontSize: 12,
        fontWeight: FontWeight.w400,
        color: inkMuted,
        height: 1.35,
      );

  TextStyle get labelPill => GoogleFonts.plusJakartaSans(
        fontSize: 12,
        fontWeight: FontWeight.w600,
        letterSpacing: 0.1,
      );

  TextStyle get numberLarge => GoogleFonts.plusJakartaSans(
        fontSize: 28,
        fontWeight: FontWeight.w700,
        color: ink,
        letterSpacing: -0.5,
      );

  TextStyle get numberMedium => GoogleFonts.plusJakartaSans(
        fontSize: 20,
        fontWeight: FontWeight.w700,
        color: ink,
        letterSpacing: -0.3,
      );

  @override
  ThemeExtension<DashboardThemeTokens> copyWith({
    Color? accentYellow,
    Color? ink,
    Color? inkSecondary,
    Color? inkMuted,
    Color? background,
    Color? surface,
    Color? surfaceElevated,
    Color? border,
    Color? positive,
    Color? positiveSubtle,
    Color? warning,
    Color? warningSubtle,
    Color? negative,
    Color? negativeSubtle,
    double? cardRadius,
    double? heroSheetRadius,
    double? pillRadius,
    double? spacing16,
    double? spacing20,
    double? spacing24,
  }) {
    return DashboardThemeTokens(
      accentYellow: accentYellow ?? this.accentYellow,
      ink: ink ?? this.ink,
      inkSecondary: inkSecondary ?? this.inkSecondary,
      inkMuted: inkMuted ?? this.inkMuted,
      background: background ?? this.background,
      surface: surface ?? this.surface,
      surfaceElevated: surfaceElevated ?? this.surfaceElevated,
      border: border ?? this.border,
      positive: positive ?? this.positive,
      positiveSubtle: positiveSubtle ?? this.positiveSubtle,
      warning: warning ?? this.warning,
      warningSubtle: warningSubtle ?? this.warningSubtle,
      negative: negative ?? this.negative,
      negativeSubtle: negativeSubtle ?? this.negativeSubtle,
      cardRadius: cardRadius ?? this.cardRadius,
      heroSheetRadius: heroSheetRadius ?? this.heroSheetRadius,
      pillRadius: pillRadius ?? this.pillRadius,
      spacing16: spacing16 ?? this.spacing16,
      spacing20: spacing20 ?? this.spacing20,
      spacing24: spacing24 ?? this.spacing24,
    );
  }

  @override
  ThemeExtension<DashboardThemeTokens> lerp(
    ThemeExtension<DashboardThemeTokens>? other,
    double t,
  ) {
    if (other is! DashboardThemeTokens) return this;
    return DashboardThemeTokens(
      accentYellow: Color.lerp(accentYellow, other.accentYellow, t)!,
      ink: Color.lerp(ink, other.ink, t)!,
      inkSecondary: Color.lerp(inkSecondary, other.inkSecondary, t)!,
      inkMuted: Color.lerp(inkMuted, other.inkMuted, t)!,
      background: Color.lerp(background, other.background, t)!,
      surface: Color.lerp(surface, other.surface, t)!,
      surfaceElevated: Color.lerp(surfaceElevated, other.surfaceElevated, t)!,
      border: Color.lerp(border, other.border, t)!,
      positive: Color.lerp(positive, other.positive, t)!,
      positiveSubtle: Color.lerp(positiveSubtle, other.positiveSubtle, t)!,
      warning: Color.lerp(warning, other.warning, t)!,
      warningSubtle: Color.lerp(warningSubtle, other.warningSubtle, t)!,
      negative: Color.lerp(negative, other.negative, t)!,
      negativeSubtle: Color.lerp(negativeSubtle, other.negativeSubtle, t)!,
      cardRadius: (cardRadius + (other.cardRadius - cardRadius) * t),
      heroSheetRadius:
          (heroSheetRadius + (other.heroSheetRadius - heroSheetRadius) * t),
      pillRadius: (pillRadius + (other.pillRadius - pillRadius) * t),
      spacing16: (spacing16 + (other.spacing16 - spacing16) * t),
      spacing20: (spacing20 + (other.spacing20 - spacing20) * t),
      spacing24: (spacing24 + (other.spacing24 - spacing24) * t),
    );
  }
}

extension DashboardThemeTokensExtension on BuildContext {
  DashboardThemeTokens get dashboardTokens => DashboardThemeTokens.of(this);
}

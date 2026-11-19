// Defines application-wide color constants for modern minimalist fintech design system.
import 'package:flutter/material.dart';

class AppColors {
  AppColors._();

  // ── Brand / Core Palette ───────────────────────────────────────────────────
  static const Color primary = Color(0xFF7454B5);      // Charcoal ink
  static const Color primaryLight = Color(0xFFA995E8); // Muted slate navy
  static const Color secondary = Color(0xFF6E638B);    // Slate secondary
  static const Color accent = Color(0xFF059669);       // Deep emerald

  // ── Semantic & Feedback ───────────────────────────────────────────────────
  static const Color success = Color(0xFF059669);      // Deep emerald
  static const Color successSubtle = Color(0xFFECFDF5);
  static const Color error = Color(0xFFE11D48);        // Clean muted rose
  static const Color errorSubtle = Color(0xFFFFF1F2);
  static const Color warning = Color(0xFFD97706);      // Amber
  static const Color warningSubtle = Color(0xFFFFFBEB);
  static const Color income = Color(0xFF059669);       // Emerald
  static const Color incomeSubtle = Color(0xFFECFDF5);
  static const Color expense = Color(0xFFE11D48);      // Muted rose
  static const Color expenseSubtle = Color(0xFFFFF1F2);

  // ── Surfaces & Borders (Light Mode - White Dominant) ──────────────────────
  static const Color backgroundLight = Color(0xFFF4F2F8); // Pure white
  static const Color surfaceLight = Color(0xFFFDFCFF);    // Pure white cards
  static const Color surfaceSubtle = Color(0xFFF2F0F7);   // Subtle surface fill
  static const Color surfaceAlt = Color(0xFFEEEBF5);      // Muted pill / slate
  static const Color borderLight = Color(0xFFE3DFEC);     // Clean 1px border
  static const Color gridLine = Color(0xFFEEEBF5);        // Precise chart grid line
  static const Color textPrimaryLight = Color(0xFF25232D); // Dark charcoal
  static const Color textSecondaryLight = Color(0xFF625E70); // Slate body
  static const Color textMuted = Color(0xFF767184);       // Subtle metadata

  // Aliases for clean concise referencing
  static const Color background = backgroundLight;
  static const Color surface = surfaceLight;
  static const Color surfaceLayer = surfaceSubtle;
  static const Color border = borderLight;
  static const Color textPrimary = textPrimaryLight;
  static const Color textSecondary = textSecondaryLight;
  static const Color incomeBadge = incomeSubtle;
  static const Color expenseBadge = expenseSubtle;

  // ── Dark Mode (Fallback / Subdued) ─────────────────────────────────────────
  static const Color backgroundDark = Color(0xFF0B0F19);
  static const Color surfaceDark = Color(0xFF111827);
  static const Color borderDark = Color(0xFF1F2937);
  static const Color textPrimaryDark = Color(0xFFF8FAFC);
  static const Color textSecondaryDark = Color(0xFF767184);

  // ── Typography Helpers ────────────────────────────────────────────────────
  /// Tabular figures for all currency, percentages, and numerical readouts.
  static const List<FontFeature> tabularFigures = [FontFeature.tabularFigures()];
}


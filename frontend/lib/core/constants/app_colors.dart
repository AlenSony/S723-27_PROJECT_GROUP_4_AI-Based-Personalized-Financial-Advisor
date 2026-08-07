// Defines application-wide color constants.
import 'package:flutter/material.dart';

class AppColors {
  AppColors._();

  // ── Brand ──────────────────────────────────────────────────────────────────
  static const Color primary = Color(0xFF0D7377);      // Deep teal
  static const Color primaryLight = Color(0xFF14FFEC); // Teal accent (dark mode)
  static const Color secondary = Color(0xFF329D9C);    // Medium teal

  // ── Semantic ───────────────────────────────────────────────────────────────
  static const Color success = Color(0xFF27AE60);
  static const Color error = Color(0xFFE74C3C);
  static const Color warning = Color(0xFFF39C12);
  static const Color income = Color(0xFF27AE60);
  static const Color expense = Color(0xFFE74C3C);

  // ── Light Mode ─────────────────────────────────────────────────────────────
  static const Color backgroundLight = Color(0xFFF5F7FA);
  static const Color surfaceLight = Color(0xFFFFFFFF);
  static const Color borderLight = Color(0xFFE2E8F0);
  static const Color textPrimaryLight = Color(0xFF1A202C);
  static const Color textSecondaryLight = Color(0xFF718096);

  // ── Dark Mode ──────────────────────────────────────────────────────────────
  static const Color backgroundDark = Color(0xFF0F1117);
  static const Color surfaceDark = Color(0xFF1A1D27);
  static const Color borderDark = Color(0xFF2D3748);
  static const Color textPrimaryDark = Color(0xFFF7FAFC);
  static const Color textSecondaryDark = Color(0xFFA0AEC0);
}

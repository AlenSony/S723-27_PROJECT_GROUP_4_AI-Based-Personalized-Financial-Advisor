/// Fixed color palette for expense categories.
///
/// Each category name (matching the strings returned by the backend) maps to a
/// distinct, harmonious color. Using a fixed map (rather than random assignment)
/// ensures the same category always renders with the same color across the app —
/// essential for building user intuition from repeated use.
///
/// If a category is not in the map (e.g. a new category added server-side),
/// [CategoryColors.forCategory] falls back to a neutral grey so the UI never
/// crashes on unmapped categories.
import 'package:flutter/material.dart';

class CategoryColors {
  CategoryColors._();

  /// The canonical palette — add new categories here as the backend evolves.
  static const Map<String, Color> _palette = {
    'Food & Delivery': Color(0xFFFF6B6B),       // Coral red
    'Groceries': Color(0xFF4ECDC4),             // Teal
    'Transport': Color(0xFF45B7D1),             // Sky blue
    'Travel': Color(0xFF96CEB4),                // Sage green
    'Shopping': Color(0xFFFF9F43),              // Orange
    'Subscriptions': Color(0xFFA29BFE),         // Lavender
    'Entertainment': Color(0xFFFD79A8),         // Pink
    'Utilities': Color(0xFF6C5CE7),             // Purple
    'Healthcare': Color(0xFF00B894),            // Emerald
    'Education': Color(0xFF0984E3),             // Blue
    'Investments': Color(0xFF00CEC9),           // Cyan
    'Insurance': Color(0xFF74B9FF),             // Light blue
    'Loan/EMI': Color(0xFFE17055),              // Burnt orange
    'Rent': Color(0xFFFDCB6E),                  // Golden yellow
    'Transfer': Color(0xFFB2BEC3),              // Cool grey
    'ATM & Cash Withdrawal': Color(0xFF636E72), // Dark grey
    'Bank Charges & Fees': Color(0xFF2D3436),   // Charcoal
    'Interest & Cashback': Color(0xFF55EFC4),   // Mint
    'Salary/Income': Color(0xFF27AE60),         // Green (income)
    'Uncategorized': Color(0xFFDFE6E9),         // Light grey
    'Miscellaneous': Color(0xFFB2BEC3),         // Cool grey
  };

  /// Returns the color for [category], falling back to a neutral grey
  /// if the category is not in the palette.
  static Color forCategory(String category) {
    return _palette[category] ?? const Color(0xFFB2BEC3);
  }

  /// All categories in palette order — useful for building a legend.
  static List<String> get allCategories => _palette.keys.toList();
}

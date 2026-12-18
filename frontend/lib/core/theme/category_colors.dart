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
library;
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
    'Investment Settlement': Color(0xFF148478),
    'Investment Income': Color(0xFF329861),
    'Credit Card Repayment': Color(0xFF7484C5),
    'Advertising': Color(0xFFCD6745),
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

  // ── Financial planning bucket colors ──────────────────────────────────────
  // Reuses existing category color families where a bucket maps cleanly;
  // defines new colors only for buckets with no existing analog.
  static const Map<String, Color> _bucketPalette = {
    'Income': Color(0xFF27AE60),                          // Green (from Salary/Income)
    'Savings': Color(0xFF00B8A9),                          // Teal-cyan (new — distinct from Income green)
    'Essential': Color(0xFF4ECDC4),                        // Teal (from Groceries/Transport family)
    'Discretionary': Color(0xFFFF6B6B),                    // Coral red (from Food & Delivery family)
    'Recurring Income (Transfer)': Color(0xFF2ECC71),      // Bright green (income-adjacent)
    'Recurring Obligation (Transfer)': Color(0xFFE17055),  // Warm amber-orange (new — obligation/fixed costs)
    'Social/Discretionary (Transfer)': Color(0xFF74B9FF),  // Soft blue (new — casual P2P)
    'Unclassified Cash': Color(0xFF636E72),                // Dark grey (from ATM)
    'Unclassified': Color(0xFFDFE6E9),                     // Light grey (from Uncategorized)
  };

  /// Returns the color for a financial planning [bucket].
  static Color forBucket(String bucket) {
    return _bucketPalette[bucket] ?? const Color(0xFFB2BEC3);
  }

  /// All bucket names in palette order — useful for building a legend.
  static List<String> get allBuckets => _bucketPalette.keys.toList();

  // ── Recommendation priority colors ───────────────────────────────────────
  // Reuses the existing semantic color tokens from AppColors so that
  // recommendation priority badges feel native to the rest of the UI.
  static const Map<String, Color> _priorityPalette = {
    'high': Color(0xFFE74C3C),     // AppColors.error — urgent/high priority
    'medium': Color(0xFFF39C12),   // AppColors.warning — moderate priority
    'low': Color(0xFF27AE60),      // AppColors.success — low priority / positive
  };

  /// Returns the color for a recommendation [priority] level.
  static Color forPriority(String priority) {
    return _priorityPalette[priority.toLowerCase()] ?? const Color(0xFFB2BEC3);
  }

  /// All priority levels in palette order.
  static List<String> get allPriorities => _priorityPalette.keys.toList();

  // ── Risk Profiler category colors ─────────────────────────────────────────
  static const Map<String, Color> _riskPalette = {
    'conservative': Color(0xFF059669), // Emerald - safe, capital preservation
    'moderate': Color(0xFFD97706),     // Amber - balanced growth
    'aggressive': Color(0xFFE11D48),   // Crimson/Rose - high risk/reward
    'insufficient_data': Color(0xFF64748B), // Slate - incomplete data
  };

  /// Returns the color for a risk [category] (Conservative, Moderate, Aggressive).
  static Color forRiskCategory(String category) {
    return _riskPalette[category.toLowerCase()] ?? const Color(0xFF64748B);
  }
}

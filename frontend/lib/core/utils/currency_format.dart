import 'package:intl/intl.dart';

/// Central currency formatter for Indian Rupees (INR).
/// 
/// Uses the 'en_IN' locale to ensure proper Indian digit grouping (e.g., 1,00,000)
/// instead of Western grouping (e.g., 100,000).
String formatINR(double amount, {bool includeSymbol = true, int decimalDigits = 0}) {
  final formatter = NumberFormat.currency(
    locale: 'en_IN',
    symbol: includeSymbol ? '₹' : '',
    decimalDigits: decimalDigits,
  );
  return formatter.format(amount);
}

/// Compact currency formatter for Indian Rupees (INR).
/// 
/// Returns compact string e.g., ₹10K, ₹1L for larger numbers.
String formatINRCompact(double amount, {bool includeSymbol = true, int decimalDigits = 0}) {
  final formatter = NumberFormat.compactCurrency(
    locale: 'en_IN',
    symbol: includeSymbol ? '₹' : '',
    decimalDigits: decimalDigits,
  );
  return formatter.format(amount);
}
/// Price-axis formatter for stock/index charts (fixes B7 where en_IN compactCurrency
/// prints thousands as "T", e.g. "3.3T" for Rs 3,300).
///
/// Examples:
///   850      -> "850"
///   1234     -> "1,234"
///   3300     -> "3.3K"
///   24350    -> "24.4K"
///   150000   -> "1.5L"
String formatPriceAxis(double value, {bool includeSymbol = false}) {
  final prefix = includeSymbol ? '₹' : '';
  final absVal = value.abs();
  final sign = value < 0 ? '-' : '';

  if (absVal >= 10000000) {
    final cr = absVal / 10000000;
    return '$sign$prefix${cr.toStringAsFixed(cr >= 10 ? 0 : 1)}Cr';
  }
  if (absVal >= 100000) {
    final lakh = absVal / 100000;
    return '$sign$prefix${lakh.toStringAsFixed(lakh >= 10 ? 0 : 1)}L';
  }
  if (absVal >= 2000) {
    final k = absVal / 1000;
    final formatted = k.toStringAsFixed(absVal >= 10000 ? 1 : 1);
    final clean = formatted.endsWith('.0')
        ? formatted.substring(0, formatted.length - 2)
        : formatted;
    return '$sign$prefix${clean}K';
  }
  if (absVal >= 1000) {
    return '$sign$prefix${NumberFormat('#,##0', 'en_IN').format(absVal.round())}';
  }
  if (absVal >= 10) {
    return '$sign$prefix${absVal.toStringAsFixed(0)}';
  }
  return '$sign$prefix${absVal.toStringAsFixed(1)}';
}

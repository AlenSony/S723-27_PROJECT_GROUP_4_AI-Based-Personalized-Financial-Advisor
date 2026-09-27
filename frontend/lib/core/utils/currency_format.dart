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


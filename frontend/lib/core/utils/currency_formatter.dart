import 'package:intl/intl.dart';

class CurrencyFormatter {
  CurrencyFormatter._();

  static final NumberFormat _inrFormatNoDecimals = NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: 0,
  );

  static final NumberFormat _inrFormatDecimals = NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: 2,
  );

  /// Format an amount in rupees with Indian grouping (e.g. ₹1,25,000).
  static String formatRupees(num amount, {bool showDecimals = false}) {
    if (showDecimals) {
      return _inrFormatDecimals.format(amount);
    }
    return _inrFormatNoDecimals.format(amount.round());
  }

  /// Format an amount provided in integer paise (e.g. 100000 paise -> ₹1,000).
  static String formatPaise(int paise, {bool showDecimals = false}) {
    final double rupees = paise / 100.0;
    return formatRupees(rupees, showDecimals: showDecimals);
  }

  /// Format with explicit +/- sign for delta chips (e.g. +₹12,400 or -₹3,500).
  static String formatSigned(num amount, {bool showDecimals = false}) {
    final prefix = amount > 0 ? '+' : '';
    return '$prefix${formatRupees(amount, showDecimals: showDecimals)}';
  }

  /// Format signed paise.
  static String formatSignedPaise(int paise, {bool showDecimals = false}) {
    final double rupees = paise / 100.0;
    return formatSigned(rupees, showDecimals: showDecimals);
  }

  /// Compact Indian notation for large numbers (Lakhs, Crores).
  static String formatCompact(num amount) {
    final abs = amount.abs();
    final sign = amount < 0 ? '-' : '';
    if (abs >= 10000000) {
      // 1 Crore = 10,000,000
      final cr = (abs / 10000000).toStringAsFixed(1);
      return '$sign₹${cr.replaceAll(RegExp(r'\.0$'), '')} Cr';
    } else if (abs >= 100000) {
      // 1 Lakh = 100,000
      final lk = (abs / 100000).toStringAsFixed(1);
      return '$sign₹${lk.replaceAll(RegExp(r'\.0$'), '')} L';
    } else if (abs >= 1000) {
      final k = (abs / 1000).toStringAsFixed(1);
      return '$sign₹${k.replaceAll(RegExp(r'\.0$'), '')}k';
    }
    return formatRupees(amount);
  }
}

import 'package:intl/intl.dart';
import '../../../core/utils/currency_format.dart';

typedef Json = Map<String, dynamic>;

List<Json> _items(dynamic value) => (value as List? ?? const []).cast<Json>();

String money(num? amount) => amount == null
    ? '—'
    : formatINR(amount.toDouble(), decimalDigits: amount % 1 == 0 ? 0 : 2);

String shortDate(String? value) {
  if (value == null) return '—';
  final date = DateTime.tryParse(value.split('T').first);
  return date == null ? '—' : DateFormat('d MMM yyyy').format(date);
}

class TrackedLoan {
  final String id, nickname, lender, account, reference;
  final num? emi, principal;
  final int paid, months;
  final String? nextDue;

  TrackedLoan.fromJson(Json data)
      : id = data['loan_id'],
        nickname = data['nickname'] ?? data['loan_type'] ?? 'Loan',
        lender = data['bank_name'] ?? 'Unknown lender',
        account = data['repayment_account_id'] ?? '',
        reference = data['loan_reference'] ?? '',
        emi = data['emi_amount'],
        principal = data['progress']?['remaining_principal'],
        paid = data['progress']?['months_paid'] ?? 0,
        months = data['tenure_months'] ?? 0,
        nextDue = data['progress']?['next_due_date'];

  String get label => reference.length < 4
      ? nickname
      : '$nickname  •••• ${reference.substring(reference.length - 4)}';
}

class Instalment {
  final String id, due, status;
  final String? paymentDate, coverage, message;
  final num expected, paid, remaining;
  final bool overdue, paidLate;
  final List<RepaymentEntry> history;

  Instalment.fromJson(Json data)
      : id = data['payment_id'],
        due = data['due_date'],
        status = data['payment_status'],
        paymentDate = data['last_payment_date'] ?? data['paid_date'],
        coverage = data['statement_coverage_end'],
        message = data['statement_message'],
        expected = data['emi_amount'],
        paid = data['paid_amount'],
        remaining = data['remaining_amount'],
        overdue = data['is_overdue'] == true,
        paidLate = data['paid_late'] == true,
        history =
            _items(data['allocations']).map(RepaymentEntry.fromJson).toList();

  String get statusLabel => switch (status) {
        'paid' => paidLate ? 'Paid late' : 'Paid',
        'partially_paid' => 'Partially paid',
        _ => 'Unpaid',
      };
}

class RepaymentEntry {
  final String kind, title;
  final String? transactionId, date, reason;
  final num amount;

  RepaymentEntry.fromJson(Json data)
      : kind = data['kind'],
        title = switch (data['kind']) {
          'reversal' => 'Reversal',
          'restore' => 'Reversal undone',
          _ => data['source'] == 'manual' ? 'Manual payment' : 'Payment',
        },
        transactionId = data['credit_transaction_id'] ?? data['transaction_id'],
        date = data['paid_date'] ?? data['recorded_at'],
        reason = data['link_reason'] ?? data['reason'],
        amount = data['amount'];
}

class LoanMatch {
  final String id, reason, status;
  final List<Json> candidates;
  final Json transaction;
  final String? loanId, originalDebitId, reviewReason;
  LoanMatch.fromJson(Json data)
      : id = data['transaction_id'],
        reason = data['reason'],
        status = data['status'],
        candidates = _items(data['candidates']),
        transaction = data['transaction'] ?? <String, dynamic>{},
        loanId = data['loan_id'],
        originalDebitId = data['debit_transaction_id'],
        reviewReason = _items(data['history'])
            .where((event) => event['status'] == 'review')
            .firstOrNull?['reason'];

  String get narration =>
      transaction['raw_narration'] ??
      transaction['description'] ??
      'Transaction unavailable';
  String get account => transaction['account_id'] ?? '';
  bool get debit => transaction['is_expense'] == true;
  num? get amount => transaction['amount'];
  String get details =>
      '${debit ? "Debit" : "Credit"} · ${money(amount)} · ${shortDate(transaction["date"])}';
}

class LoanBook {
  final Map<String, TrackedLoan> loans;
  final Map<String, LoanMatch> matches;
  LoanBook(List<Json> summaries, List<Json> decisions)
      : loans = {
          for (final row in summaries)
            row['loan_id'] as String: TrackedLoan.fromJson(row)
        },
        matches = {
          for (final row in decisions)
            row['transaction_id'] as String: LoanMatch.fromJson(row)
        };
  List<LoanMatch> get pending =>
      matches.values.where((m) => m.status == 'review').toList();

  late final returnedDebits = matches.values
      .where((m) => m.status == 'reversed')
      .map((m) => m.originalDebitId)
      .whereType<String>()
      .toSet();
}

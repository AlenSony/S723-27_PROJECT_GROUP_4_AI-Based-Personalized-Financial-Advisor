import 'package:flutter/material.dart';
import '../../../core/network/api_client.dart';

class TransactionReviewScreen extends StatefulWidget {
  const TransactionReviewScreen({super.key, this.load, this.save});
  final Future<Map<String, dynamic>> Function(int offset)? load;
  final Future<void> Function(String id, String category)? save;

  @override
  State<TransactionReviewScreen> createState() =>
      _TransactionReviewScreenState();
}

class _TransactionReviewScreenState extends State<TransactionReviewScreen> {
  Map<String, dynamic>? _data;
  String? _error;
  bool _busy = false;
  int _offset = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await (widget.load?.call(_offset) ??
          ApiClient.instance
              .get('/transactions/review?offset=$_offset&limit=50'));
      if (mounted) setState(() => _data = result);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Could not load transactions. Please retry.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _correct(Map<String, dynamic> transaction) async {
    final category = await showDialog<String>(
        context: context,
        builder: (context) => SimpleDialog(
                title: const Text('What was this transaction for?'),
                children: [
                  const Padding(
                      padding: EdgeInsets.all(16),
                      child: Text(
                          'Choose Own Account Transfer only when this money moved between accounts you own. This change applies only to this transaction.')),
                  for (final category in (_data?['categories'] as List? ?? []))
                    SimpleDialogOption(
                        onPressed: () => Navigator.pop(context, category),
                        child: Text(category as String)),
                ]));
    if (category == null || !mounted) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final id = transaction['transaction_id'] as String;
      if (widget.save != null) {
        await widget.save!(id, category);
      } else {
        await ApiClient.instance
            .post('/transactions/categorize/correct', data: {
          'transaction_id': id,
          'corrected_category': category,
        });
      }
      await _load();
    } catch (_) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error =
              'Could not finish updating the transaction. Retry to save and refresh its analysis.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Review transactions')),
        body: Column(children: [
          if (_busy) const LinearProgressIndicator(),
          if (_error != null)
            Padding(
                padding: const EdgeInsets.all(16),
                child: Column(children: [
                  Text(_error!),
                  TextButton(
                      onPressed: _busy ? null : _load,
                      child: const Text('Retry')),
                ])),
          const Padding(
              padding: EdgeInsets.all(16),
              child: Text(
                  'Review unclear transfers and detected movements between your own accounts. You can change a previous decision here.')),
          Expanded(
              child: ListView(children: [
            if (_data != null && (_data!['transactions'] as List).isEmpty)
              const ListTile(title: Text('No transactions to review')),
            for (final row in (_data?['transactions'] as List? ?? []))
              ListTile(
                  title: Text('${row['description']}'),
                  subtitle: Text(
                      '${row['date']} • ${row['account_id'] ?? 'default'} • ${row['amount']}\n'
                      '${row['is_internal_transfer'] == true ? 'Own-account transfer' : row['category']}'
                      '${row['needs_review'] == true ? ' — needs review' : ''}'),
                  trailing: TextButton(
                      onPressed: _busy
                          ? null
                          : () => _correct(Map<String, dynamic>.from(row)),
                      child: const Text('Correct'))),
          ])),
          Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            TextButton(
                onPressed: _busy || _offset == 0
                    ? null
                    : () {
                        _offset -= 50;
                        _load();
                      },
                child: const Text('Previous')),
            TextButton(
                onPressed:
                    _busy || _offset + 50 >= (_data?['total'] as int? ?? 0)
                        ? null
                        : () {
                            _offset += 50;
                            _load();
                          },
                child: const Text('Next')),
          ]),
        ]),
      );
}

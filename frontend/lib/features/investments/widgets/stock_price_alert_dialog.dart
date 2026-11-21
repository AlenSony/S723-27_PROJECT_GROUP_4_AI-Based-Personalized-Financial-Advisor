import 'package:flutter/material.dart';

import '../../../data/models/market_analysis.dart';
import '../models/stock_price_alert.dart';
import 'investment_ui.dart';

class StockPriceAlertDialog extends StatefulWidget {
  const StockPriceAlertDialog({
    super.key,
    required this.stock,
    required this.alert,
    required this.onSave,
    required this.onRemove,
  });

  final CandidateSummary stock;
  final StockPriceAlert? alert;
  final Future<void> Function(PriceAlertDirection, double, String) onSave;
  final Future<void> Function() onRemove;

  @override
  State<StockPriceAlertDialog> createState() => _StockPriceAlertDialogState();
}

class _StockPriceAlertDialogState extends State<StockPriceAlertDialog> {
  final _form = GlobalKey<FormState>();
  late final _price = TextEditingController(
    text: widget.alert?.targetPrice.toStringAsFixed(2),
  );
  late var _direction = widget.alert?.direction ?? PriceAlertDirection.above;
  String? _error;
  bool _saving = false;

  String get _currency => widget.alert?.currency ?? widget.stock.currency;

  Future<void> _submit({bool removing = false}) async {
    if (_saving || (!removing && !_form.currentState!.validate())) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      if (removing) {
        await widget.onRemove();
      } else {
        await widget.onSave(
            _direction, double.parse(_price.text.trim()), _currency);
      }
      if (mounted) Navigator.pop(context, true);
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _error = removing
            ? 'Could not remove the alert.'
            : 'Could not save the alert. Try again.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final price = widget.stock.latestPrice;
    final alert = widget.alert;
    return PopScope(
      canPop: !_saving,
      child: AlertDialog(
        scrollable: true,
        title: Text(alert == null ? 'Set price alert' : 'Manage price alert'),
        content: SizedBox(
          width: 360,
          child: Form(
            key: _form,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(widget.stock.name,
                    style: Theme.of(context).textTheme.titleMedium),
                if (price != null) ...[
                  const SizedBox(height: 6),
                  Text(
                      'Latest price ${investmentMoney(price, currency: widget.stock.currency)}'),
                ],
                const SizedBox(height: 16),
                DropdownButtonFormField<PriceAlertDirection>(
                  initialValue: _direction,
                  decoration: const InputDecoration(
                      labelText: 'Notify me when the price goes'),
                  isExpanded: true,
                  items: const [
                    DropdownMenuItem(
                        value: PriceAlertDirection.above,
                        child: Text('Above target')),
                    DropdownMenuItem(
                        value: PriceAlertDirection.below,
                        child: Text('Below target')),
                  ],
                  onChanged: _saving
                      ? null
                      : (value) => setState(() => _direction = value!),
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _price,
                  enabled: !_saving,
                  decoration:
                      InputDecoration(labelText: 'Target price ($_currency)'),
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                  validator: (value) {
                    final text = value?.trim() ?? '';
                    final amount = double.tryParse(text);
                    if (!RegExp(r'^(?:\d+|\d*\.\d{1,2})$').hasMatch(text) ||
                        amount == null ||
                        amount <= 0 ||
                        amount > 1000000000) {
                      return 'Enter a positive price with up to two decimals.';
                    }
                    return null;
                  },
                  onFieldSubmitted: (_) => _submit(),
                ),
                const SizedBox(height: 12),
                const Text(
                    'We check new market quotes and notify you in the app once per alert.'),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!,
                      style: TextStyle(
                          color: Theme.of(context).colorScheme.error)),
                ],
                if (alert != null)
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton(
                      onPressed: _saving ? null : () => _submit(removing: true),
                      child: const Text('Remove alert'),
                    ),
                  ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: _saving ? null : () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: _saving ? null : _submit,
            child: Text(_saving
                ? 'Saving…'
                : alert?.triggered == true
                    ? 'Set again'
                    : 'Save alert'),
          ),
        ],
      ),
    );
  }

  @override
  void dispose() {
    _price.dispose();
    super.dispose();
  }
}

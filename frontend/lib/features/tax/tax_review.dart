import 'package:flutter/material.dart';
import 'tax_results.dart';

class TaxReview extends StatefulWidget {
  const TaxReview({super.key, required this.report, required this.overrides});
  final Map<String, dynamic> report;
  final Map<String, String> overrides;
  @override
  State<TaxReview> createState() => _TaxReviewState();
}

class _TaxReviewState extends State<TaxReview> {
  late final changes = Map.of(widget.overrides);
  String query = '';
  String filter = 'All';
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final list = (widget.report['transactions'] as List).where((row) {
      if (filter == 'Flagged' && (row['reasons'] as List).isEmpty) return false;
      if (filter == 'Recurring' && row['recurring'] != true) return false;
      if (filter == 'Credits' && row['debit'] == true) return false;
      return [
        row['date'],
        row['description'],
        row['name'],
        row['method'],
        row['category'],
        changes[row['id']] ?? row['kind'],
        row['amount']
      ].join(' ').toLowerCase().contains(query);
    }).toList();
    return Scaffold(
        appBar: AppBar(title: const Text('Transaction review')),
        body: SafeArea(
            child: Center(
                child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 850),
                    child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 16),
                        child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              const Text(
                                  'Tap a credit to change its treatment for this report. Annual input amounts take priority. Flags are prompts to check your records.'),
                              const SizedBox(height: 12),
                              TextField(
                                  onChanged: (s) => setState(
                                      () => query = s.trim().toLowerCase()),
                                  decoration: const InputDecoration(
                                      prefixIcon: Icon(Icons.search),
                                      hintText: 'Search all transactions',
                                      border: OutlineInputBorder())),
                              SingleChildScrollView(
                                  scrollDirection: Axis.horizontal,
                                  child: Row(children: [
                                    for (final option in [
                                      'All',
                                      'Flagged',
                                      'Credits',
                                      'Recurring'
                                    ])
                                      Padding(
                                          padding:
                                              const EdgeInsets.only(right: 6),
                                          child: ChoiceChip(
                                              label: Text(option),
                                              selected: filter == option,
                                              onSelected: (_) => setState(
                                                  () => filter = option)))
                                  ])),
                              Text('${list.length} transactions',
                                  style: theme.textTheme.labelMedium),
                              Expanded(
                                  child: ListView.separated(
                                      itemCount: list.length,
                                      separatorBuilder: (_, __) =>
                                          const Divider(),
                                      itemBuilder: (context, i) {
                                        final t = list[i];
                                        final id = t['id'] as String;
                                        final kind = changes[id] ?? t['kind'];
                                        final debit = t['debit'] == true;
                                        return InkWell(
                                            onTap: debit
                                                ? null
                                                : () async {
                                                    final result = await showModalBottomSheet<
                                                            String>(
                                                        context: context,
                                                        useSafeArea: true,
                                                        showDragHandle: true,
                                                        builder: (context) =>
                                                            SafeArea(
                                                                child: ListView(
                                                                    shrinkWrap:
                                                                        true,
                                                                    children: [
                                                                  const ListTile(
                                                                      title: Text(
                                                                          'Classify this receipt'),
                                                                      subtitle:
                                                                          Text(
                                                                              'Choose exempt gift or loan principal only with supporting documents.')),
                                                                  for (final option
                                                                      in (widget.report['receipts']
                                                                              as Map)
                                                                          .keys)
                                                                    ListTile(
                                                                        title: Text(
                                                                            option),
                                                                        trailing: option ==
                                                                                kind
                                                                            ? const Icon(Icons
                                                                                .check)
                                                                            : null,
                                                                        onTap: () => Navigator.pop(
                                                                            context,
                                                                            option))
                                                                ])));
                                                    if (result != null &&
                                                        mounted) {
                                                      setState(() =>
                                                          changes[id] = result);
                                                    }
                                                  },
                                            child: Padding(
                                                padding:
                                                    const EdgeInsets.symmetric(
                                                        vertical: 12),
                                                child: Column(
                                                    crossAxisAlignment:
                                                        CrossAxisAlignment
                                                            .stretch,
                                                    children: [
                                                      Wrap(
                                                          alignment:
                                                              WrapAlignment
                                                                  .spaceBetween,
                                                          children: [
                                                            Text(
                                                                "${t['date']} · ${t['method']}"),
                                                            Text(
                                                                "${debit ? '−' : '+'}${rupees(t['amount'])}",
                                                                style: theme
                                                                    .textTheme
                                                                    .titleMedium)
                                                          ]),
                                                      const SizedBox(height: 4),
                                                      if (t['name'] != '')
                                                        Text(t['name'],
                                                            style: theme
                                                                .textTheme
                                                                .titleSmall),
                                                      Text(t['description'],
                                                          style: theme.textTheme
                                                              .bodySmall),
                                                      const SizedBox(height: 6),
                                                      Row(children: [
                                                        Expanded(
                                                            child: Text(
                                                                "$kind · ${t['category']}${t['recurring'] == true ? ' · Recurring' : ''}",
                                                                style: theme
                                                                    .textTheme
                                                                    .titleSmall)),
                                                        if (!debit)
                                                          const Icon(
                                                              Icons
                                                                  .edit_outlined,
                                                              size: 17)
                                                      ]),
                                                      for (final reason
                                                          in t['reasons'])
                                                        Text(reason,
                                                            style: TextStyle(
                                                                color: theme
                                                                    .colorScheme
                                                                    .tertiary)),
                                                    ])));
                                      })),
                              Padding(
                                  padding:
                                      const EdgeInsets.symmetric(vertical: 10),
                                  child: FilledButton(
                                      onPressed: () =>
                                          Navigator.pop(context, changes),
                                      child: const Text('Update report')))
                            ]))))));
  }
}

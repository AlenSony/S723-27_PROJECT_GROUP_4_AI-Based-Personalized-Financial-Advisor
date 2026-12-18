"""One owner's behavioral classifier, rebuilt from confirmed rows during reconciliation."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from math import cos, log1p, pi, sin

from sklearn.ensemble import RandomForestClassifier

from .category_suggestions import payee_identity
from .financial_events import is_reversed_payment
from .merchant_directory import direction_conflict, lookup_merchant, purpose_hint, shared_processor
from .payment_context import _sample
from .rules import PERSONAL_CREDITS

_MIN_ROWS = 12
_MIN_EXAMPLES = 3
_SUGGEST = 0.80
_AUTO = 0.95
# Avoid projecting salary, loans, savings or recurring financial obligations.
_SPENDING = {"Food & Delivery", "Groceries", "Shopping", "Education", "Healthcare",
             "Transport", "Entertainment", "Travel", "Utilities"}


def _features(records):
    """Use only earlier activity for each counterparty, without identifiers or labels."""
    totals = Counter()
    last = {}
    amounts = Counter()
    for day, txid, amount, key, row in sorted(records, key=lambda r: (r[0], str(r[1]))):
        rail, address = key
        count = totals[key]
        opposite = ("upi_credit" if rail == "upi" else "upi", address)
        reverse = totals[opposite] if rail != "pos" else 0
        gap = (day - last[key]).days if count else -1
        angle = 2 * pi * (day.day - 1) / 31
        features = [
            log1p(amount), sin(angle), cos(angle), day.weekday(), int(day.weekday() >= 5),
            log1p(count), gap, log1p(reverse), reverse / (count + reverse + 1),
            log1p(amounts[key] / count) if count else 0, int(rail == "pos"),
        ]
        yield row, key, features
        totals[key] += 1
        last[key] = day
        amounts[key] += amount


def _predict(examples, candidates, debit, context, incoming):
    if not candidates or len(examples) < _MIN_ROWS:
        return
    counts = Counter(label for _, label, _ in examples)
    if sum(count >= _MIN_EXAMPLES for count in counts.values()) < 2:
        return
    # Train in memory only. Weight repeated examples inversely by payee count.
    # Most history features are constant for first-time payees. Let every
    # bootstrap tree consider the available signals instead of sampling columns.
    model = RandomForestClassifier(n_estimators=64, max_depth=8, min_samples_leaf=2, max_features=1.0,
                                   class_weight="balanced", random_state=79, n_jobs=1)
    frequency = Counter(key for _, _, key in examples)
    model.fit([x for x, _, _ in examples], [y for _, y, _ in examples],
              sample_weight=[1 / frequency[key] for _, _, key in examples])
    scores = model.predict_proba([x for x, _, _ in candidates])
    # Index comparable training amounts by category and payment method.
    peers = defaultdict(list)
    for features, label, key in examples:
        peers[label, key[0]].append((features[0], key))
    # Prefix counts of changes of payee let a range query check for two
    # distinct payees without scanning the training set for every candidate.
    ranges = {}
    for group, entries in peers.items():
        amounts, runs = [], []
        previous = None
        for value, identity in sorted(entries):
            amounts.append(value)
            runs.append((runs[-1] if runs else 0) + (identity != previous))
            previous = identity
        ranges[group] = amounts, runs
    for (features, row, key), distribution in zip(candidates, scores):
        index = distribution.argmax()
        score = float(distribution[index])
        category = str(model.classes_[index])
        if score < _SUGGEST or counts[category] < _MIN_EXAMPLES:
            continue
        amounts, runs = ranges.get((category, key[0]), ((), ()))
        start = bisect_left(amounts, features[0] - log1p(0.25))
        end = bisect_right(amounts, features[0] + log1p(0.25))
        if end <= start or runs[start] == runs[end - 1]:
            continue
        hint = purpose_hint(key, row["description"]) if debit else None
        if hint and hint != category:
            continue
        # A tree vote is a ranking score, not calibrated accuracy. Only promote
        # a debit with independent purpose evidence and no reverse activity.
        bilateral = key[0] == "upi" and key[1] in incoming
        if score >= _AUTO and hint == category and not bilateral:
            context[row["_id"]] = {"category": category, "source": "behavioral",
                                   "model_score": round(score, 2)}
        else:
            context[row["_id"]] = {"suggestion": category, "source": "behavioral",
                                   "model_score": round(score, 2),
                                   "note": "Similar to your confirmed payments. Check the purpose."}


def enrich_context(rows, rules, pairs, context):
    """Resolve remaining rows after transfer, personal and payment-context checks."""
    records = []
    for row in rows:
        if row["_id"] in pairs or not (key := payee_identity(row)) or shared_processor(key):
            continue
        sample = _sample(row)
        if (not sample or is_reversed_payment(row["description"])
                or direction_conflict(key, row["description"])):
            continue
        records.append((sample[0], row["_id"], sample[1], key, row))

    train = defaultdict(list)
    pending = defaultdict(list)
    incoming = {key[1] for _, _, _, key, _ in records if key[0] == "upi_credit"}
    for row, key, features in _features(records):
        rule = rules.get(key)
        debit = row["is_expense"]
        manual = row.get("manual_category")
        if manual:
            if rule and rule.mode not in {"conflict", "paused"} and manual in (
                _SPENDING if debit else PERSONAL_CREDITS
            ):
                train[debit].append((features, manual, key))
            continue
        if rule or row["_id"] in context or row.get("category") not in {"Transfer", "Uncategorized"}:
            continue
        if debit and (merchant := lookup_merchant(key, row["description"])):
            name, category = merchant
            context[row["_id"]] = {"category": category, "source": "merchant_directory",
                                   "merchant_name": name}
        else:
            pending[debit].append((features, row, key))

    # Direction is a hard partition. No model can transfer a debit label to a credit.
    for debit, candidates in pending.items():
        _predict(train[debit], candidates, debit, context, incoming)

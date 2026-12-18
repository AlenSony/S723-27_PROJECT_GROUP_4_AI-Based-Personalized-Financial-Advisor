"""Build direction-specific rules from one owner's manually corrected transactions."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite
from statistics import median

from app.ml.rules import CREDIT_CATEGORIES, _CATEGORY_TO_ROLE
from app.ml.upi_review import UPI_MARKER, review_transfer_label, review_upi_payee

Identity = tuple[str, str]
AUTO_THRESHOLD = 3
EXPENSE_CATEGORIES = {name for name, role in _CATEGORY_TO_ROLE.items()
                      if role in {"Essential", "Discretionary", "Savings", "Card Repayment"}}


def payee_identity(row: dict) -> Identity | None:
    debit = row.get("is_expense")
    if not isinstance(debit, bool):
        return None
    description = str(row.get("description") or "").strip()
    if UPI_MARKER.search(description):
        # Require a full handle in the narration. Stored parser IDs may be
        # transaction references or truncated fragments.
        key, _ = review_upi_payee(description, "")
        if key and "@" in key and "/" not in key:
            # Keep the existing debit preference keys intact.
            return ("upi" if debit else "upi_credit", key)
    elif debit and description.casefold().startswith("pos/"):
        merchant = review_transfer_label(description)
        if merchant:
            return ("pos", merchant.casefold())
    return None


def allowed_categories(identity: Identity) -> set[str]:
    return CREDIT_CATEGORIES if identity[0] == "upi_credit" else EXPENSE_CATEGORIES


def _bands(examples):
    """Require stable, non-overlapping amounts for every purpose."""
    bands = []
    for category, amounts in examples.items():
        if len(amounts) < AUTO_THRESHOLD or any(
            not isinstance(v, (float, int)) or not isfinite(v) or v <= 0 for v in amounts
        ):
            return ()
        centre = median(amounts)
        low, high = centre * 0.85, centre * 1.15
        if any(not low <= v <= high for v in amounts):
            return ()
        if any(low <= end and start <= high for start, end, _ in bands):
            return ()
        bands.append((low, high, category))
    return tuple(sorted(bands))


@dataclass(frozen=True)
class PayeeRule:
    category: str | None = None
    confirmations: int = 0
    mode: str = "suggest"
    bands: tuple[tuple[float, float, str], ...] = ()

    def match(self, row):
        if not self.bands:
            return self.category
        amount = row.get("amount")
        if isinstance(amount, (float, int)):
            return next((label for low, high, label in self.bands if low <= amount <= high), None)

    @property
    def automatic(self) -> bool:
        return self.mode in {"learned", "always", "mixed"}


def payee_rules(history: Iterable[dict], preferences: Iterable[dict] = ()) -> dict[Identity, PayeeRule]:
    # The ledger has one record per transaction ID, including after reuploads.
    # Predictions and earlier versions of a correction never count as votes.
    corrections = defaultdict(lambda: defaultdict(list))
    for row in history:
        if (category := row.get("manual_category")) and (identity := payee_identity(row)):
            corrections[identity][category].append(row.get("amount"))
    choices = {(p["kind"], p["payee"]): p["category"] for p in preferences}
    rules = {}
    for key in corrections.keys() | choices.keys():
        examples = corrections[key]
        counts = {label: len(values) for label, values in examples.items()}
        chosen = choices.get(key)
        labels = set(counts)
        if chosen:
            labels.add(chosen)
        if len(labels) > 1 or not labels.issubset(allowed_categories(key)):
            bands = _bands(examples) if not chosen and labels.issubset(allowed_categories(key)) else ()
            mode = "mixed" if bands else "conflict"
            if key in choices and not chosen and bands:
                mode = "paused"
            rules[key] = PayeeRule(None, sum(counts.values()), mode, bands)
            continue
        category = next(iter(labels), None)
        count = counts.get(category, 0)
        if key in choices:
            mode = "always" if chosen else "paused"
        else:
            mode = "learned" if count >= AUTO_THRESHOLD else "suggest"
        rules[key] = PayeeRule(category, count, mode)
    return rules


def suggest_categories(history: Iterable[dict], pending: Iterable[dict], preferences=()) -> None:
    """Expose evidence and eligible actions without changing pending rows."""
    rules = payee_rules(history, preferences)
    for row in pending:
        if not row.get("needs_review") or row.get("is_internal_transfer"):
            continue
        if identity := payee_identity(row):
            rule = rules.get(identity, PayeeRule())
            row["learning_mode"] = rule.mode
            row["confirmation_count"] = rule.confirmations
            if rule.mode == "paused" and (rule.bands or rule.confirmations >= AUTO_THRESHOLD):
                row["can_resume"] = True
            category = rule.match(row)
            if category and category != row.get("category") and not row.get("block_suggestion"):
                row["suggested_category"] = category


# Backward compatibility for the original transaction review helper.
suggest_expense_categories = suggest_categories

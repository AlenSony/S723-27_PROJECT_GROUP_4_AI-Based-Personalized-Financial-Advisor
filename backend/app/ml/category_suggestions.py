"""Build expense rules from one owner's manually corrected transactions."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from app.ml.rules import _CATEGORY_TO_ROLE
from app.ml.upi_review import UPI_MARKER, review_transfer_label, review_upi_payee

Identity = tuple[str, str]
AUTO_THRESHOLD = 3
EXPENSE_CATEGORIES = {name for name, role in _CATEGORY_TO_ROLE.items()
                      if role in {"Essential", "Discretionary", "Savings", "Card Repayment"}}


def expense_identity(row: dict) -> Identity | None:
    if row.get("is_expense") is not True:
        return None
    description = str(row.get("description") or "").strip()
    if UPI_MARKER.search(description):
        # Require a full handle in the narration. Stored parser IDs may be
        # transaction references or truncated fragments.
        key, _ = review_upi_payee(description, "")
        if key and "@" in key and "/" not in key:
            return ("upi", key)
    elif description.casefold().startswith("pos/"):
        merchant = review_transfer_label(description)
        if merchant:
            return ("pos", merchant.casefold())
    return None


@dataclass(frozen=True)
class PayeeRule:
    category: str | None = None
    confirmations: int = 0
    mode: str = "suggest"

    @property
    def automatic(self) -> bool:
        return self.mode in {"learned", "always"}


def payee_rules(history: Iterable[dict], preferences: Iterable[dict] = ()) -> dict[Identity, PayeeRule]:
    # The ledger has one record per transaction ID, including after reuploads.
    # Predictions and earlier versions of a correction never count as votes.
    corrections = defaultdict(Counter)
    for row in history:
        if (category := row.get("manual_category")) and (identity := expense_identity(row)):
            corrections[identity][category] += 1
    choices = {(p["kind"], p["payee"]): p["category"] for p in preferences}
    rules = {}
    for key in corrections.keys() | choices.keys():
        counts = corrections[key]
        chosen = choices.get(key)
        labels = set(counts)
        if chosen:
            labels.add(chosen)
        if len(labels) > 1 or not labels.issubset(EXPENSE_CATEGORIES):
            rules[key] = PayeeRule(mode="conflict")
            continue
        category = next(iter(labels), None)
        count = counts[category]
        if key in choices:
            mode = "always" if chosen else "paused"
        else:
            mode = "learned" if count >= AUTO_THRESHOLD else "suggest"
        rules[key] = PayeeRule(category, count, mode)
    return rules


def suggest_expense_categories(history: Iterable[dict], pending: Iterable[dict], preferences=()) -> None:
    """Expose evidence and eligible actions without changing pending rows."""
    rules = payee_rules(history, preferences)
    for row in pending:
        if not row.get("needs_review") or row.get("is_internal_transfer"):
            continue
        if identity := expense_identity(row):
            rule = rules.get(identity, PayeeRule())
            row["learning_mode"] = rule.mode
            row["confirmation_count"] = rule.confirmations
            if rule.category and rule.category != row.get("category"):
                row["suggested_category"] = rule.category

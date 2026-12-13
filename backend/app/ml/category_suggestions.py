"""Suggest expense categories from one owner's saved corrections."""

from collections import defaultdict
from collections.abc import Iterable

from app.ml.rules import get_financial_role
from app.ml.upi_review import UPI_MARKER, review_transfer_label, review_upi_payee


def _expense_identity(row: dict) -> tuple[str, str] | None:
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


def suggest_expense_categories(history: Iterable[dict], pending: Iterable[dict]) -> None:
    """Attach suggestions to pending review rows using the owner's ledger."""
    corrections: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in history:
        category = row.get("manual_category")
        if category and (identity := _expense_identity(row)):
            corrections[identity].add(category)

    if not corrections:
        return
    for row in pending:
        if not row.get("needs_review"):
            continue
        categories = corrections.get(_expense_identity(row))
        if categories and len(categories) == 1:
            category = next(iter(categories))
            if category != row.get("category") and get_financial_role(category) in {
                "Essential", "Discretionary", "Savings"
            }:
                row["suggested_category"] = category

"""Versioned transaction identities, independent of statement upload IDs."""

import hashlib
import json
from collections import defaultdict


def compute_transaction_id(
    date: str, amount: float, payee_id: str | None, normalized_text: str,
    *, user_id: str, is_expense: bool, account_id: str = "",
    occurrence_index: int = 0,
) -> str:
    """Hash owner, account, direction and transaction details using v2.

    Occurrence slots preserve identical rows within a statement. JSON encoding
    avoids ambiguous delimiters. Neither filenames nor upload IDs enter the hash.
    """
    if not str(user_id).strip():
        raise ValueError("Transaction identity requires a user_id")
    if occurrence_index < 0:
        raise ValueError("occurrence_index must be non-negative")
    fields = [
        "v2", str(user_id), account_id, date, f"{float(amount):.2f}",
        "debit" if is_expense else "credit", payee_id or "",
        normalized_text, occurrence_index,
    ]
    encoded = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return "v2:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def assign_transaction_ids(
    transactions: list[dict], user_id: str, account_id: str | None = None,
) -> list[dict]:
    """Assign stable occurrence slots per identical transaction in an upload.

    Explicit account context overrides row metadata. Without account context,
    rows belong to the user's default account namespace.
    """
    occurrences: dict[str, int] = defaultdict(int)
    for txn in transactions:
        account = account_id if account_id is not None else (txn.get("account_id") or "")
        fields = dict(
            date=str(txn.get("date", txn.get("transaction_date", ""))),
            amount=float(txn.get("amount", 0.0)),
            # Keep v2 reuploads stable when corrected parsing changes the displayed payee.
            payee_id=txn.get("_identity_payee", txn.get("payee_id")) or None,
            normalized_text=str(txn.get("normalized_text") or txn.get("description") or ""),
            user_id=str(user_id),
            is_expense=bool(txn.get("is_expense", True)),
            account_id=account,
        )
        fingerprint = compute_transaction_id(**fields)
        occurrence = occurrences[fingerprint]
        occurrences[fingerprint] += 1
        txn["account_id"] = account
        txn["identity_version"] = 2
        txn["occurrence_index"] = occurrence
        txn["transaction_id"] = compute_transaction_id(**fields, occurrence_index=occurrence)
    return transactions

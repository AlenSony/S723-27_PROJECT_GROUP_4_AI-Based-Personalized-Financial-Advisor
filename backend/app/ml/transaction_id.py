"""Versioned transaction identities, independent of statement upload IDs."""

import hashlib
import json
import re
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
        bank_id = str(txn.get("bank_transaction_id") or "").strip()
        if bank_id:
            # A bank identifier is scoped by account and direction (a return
            # can quote the same ID as the debit). Never accept a MongoDB key.
            identity = [str(user_id), account, bool(txn.get("is_expense", True)), bank_id]
            digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
            txn.update(account_id=account, identity_version=2, occurrence_index=0,
                       transaction_id="v2:bank:" + digest)
            continue
        text = str(txn.get("normalized_text") or txn.get("description") or "")
        # References often disappear during cleaning. Distinguish these rows
        # even if overlapping exports order them differently.
        raw = txn.get("raw_narration") or txn.get("description") or ""
        if re.search(r"\b(?:emi|loan|nach|ecs|lan)\b", raw, re.I) or (
            txn.get("raw_narration") and raw != txn.get("description")
        ):
            text = raw
        if txn.get("bank_reference") or txn.get("loan_reference") or txn.get("reversal_of"):
            text = json.dumps([text, txn.get("bank_reference"), txn.get("loan_reference"),
                               txn.get("reversal_of")])
        fields = dict(
            date=str(txn.get("date", txn.get("transaction_date", ""))),
            amount=float(txn.get("amount", 0.0)),
            # Keep v2 reuploads stable when corrected parsing changes the displayed payee.
            payee_id=txn.get("_identity_payee", txn.get("payee_id")) or None,
            normalized_text=text,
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

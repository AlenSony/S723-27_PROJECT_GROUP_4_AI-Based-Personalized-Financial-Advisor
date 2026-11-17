from typing import Any

from .rules import get_financial_role, get_trust_tier, RULES_VERSION
from .transaction_id import assign_transaction_ids
from .financial_planning import classify_transfer_payees


def enrich_categorized_transactions(
    transactions: list[dict[str, Any]], *, user_id: str, account_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Enriches categorized transactions with deterministic IDs, trust tiers, and financial roles.
    Resolves 'Transfer' sub-buckets using the existing payee classifier.
    Must be run AFTER categorization is fully complete, but BEFORE storage/API return.
    """
    # Pre-calculate transfer labels once for the whole list
    transfer_txns = [t for t in transactions if t.get("category") == "Transfer"]
    transfer_labels = classify_transfer_payees(transfer_txns) if transfer_txns else {}

    for txn in transactions:
        # Fallbacks for both key styles to be safe
        if "amount" in txn:
            amount = float(txn.get("amount", 0.0))
        else:
            is_expense = bool(txn.get("is_expense", True))
            amount = float(txn.get("debit_amount", 0.0)) if is_expense else float(txn.get("credit_amount", 0.0))
            
        payee_id = str(txn.get("payee_id", ""))
        category = str(txn.get("category", "Uncategorized"))
        source = str(txn.get("source", "error"))
        confidence = float(txn.get("confidence", 0.0))

        # Normalize amount before assigning IDs to the entire batch below.
        txn["amount"] = amount

        # 2. Add Trust Tier
        txn["trust_tier"] = get_trust_tier(source, confidence)

        # 3. Add Financial Role
        raw_role = get_financial_role(category)
        if raw_role == "Ambiguous Transfer":
            # Resolve it
            txn["financial_role"] = transfer_labels.get(payee_id, "Social/Discretionary (Transfer)")
        else:
            txn["financial_role"] = raw_role

        # 4. Add Rules Version
        txn["rules_version"] = RULES_VERSION

    return assign_transaction_ids(transactions, user_id, account_id)

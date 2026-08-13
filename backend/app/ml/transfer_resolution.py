"""
Resolution layer for unmatched transactions.
Handles recurring peer transfers and generic bank transfer codes before
falling back to the LLM.
"""

import re
from typing import Any
from app.ml.recurring import detect_recurring

def is_generic_transfer_code(normalized_text: str) -> bool:
    """True if the narration carries a generic bank transfer-type
    code (e.g. WDL TFR / DEP TFR) rather than an identifiable
    merchant name."""
    if not normalized_text:
        return False
    # If a generic transfer code is present and we've reached this far,
    # it means merchant rules didn't match anything. We can safely assume
    # it's just a structural transfer code.
    return bool(re.search(r"\b(wdl|dep)\s*tfr\b", normalized_text, re.IGNORECASE))

def resolve_unmatched_transactions(
    transactions: list[dict[str, Any]],
    min_occurrences: int = 3,
    amount_tolerance: float = 0.15,
) -> list[dict[str, Any]]:
    """
    Called on transactions that app/ml/rules.py's match_rule() could
    not categorize. Each input dict has at least: payee_id, amount,
    normalized_text, category (None).

    Resolution order:
    1. Group transactions by payee_id and run detect_recurring()
       (reuse app/ml/recurring.py - do not reimplement amount-
       variance logic) across them. If a payee is flagged recurring,
       set category to the value detect_recurring() returns, source
       to "recurring_pattern", confidence to 0.7.
    2. For any transaction still unresolved, check
       is_generic_transfer_code() on its normalized_text. If true,
       set category="Transfer", source="transfer_code_default",
       confidence=0.5 - this is a free, structurally-justified
       default and must NOT trigger an LLM call.
    3. Anything resolved by neither step keeps category=None,
       source="needs_llm_fallback", confidence=0.0 - only these
       should proceed to the LLM fallback provider.

    Return the same list with category/source/confidence populated.
    
    Note: If very few or no payees trigger recurring_pattern in practice,
    amount_tolerance may need loosening for real usage patterns (e.g. friends 
    who send round but varying small amounts, rather than tightly fixed 
    recurring amounts) - this is a tuning parameter to revisit against real data, 
    not a fixed constant.
    """
    
    # Group by payee_id is handled natively by detect_recurring, 
    # but we just need to pass it the list of transactions.
    # We only pass transactions that are unresolved.
    unresolved = [t for t in transactions if not t.get("category")]
    
    recurring_payees = detect_recurring(
        unresolved, 
        min_occurrences=min_occurrences, 
        amount_tolerance=amount_tolerance
    )
                
    for txn in transactions:
        if txn.get("category"): 
            continue
            
        pid = txn.get("payee_id", "")
        normalized_text = txn.get("normalized_text", "")
        
        # 1. Recurring pattern
        if pid and pid in recurring_payees:
            txn["category"] = recurring_payees[pid]
            txn["source"] = "recurring_pattern"
            txn["confidence"] = 0.7
            
        # 2. Generic transfer code
        elif is_generic_transfer_code(normalized_text):
            txn["category"] = "Transfer"
            txn["source"] = "transfer_code_default"
            txn["confidence"] = 0.5
            
        # 3. LLM fallback
        else:
            txn["category"] = None
            txn["source"] = "needs_llm_fallback"
            txn["confidence"] = 0.0
            
    return transactions

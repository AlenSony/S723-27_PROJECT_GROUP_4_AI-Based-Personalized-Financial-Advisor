import hashlib

def compute_transaction_id(date: str, amount: float, payee_id: str | None, normalized_text: str) -> str:
    """
    Returns a deterministic SHA-256 hex digest computed from transaction fields.
    
    Hash input template: f"{date}|{amount:.2f}|{payee_id or normalized_text}"
    This is a stable, versioned format. Changing it will break existing cross-statement de-duplication.
    """
    # Ensure amount is formatted consistently before hashing
    formatted_amount = f"{float(amount):.2f}"
    
    # Fallback to normalized_text if payee_id is missing or empty
    identifier = payee_id if payee_id else normalized_text
    
    hash_input = f"{date}|{formatted_amount}|{identifier}"
    return hashlib.sha256(hash_input.encode('utf-8')).hexdigest()

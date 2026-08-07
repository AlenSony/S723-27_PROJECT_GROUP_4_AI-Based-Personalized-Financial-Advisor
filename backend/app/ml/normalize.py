"""
Text normalization utilities for cleaning raw transaction/merchant strings
before they're passed to rule matching or the ML classifier.
"""
import re

# Patterns that add noise but no categorization signal (IDs, codes, refs)
_NOISE_PATTERNS = [
    r"\*\S+",                                          # POS codes like *4471
    r"#\S+",                                            # reference numbers like #4471
    r"\b\d{6,}\b",                                      # long numeric IDs
    r"\b(txn|ref|utr|imps|neft|upi)\s*[:\-]?\s*(?=\w*\d)\w+\b",  # payment-rail refs (only if the token has a digit)
]

# Known merchant aliases -> canonical name, so "AMZN" and "Amazon Retail" collapse together
_ALIAS_MAP = {
    "amzn": "amazon",
    "amazon.in": "amazon",
    "amazon retail": "amazon",
    "swgy": "swiggy",
    "ubr eats": "ubereats",
    "uber eats": "ubereats",
    "flpkrt": "flipkart",
}


def normalize_merchant(raw_text: str) -> str:
    """Lowercase, strip noise/codes, collapse whitespace, and apply known aliases."""
    if not raw_text:
        return ""

    text = raw_text.lower().strip()

    for pattern in _NOISE_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    text = re.sub(r"[^a-z0-9\s]", " ", text)   # strip punctuation
    text = re.sub(r"\s+", " ", text).strip()   # collapse whitespace

    for alias, canonical in _ALIAS_MAP.items():
        if alias in text:
            text = text.replace(alias, canonical)

    return text

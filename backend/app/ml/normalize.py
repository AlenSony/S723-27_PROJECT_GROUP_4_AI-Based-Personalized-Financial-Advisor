"""
Text normalization utilities for cleaning raw transaction/merchant strings
before they're passed to rule matching or the ML classifier.
"""
import re

from .upi import merchant_name, parse_compact_upi
from .upi_review import review_upi_payee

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
    if payment := parse_compact_upi(text):
        # Keep the reference, bank, payment processor and note out of the
        # merchant features. A VPA without merchant evidence is review-only.
        if payment.merchant:
            return f"upi dr {payment.merchant}"
        direction = "dr" if payment.outgoing else "cr"
        # Recurrence detection falls back to normalized text when an import
        # lacks a payee ID. Do not collapse distinct addresses to one label.
        return f"upi {direction} vpa {payment.address}".rstrip()

    text = re.sub(r"^sb\s*int\b", "interest credit", text)

    # Other banks include both a display name and a VPA. Supplement a
    # truncated display name only from a structured outgoing payee field.
    merchant = None
    if "@" in text and re.search(r"\bupi\s*/\s*(?:dr|p2m)\s*/\s*\d+\s*/", text):
        key, _ = review_upi_payee(text, "")
        if key and "@" in key and "/" not in key:
            merchant = merchant_name(key)

    for pattern in _NOISE_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    text = re.sub(r"[^a-z0-9\s]", " ", text)   # strip punctuation
    text = re.sub(r"\s+", " ", text).strip()   # collapse whitespace

    for alias, canonical in _ALIAS_MAP.items():
        if alias in text:
            text = text.replace(alias, canonical)

    if merchant and not re.search(rf"\b{re.escape(merchant)}\b", text):
        text = f"{text} {merchant}"
    return text

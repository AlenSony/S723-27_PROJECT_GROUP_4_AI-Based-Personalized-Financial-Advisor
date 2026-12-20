"""
Amount and date normalization utilities for Indian bank statements.

Handles:
- Indian numbering format (1,23,456.00 → 123456.00)
- Currency symbol stripping (₹, Rs., INR)
- Dr/Cr indicator parsing for single-amount-column banks
- Multi-format date parsing → ISO YYYY-MM-DD
"""
import re
from datetime import datetime

import logging

logger = logging.getLogger(__name__)

# ── Currency / noise removal ────────────────────────────────────────────────

# Symbols and prefixes to strip before numeric parsing
_CURRENCY_PATTERN = re.compile(
    r"[₹]|Rs\.?|INR|rs\.?|inr",
    re.IGNORECASE,
)

# Thousands separators: commas in any position (handles Indian 1,23,456 style)
_COMMA_PATTERN = re.compile(r",")

# Whitespace inside amounts (some OCR outputs insert spaces: "1 23 456.00")
_INNER_SPACE_PATTERN = re.compile(r"(?<=\d)\s+(?=\d)")

# Dr/Cr indicator at the end or beginning of an amount string
_DR_CR_PATTERN = re.compile(
    r"\b(dr|cr|debit|credit)\b\.?",
    re.IGNORECASE,
)

# Parenthesized amounts indicate debit in some formats: (1,234.56)
_PAREN_AMOUNT = re.compile(r"^\s*\(\s*([\d,. ]+)\s*\)\s*$")

# Sign prefix
_SIGN_PREFIX = re.compile(r"^\s*([+-])")


def parse_balance(raw: str) -> float | None:
    """Preserve negative and zero bank balances without inventing missing ones."""
    text = str(raw).strip()
    numeric = _DR_CR_PATTERN.sub("", _CURRENCY_PATTERN.sub("", text)).strip()
    if not re.fullmatch(r"(?:[+-]?[\d,]+(?:\.\d+)?|\([\d,]+(?:\.\d+)?\))", numeric):
        return None
    debit, credit = split_debit_credit(text)
    return credit - debit


def normalize_amount(raw: str) -> float:
    """Parse an Indian-format amount string into a clean float.

    Examples:
        "₹1,23,456.00"  → 123456.00
        "Rs. 5,000"      → 5000.00
        "1,23,456.00 Dr" → 123456.00  (Dr/Cr stripped; caller handles direction)
        "(1,234.56)"     → 1234.56
        ""               → 0.0
        None             → 0.0

    Returns:
        A non-negative float.  The Dr/Cr direction is handled separately by
        ``split_debit_credit``.
    """
    if not raw or not str(raw).strip():
        return 0.0

    text = str(raw).strip()

    # Strip currency symbols
    text = _CURRENCY_PATTERN.sub("", text)

    # Strip Dr/Cr indicators (we only want the number here)
    text = _DR_CR_PATTERN.sub("", text)

    # Handle parenthesized (debit) amounts
    paren_match = _PAREN_AMOUNT.match(text)
    if paren_match:
        text = paren_match.group(1)

    # Strip sign prefix (handled by caller via Dr/Cr logic)
    text = _SIGN_PREFIX.sub("", text)

    # Remove commas and internal spaces
    text = _COMMA_PATTERN.sub("", text)
    text = _INNER_SPACE_PATTERN.sub("", text)

    text = text.strip()

    if not text:
        return 0.0

    try:
        return round(float(text), 2)
    except ValueError:
        logger.debug("Could not parse amount: %r", raw)
        return 0.0


def split_debit_credit(
    amount_str: str,
    dr_cr_indicator: str | None = None,
) -> tuple[float, float]:
    """Split a single amount + Dr/Cr indicator into (debit, credit) tuple.

    Supports:
    - Explicit indicator column: dr_cr_indicator = "Dr" or "Cr"
    - Inline indicator: "1,234.56 Dr" or "Cr 1,234.56"
    - Sign prefix: "-1,234.56" (negative = debit) or "+1,234.56" (credit)
    - Parenthesized: "(1,234.56)" = debit

    Returns:
        (debit_amount, credit_amount) — one will be 0.00.
    """
    if not amount_str or not str(amount_str).strip():
        return 0.0, 0.0

    text = str(amount_str).strip()
    amount = normalize_amount(text)

    if amount == 0.0:
        return 0.0, 0.0

    # Determine direction
    is_debit = False

    # 1. Explicit indicator column
    if dr_cr_indicator:
        indicator = str(dr_cr_indicator).strip().lower()
        if indicator in ("dr", "dr.", "debit", "d"):
            is_debit = True
        elif indicator in ("cr", "cr.", "credit", "c"):
            is_debit = False
        # If indicator is unrecognized, fall through to inline detection

    # 2. Inline indicator in the amount string
    elif _DR_CR_PATTERN.search(text):
        match = _DR_CR_PATTERN.search(text)
        indicator = match.group(1).lower()
        is_debit = indicator in ("dr", "debit")

    # 3. Parenthesized = debit
    elif _PAREN_AMOUNT.match(text):
        is_debit = True

    # 4. Sign prefix: negative = debit
    elif text.lstrip().startswith("-"):
        is_debit = True

    # 5. Default: positive = credit (deposit)
    else:
        is_debit = False

    if is_debit:
        return amount, 0.0
    else:
        return 0.0, amount


# ── Date parsing ─────────────────────────────────────────────────────────────

# Ordered list of date formats to try.  Most specific first to avoid
# ambiguous partial matches.
_DATE_FORMATS = [
    # 4-digit year with separators
    "%d/%m/%Y",       # 31/01/2026
    "%d-%m-%Y",       # 31-01-2026
    "%d.%m.%Y",       # 31.01.2026
    "%Y-%m-%d",       # 2026-01-31 (ISO — pass through)
    # Named month, 4-digit year
    "%d %b %Y",       # 12 Jan 2026
    "%d-%b-%Y",       # 12-Jan-2026
    "%d/%b/%Y",       # 12/Jan/2026
    "%d %B %Y",       # 12 January 2026
    "%d-%B-%Y",       # 12-January-2026
    # 2-digit year with separators
    "%d/%m/%y",       # 31/01/26
    "%d-%m-%y",       # 31-01-26
    "%d.%m.%y",       # 31.01.26
    "%d %b %y",       # 12 Jan 26
    "%d-%b-%y",       # 12-Jan-26
]


def parse_date(raw: str) -> str:
    """Parse a date string in various Indian bank statement formats into ISO.

    Tries multiple common formats and returns ``YYYY-MM-DD`` on success.
    Returns empty string if the date cannot be parsed.

    Examples:
        "31/01/2026"   → "2026-01-31"
        "12 Jan 2026"  → "2026-01-12"
        "31-01-26"     → "2026-01-31"
        ""             → ""
    """
    if not raw or not str(raw).strip():
        return ""

    text = str(raw).strip()
    # Rejoin dates broken across lines at a separator (e.g. "05-May-\n2026").
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s*([./-])\s*", r"\1", text)

    for fmt in _DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

    logger.debug("Could not parse date: %r", raw)
    return ""

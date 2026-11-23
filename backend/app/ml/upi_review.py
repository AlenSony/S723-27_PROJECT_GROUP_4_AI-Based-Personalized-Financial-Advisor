"""Identify the evidence available for an unclear UPI transaction."""

import re


UPI_MARKER = re.compile(r"\bupi\b", re.IGNORECASE)
_DEBIT_MEMO = re.compile(
    r"\bupi\s*/\s*dr\s*/\s*\d+\s*/[^/]*/[^/]*/[^/]*/(?P<memo>[^/]+)",
    re.IGNORECASE,
)
_BANK_SUFFIX = re.compile(r"\s+\d{5,}\s+at\s+.*$", re.IGNORECASE)
_STRUCTURED_PAYEE = re.compile(
    r"\bupi\s*/\s*(?:dr|cr)\s*/\s*\d+\s*/([^/]*)/([^/]*)/([^/]+)",
    re.IGNORECASE,
)
_UPI_HANDLE = re.compile(r"[\w.+-]+@[\w.-]+")
_IDENTIFIER = re.compile(r"[\w.+-]+@[\w.-]*|\b\w*\d\w*\b")
_PURPOSE_MARKERS = {
    "Food & Delivery": re.compile(r"\b(?:breakfast|lunch|dinner|tiffin|meal)\b", re.I),
    "Rent": re.compile(r"\b(?:rent|apartment share)\b", re.I),
    "Education": re.compile(r"\b(?:tuition|school fees?|course fees?|exam fees?)\b", re.I),
    "Transport": re.compile(r"\b(?:bus fare|train fare|taxi fare|fuel)\b", re.I),
    "Utilities": re.compile(r"\b(?:electricity bill|water bill|broadband bill)\b", re.I),
}


def upi_memo_categories(memo: str) -> list[str]:
    """Categories supported by wording, without inferring purpose from timing."""
    return [category for category, marker in _PURPOSE_MARKERS.items() if marker.search(memo)]


def extract_upi_debit_memo(description: str) -> str | None:
    """Read the memo field from UPI/DR/reference/payee/bank/handle/memo."""
    match = _DEBIT_MEMO.search(description)
    if not match:
        return None
    memo = _BANK_SUFFIX.sub("", match["memo"])
    memo = " ".join(_IDENTIFIER.sub(" ", memo).split())[:200]
    return memo if upi_memo_categories(memo) else None


def review_upi_payee(description: str, stored_payee_id: str) -> tuple[str | None, str]:
    """Group by a handle or structured payee fields, never by a name alone."""
    structured = _STRUCTURED_PAYEE.search(description)
    label = " ".join(structured[1].split()) if structured else ""
    if _UPI_HANDLE.fullmatch(stored_payee_id):
        return stored_payee_id.casefold(), label or stored_payee_id
    if structured and label:
        bank, handle = ("".join(part.split()).casefold() for part in structured.groups()[1:])
        if bank and handle and handle not in {"-", "upi", "na", "null", "none"}:
            return f"{label.casefold()}/{bank}/{handle}", label
    return None, label or "Payee unavailable"

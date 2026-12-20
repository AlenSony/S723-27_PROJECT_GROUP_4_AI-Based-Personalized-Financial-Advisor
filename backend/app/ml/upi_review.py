"""Identify the evidence available for an unclear UPI transaction."""

import re

from .upi import HANDLE, UPI_MARKER, address_field, parse_compact_upi

_DEBIT_MEMO = re.compile(
    r"\bupi\s*/\s*dr\s*/\s*\d+\s*/[^/]*/[^/]*/[^/]*/(?P<memo>[^/]+)",
    re.IGNORECASE,
)
_BANK_SUFFIX = re.compile(r"\s+\d{5,}\s+at\s+.*$", re.IGNORECASE)
_SLASH_PAYEE = re.compile(
    r"\bupi\s*/\s*(?:dr|cr|p2[apm])\s*/\s*(?P<ref>\d[\d\s]*)/(?P<fields>.*)", re.I | re.S
)
_UPI_HANDLE = re.compile(HANDLE, re.I | re.ASCII)
_INLINE_HANDLE = re.compile(rf"(?<![\w@.+-])({HANDLE})(?![\w@.-])", re.I | re.ASCII)
_DASH_PAYEE = re.compile(
    rf"\bupi\s*-\s*(?:\d+\s*-\s*)?([^-@/]+?)\s*-\s*({HANDLE})(?=\s*(?:-|/|$))",
    re.I | re.ASCII,
)
_MISSING = {"na", "n a", "nil", "null", "none", "upi", "paid", "payment", "transfer", "unknown"}
_BANK_CODE = re.compile(r"[a-z]{3,4}", re.I | re.ASCII)
_HANDLE_FRAGMENT = re.compile(r"[\w.-]+(?:@[a-z])?", re.I | re.ASCII)
_OTHER_PAYEE = re.compile(
    r"^\s*(?:POS/|(?:NEFT|IMPS|RTGS)/[a-z0-9]*\d[a-z0-9]*/)([^/]+)", re.I
)
_IDENTIFIER = re.compile(r"[\w.+-]+@[\w.-]*|\b\w*\d\w*\b")
_PURPOSE_MARKERS = {
    "Food & Delivery": re.compile(r"\b(?:breakfast|lunch|dinner|tiffin|meal)\b", re.I),
    "Rent": re.compile(r"\b(?:rent|apartment share)\b", re.I),
    "Education": re.compile(r"\b(?:tuition|school fees?|course fees?|exam fees?)\b", re.I),
    "Transport": re.compile(r"\b(?:bus fare|train fare|taxi fare|fuel)\b", re.I),
    "Utilities": re.compile(r"\b(?:electricity bill|water bill|broadband bill)\b", re.I),
}


_CREDIT_MEMO = re.compile(
    r"\bupi\s*/\s*cr\s*/\s*\d+\s*/[^/]*/[^/]*/[^/]*/(?P<memo>[^/]+)", re.I
)
_CREDIT_PURPOSES = {
    "refund": "Refund", "payment refund": "Refund", "order refund": "Refund",
    "reimbursement": "Reimbursement", "expense reimbursement": "Reimbursement",
    "shared expense settlement": "Shared Expense Settlement",
    "bill split": "Shared Expense Settlement", "split bill": "Shared Expense Settlement",
    "family support": "Family Support", "personal transfer": "Personal Transfer",
}


def credit_memo_category(description: str) -> str | None:
    """Require an explicit purpose in a structured incoming memo, never a sender name."""
    if re.search(r"(?<![a-z0-9])(?:failed|rev|reversed|reversal)(?![a-z0-9])", description, re.I):
        return None
    if payment := parse_compact_upi(description):
        if payment.outgoing:
            return None
        memo = payment.memo
    elif match := _CREDIT_MEMO.search(description):
        memo = match["memo"]
    else:
        return None
    cleaned = " ".join(memo.casefold().replace("_", " ").split())
    return _CREDIT_PURPOSES.get(cleaned)


def upi_memo_categories(memo: str) -> list[str]:
    """Categories supported by wording, without inferring purpose from timing."""
    return [category for category, marker in _PURPOSE_MARKERS.items() if marker.search(memo)]


def extract_upi_debit_memo(description: str) -> str | None:
    """Only accept a purpose from the memo field of a structured debit."""
    if payment := parse_compact_upi(description):
        if not payment.outgoing:
            return None
        memo = payment.memo.replace("_", " ")
    elif match := _DEBIT_MEMO.search(description):
        memo = match["memo"]
    else:
        return None
    memo = _BANK_SUFFIX.sub("", memo)
    memo = " ".join(_IDENTIFIER.sub(" ", memo).split())[:200]
    return memo if upi_memo_categories(memo) else None


def _display_name(value: str) -> str:
    name = " ".join(value.replace("_", " ").split())
    if name.casefold() in _MISSING or not any(c.isalpha() for c in name) or "@" in name:
        return ""
    return name


def upi_fields(description: str):
    """Read the bank's name, bank code, address and reference fields separately."""
    match = _SLASH_PAYEE.search(description)
    if not match:
        return None
    fields = [part.strip() for part in match["fields"].split("/", 3)]
    bank = fields[1].casefold() if len(fields) >= 3 else ""
    if bank in _MISSING or not _BANK_CODE.fullmatch(bank):
        bank = ""
    return fields, bank, "".join(match["ref"].split())


def review_upi_payee(description: str, stored_payee_id: str) -> tuple[str | None, str]:
    """Resolve an identity for bulk review only when the narration supports it."""
    if payment := parse_compact_upi(description):
        label = payment.merchant.title() if payment.merchant else payment.handle
        return payment.handle, label or "Payee unavailable"
    label = ""
    stored = stored_payee_id.strip()
    stored_handle = stored if "@" not in description and _UPI_HANDLE.fullmatch(stored) else ""
    structured = upi_fields(description)
    if structured:
        # Read only the counterparty fields. A later memo may mention another VPA.
        fields, bank, _ = structured
        label = _display_name(fields[0])
        # A bank's dedicated VPA field may wrap across PDF lines. Never
        # join arbitrary prose or look in the memo for a second address.
        if "@" in fields[0]:
            candidate = fields[0]
        elif bank:
            candidate = address_field(fields[2])
        else:
            candidate = fields[1] if len(fields) >= 2 and label else ""
        if _UPI_HANDLE.fullmatch(candidate):
            return candidate.casefold(), label or candidate
        if bank and label and not stored_handle:
            fragment = fields[2].casefold()
            if (_HANDLE_FRAGMENT.fullmatch(fragment) and fragment not in _MISSING
                    and not re.fullmatch(r"x+\d*", fragment) and any(c.isalpha() for c in fragment)):
                return f"{label.casefold()}/{bank}/{fragment}", label
    else:
        dashed = _DASH_PAYEE.search(description)
        if dashed:
            return dashed[2].casefold(), _display_name(dashed[1]) or dashed[2]
        payment_text = re.sub(r"\bUPI\s*-\s*", " ", description, count=1, flags=re.I)
        if re.match(r"^\s*upi\s*/", payment_text, re.I):
            # UPI/reference/counterparty/memo and UPI/address/memo
            parts = payment_text.split("/")
            index = 2 if parts[1].strip().isdigit() else 1
            payment_text = parts[index] if len(parts) > index else ""
        handles = {match[1].casefold() for match in _INLINE_HANDLE.finditer(payment_text)}
        if len(handles) == 1:
            handle = handles.pop()
            return handle, handle

    # Older imports may only have the ID in the stored field. When the text
    # contains an address, a legacy ID can be a truncated email or a memo VPA.
    if stored_handle:
        return stored_handle.casefold(), label or stored_handle
    return None, label or "Payee unavailable"


def review_transfer_label(description: str) -> str | None:
    """Display an explicit merchant or transfer name on an individual review row."""
    match = _OTHER_PAYEE.match(description)
    if not match:
        return None
    name = _display_name(match[1])
    # Generic terminal text cannot identify a payee for bulk review or learning.
    if name.casefold() in {"merchant", "unknown merchant", "pos purchase", "debit card",
                           "card purchase", "purchase", "retail purchase"}:
        return None
    if re.fullmatch(r"[^\W\d_][\w &'’.-]*", name) and not re.match(
        r"(?:from|to|a/c|acct|ref|salary|card|payment|transfer)\b", name, re.I
    ):
        return name
    return None

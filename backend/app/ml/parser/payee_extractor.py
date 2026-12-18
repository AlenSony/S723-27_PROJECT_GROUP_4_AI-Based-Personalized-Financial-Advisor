"""Extract payee metadata independently of the historical transaction fingerprint."""
import re

from ..upi import HANDLE, UPI_MARKER, original_compact_address, parse_compact_upi
from ..upi_review import review_upi_payee, upi_fields
from .merchant_codes import MERCHANT_TYPES

_BARE_HANDLE = re.compile(rf"(?<![\w@.+-])({HANDLE})(?![\w@.-])", re.I | re.ASCII)


# ── UPI VPA pattern ──────────────────────────────────────────────────────────
# Matches user@bank style VPAs embedded in narration text.
# Examples: "ravi.kumar@okicici", "9876543210@ybl", "merchant@paytm"
# The local part uses only [a-zA-Z0-9._] (no hyphens) to avoid over-matching
# on narrations like "UPI-SWIGGY-merchant@paytm" where the hyphen-separated
# prefix is not part of the VPA.  The lookbehind excludes alphanumeric, dot,
# and underscore but ALLOWS hyphens as valid separators before the VPA.
_UPI_VPA_PATTERN = re.compile(
    r"(?<![a-zA-Z0-9._])([a-zA-Z0-9._]+@[a-zA-Z]{2,})",
)

# ── NEFT / IMPS / RTGS reference ────────────────────────────────────────────
# Matches structured payment references like:
#   NEFT/N123456789012/RAVI KUMAR
#   IMPS/412345678901/SALARY
#   RTGS/HDFC1234567890/...
_PAYMENT_REF_PATTERN = re.compile(
    r"\b((?:NEFT|IMPS|RTGS)[/-]\s*[A-Z0-9]{6,30})",
    re.IGNORECASE,
)

# ── UPI transaction reference ───────────────────────────────────────────────
# Matches UPI reference numbers: "UPI/123456789012/..." or "UPI-REF: 123456789012"
_UPI_REF_PATTERN = re.compile(
    r"\b(?:UPI)[/-]\s*(\d{10,14})",
    re.IGNORECASE,
)

# ── Account number fragment ─────────────────────────────────────────────────
# Matches "A/C XX1234" or "Acct ...5678" style fragments at end of narration.
# Only extracts the last 4–6 digits to avoid capturing random numbers.
_ACCOUNT_FRAGMENT_PATTERN = re.compile(
    r"(?:A/?C|ACCT?|ACCOUNT)\s*(?:NO\.?\s*)?[X*.\s]*(\d{4,6})\b",
    re.IGNORECASE,
)

# ── Phone number as payee (UPI P2P) ─────────────────────────────────────────
# Indian mobile numbers: 10 digits starting with 6-9, sometimes prefixed with +91
_PHONE_PATTERN = re.compile(
    r"(?:\+91[-\s]?)?([6-9]\d{9})\b",
)


def identity_v2_payee(description: str) -> str:
    """Frozen compatibility input for previously uploaded PDFs. Never display or learn from it."""
    if not description:
        return ""

    text = str(description)
    if (address := original_compact_address(text)) is not None:
        return address

    # 1. UPI VPA — most specific and stable
    vpa_match = _UPI_VPA_PATTERN.search(text)
    if vpa_match:
        vpa = vpa_match.group(1).lower()
        # Quick sanity check: must have a reasonable domain part
        # Filter out email-like matches that are clearly not VPAs
        domain = vpa.split("@")[1] if "@" in vpa else ""
        # Common UPI handle suffixes
        _UPI_DOMAINS = {
            "okicici", "oksbi", "okaxis", "okhdfcbank", "ybl", "paytm",
            "apl", "upi", "ibl", "axl", "sbi", "icici", "hdfcbank",
            "kotak", "indus", "federal", "rbl", "idbi", "boi", "bob",
            "pnb", "allbank", "axisbank", "fbl", "idfcfirst", "jupiteraxis",
            "slice", "cred",
        }
        # Accept if domain looks like a UPI handle OR if it's short enough
        # to plausibly be one (many new banks/fintechs add handles)
        if domain in _UPI_DOMAINS or len(domain) <= 15:
            return vpa

    # 2. NEFT/IMPS/RTGS reference
    ref_match = _PAYMENT_REF_PATTERN.search(text)
    if ref_match:
        return ref_match.group(1).upper().replace(" ", "")

    # 3. UPI transaction reference number
    upi_ref_match = _UPI_REF_PATTERN.search(text)
    if upi_ref_match:
        return f"UPI/{upi_ref_match.group(1)}"

    # 4. Account number fragment
    acct_match = _ACCOUNT_FRAGMENT_PATTERN.search(text)
    if acct_match:
        return f"ACCT-XX{acct_match.group(1)}"

    # 5. Phone number
    phone_match = _PHONE_PATTERN.search(text)
    if phone_match:
        return phone_match.group(1)

    return ""


PAYEE_FIELDS = (
    "payee_name", "payee_address", "payee_bank", "payee_address_partial",
    "payment_method", "payment_reference", "merchant_code", "merchant_type",
)

_TRANSFER = re.compile(
    r"^(?:FT[_ ]+)?(?P<rail>NEFT|IMPS|RTGS|NFT|IFN|N?ACH(?:CR|DR)|ECS|POS)"
    r"(?:\s*/\s*|\s*-\s*|\s+)(?P<rest>.*)", re.I
)
_REF = re.compile(r"(?=[a-z0-9]*\d)[a-z0-9]{6,32}", re.I)
_IFSC = re.compile(r"[a-z]{4}0[a-z0-9]{6}", re.I)
_GENERIC_NAME = re.compile(
    r"^(?:from|to|a/c|acct|account|ref|salary|card|payment|transfer|txn|credit|debit|"
    r"purchase|unknown|merchant|upi|imps|neft|ach|pos|cash|atm|na|nil|none|paid)\b", re.I
)


def _name(value: str) -> str:
    name = " ".join(value.replace("_", " ").split()).strip(" -.")
    if (not name or not re.search(r"[^\W\d_]{2}", name) or _GENERIC_NAME.search(name)
            or "@" in name or re.search(r"\b(?:[X*]{2,}\d+|\d{6,})\b", name, re.I)):
        return ""
    return name


def _bank_fields(text, fields):
    match = _TRANSFER.match(text)
    if not match:
        return
    rail, rest = match["rail"].upper(), match["rest"]
    fields["payment_method"] = "NEFT" if rail == "NFT" else rail
    parts = [s.strip() for s in rest.split("/" if "/" in rest else "-")]
    if rail == "POS":
        label = re.sub(r"^(?:purchase|debit)\s+", "", parts[0], flags=re.I)
        fields["payee_name"] = _name(re.split(r"\s+(?:card|ref|terminal)\b", label, flags=re.I)[0])
        return
    if rail.startswith(("ACH", "NACH", "ECS")):
        fields["payee_name"] = _name(re.sub(r"[_ ]+\d{4,}$", "", parts[0]))
        return
    if parts[0].upper() in {"DR", "CR", "IN", "OUT", "P2A", "P2P", "P2M", "MBK", "IBK", "IFI", "IFO"}:
        parts = parts[1:]
    if parts and _IFSC.fullmatch(parts[0]):
        fields["payee_bank"] = parts.pop(0).upper()
    # Some banks put the remitter before the reference, others after it.
    for index, part in enumerate(parts[:3]):
        reference = "".join(part.split())
        if _REF.fullmatch(reference):
            fields["payment_reference"] = reference.upper()
            if rail == "IFN":
                return  # clearing route or dividend note, not an explicit counterparty
            if index == 0 and len(parts) > 1:
                fields["payee_name"] = _name(parts[1])
            elif index:
                fields["payee_name"] = _name(parts[index - 1])
            return


def extract_payee_details(description: str, *, debit: bool | None = None) -> dict:
    """Read explicit counterparty fields. Display evidence never creates a grouping key."""
    text = " ".join(str(description or "").split())
    fields = dict.fromkeys(PAYEE_FIELDS, "")
    fields.update(payee_address_partial=False, payee_id="")
    _bank_fields(text, fields)
    if fields["payment_method"]:
        return fields
    if payment := parse_compact_upi(text):
        fields.update(payment_method="UPI", payment_reference=payment.reference,
                      payee_address=payment.address, payee_id=payment.handle or "",
                      payee_address_partial=bool(payment.address and not payment.handle))
        if payment.outgoing and debit is not False:
            fields["payee_name"] = (payment.merchant or "").title()
            if payment.terminal_code in MERCHANT_TYPES:
                fields["merchant_code"] = payment.terminal_code
                fields["merchant_type"] = MERCHANT_TYPES[payment.terminal_code]
        return fields

    if UPI_MARKER.search(text):
        key, label = review_upi_payee(text, "")
        fields["payment_method"] = "UPI"
        if structured := upi_fields(text):
            parts, bank, reference = structured
            fields.update(payee_bank=bank.upper(), payment_reference=reference)
            if bank and key and "/" in key:
                fields.update(payee_address=parts[2], payee_address_partial=True)
        elif match := re.search(r"\bupi\s*[/\-]\s*(\d{10,14})(?:[/\-]|$)", text, re.I):
            fields["payment_reference"] = match[1]
        if key and "@" in key and "/" not in key:
            fields.update(payee_id=key, payee_address=key)
        if label != "Payee unavailable":
            fields["payee_name"] = _name(label)
        return fields

    if "@" in text:
        handles = {m.casefold() for m in _BARE_HANDLE.findall(text)}
        if len(handles) == 1:
            address = handles.pop()
            fields.update(payee_id=address, payee_address=address, payment_method="UPI")
    return fields


def extract_payee_id(description: str) -> str:
    """Compatibility helper for callers that also request bank references."""
    text = str(description or "")
    details = extract_payee_details(text)
    if details["payee_id"] or details["payment_method"] == "UPI":
        return details["payee_id"]
    if match := _PAYMENT_REF_PATTERN.search(text):
        return match[1].upper().replace(" ", "")
    if match := _ACCOUNT_FRAGMENT_PATTERN.search(text):
        return f"ACCT-XX{match[1]}"
    return ""

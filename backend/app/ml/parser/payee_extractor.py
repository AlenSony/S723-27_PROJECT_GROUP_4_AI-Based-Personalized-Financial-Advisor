"""
Payee identifier extraction from transaction narrations.

Extracts stable identifiers (UPI VPAs, NEFT/IMPS/RTGS references, account
number fragments) that the downstream recurring-payment detector uses as
grouping keys.  Prioritizes consistency over completeness — returning an
empty string is preferred over returning a noisy or unreliable ID.
"""
import re
import logging

from ..upi import parse_compact_upi

logger = logging.getLogger(__name__)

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


def extract_payee_id(description: str) -> str:
    """Extract the most specific stable payee identifier from a narration.

    Priority order (most specific → least):
      1. UPI VPA (name@bank)
      2. NEFT/IMPS/RTGS reference code
      3. UPI transaction reference number
      4. Account number fragment
      5. Phone number (UPI P2P transfers)

    Returns:
        The extracted identifier string, or "" if nothing confident was found.
    """
    if not description:
        return ""

    text = str(description)
    if payment := parse_compact_upi(text):
        # A trailing reference or an address in the memo is not the payee.
        return payment.handle or ""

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

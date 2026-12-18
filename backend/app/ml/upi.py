"""Read structured UPI counterparties before removing statement punctuation."""

from dataclasses import dataclass
import re


UPI_MARKER = re.compile(r"\bupi(?:[\s_-]*(?:out|in))?\b", re.I)
HANDLE = r"[a-z0-9][a-z0-9._+\-]*@[a-z][a-z0-9]+"
_HANDLE = re.compile(HANDLE, re.I | re.ASCII)
_PROSE = re.compile(r"^(?:ask|to|from|contact|paid|payment|memo|via)\s+", re.I)


def address_field(value: str) -> str:
    """Repair wrapped address fields without joining instructions to a VPA."""
    value = value.strip()
    if _PROSE.match(value) or value.count("@") > 1:
        return ""
    return "".join(value.split()).casefold()


_COMPACT = re.compile(
    r"\bupi[\s_-]*(?P<direction>out|in)\s*/\s*\d[\d\s]*/"
    r"(?P<payee>[^/]*)(?:/(?P<tail>.*))?", re.I | re.S,
)


def original_compact_address(description: str) -> str | None:
    """Return the compact field as used by the v2 transaction fingerprint."""
    match = _COMPACT.search(description)
    if not match:
        return None
    address = "".join(match["payee"].split()).casefold()
    return address if _HANDLE.fullmatch(address) else ""

# In this compact layout, the 24-character address column can end in the
# middle of a valid-looking PSP suffix. Never fill missing characters.
_COMPLETE_SUFFIXES = {
    "okicici", "okaxis", "oksbi", "okhdfcbank", "okbizaxis", "okpayaxis",
    "ybl", "paytm", "apl", "upi", "ibl", "axl", "sbi", "icici", "hdfcbank",
    "axisbank", "indus", "federal", "fbl", "yesbank", "kotakpay", "barodampay",
    "cnrb", "sib", "idfcbank", "pty", "ptys", "jupiteraxis", "yescred",
}

# Remove only known payment processors at the edges of the merchant field.
# A QR ID, a person's address or a processor alone is not a merchant name.
_PROCESSOR = r"(?:cf|cp|cashfree|payu|rzp?|razorpay|easebuzz|billdesk|ccavenue)"
_PREFIX = re.compile(rf"^{_PROCESSOR}[._-]+")
_SUFFIX = re.compile(rf"[._-]+{_PROCESSOR}\d*$")
_BRANDS = {
    "amazonprimevideo": "amazon prime video", "bookmyshow": "bookmyshow",
    "swiggyinstamart": "swiggy instamart", "swiggy": "swiggy", "zomato": "zomato",
    "bigbasket": "bigbasket", "zepto": "zepto", "blinkit": "blinkit",
    "jiomart": "jiomart", "dmart": "dmart", "chaihut": "chai hut",
    "netflix": "netflix", "spotify": "spotify", "hotstar": "hotstar",
    "youtubepremium": "youtube premium", "flipkart": "flipkart", "myntra": "myntra",
    "apollopharmacy": "apollo pharmacy", "medplus": "medplus",
    "gpayrecharge": "gpay recharge", "gpaytvinternet": "gpay tv internet",
    "keralartc": "kerala rtc", "kmrlprepaidcard": "kmrl prepaid card",
    "irctc": "irctc", "uber": "uber", "olacabs": "ola cabs",
    "apjabdulkalamtechnol": "apj abdul kalam technological university",
    "apjabdulkalamtechnologicaluniversity": "apj abdul kalam technological university",
    "groww": "groww", "zerodha": "zerodha",
}
_SHOP_TYPE = re.compile(
    r"([a-z]{3,})(supermarket|hypermarket|pharmacy|hospital|bakery|restaurant|"
    r"petrolpump|metrocard|bookstore|grocerystore)"
)


def merchant_name(address: str) -> str | None:
    """Decode strong merchant evidence from the local part of a UPI address."""
    local = address.partition("@")[0].casefold()
    local = re.sub(r"[._-]\d+$", "", local)
    local = _SUFFIX.sub("", _PREFIX.sub("", local))
    compact = re.sub(r"[._-]", "", local)
    key = re.sub(r"(?:upi|online|offline|payments?)\d*$", "", compact)
    key = re.sub(r"^(gpayrecharge|kmrlprepaidcard)\d+$", r"\1", key)
    if name := _BRANDS.get(key):
        return name
    if match := _SHOP_TYPE.fullmatch(key):
        return f"{match[1]} {match[2]}"
    return None


@dataclass(frozen=True)
class UPIPayment:
    outgoing: bool
    address: str
    merchant: str | None
    memo: str
    reference: str = ""
    terminal_code: str = ""

    @property
    def handle(self) -> str | None:
        if (self.terminal_code and len(self.address) == 24
                and self.address.partition("@")[2] not in _COMPLETE_SUFFIXES):
            return None
        return self.address if _HANDLE.fullmatch(self.address) else None


def parse_compact_upi(description: str) -> UPIPayment | None:
    """Parse UPIOUT/ref/address/memo and UPI_IN/ref/address/memo.

    PDF line wrapping can insert spaces anywhere inside a VPA. Repair only
    this slash-delimited field. A truncated address can identify a merchant,
    but must never become a bulk-review or personalization key.
    """
    match = _COMPACT.search(description)
    if not match:
        return None
    address = address_field(match["payee"])
    outgoing = match["direction"].casefold() == "out"
    # The end of the bank suffix may be cut off after the @. The local part
    # can still carry a recognizable merchant even when handle is unavailable.
    merchant = merchant_name(address) if outgoing and address.count("@") <= 1 else None
    reference = "".join(match[0].split("/", 2)[1].split())
    parts = (match["tail"] or "").split("/")
    terminal = "".join(parts[-1].split())
    if len(reference) != 12 or len(parts) > 2 or not re.fullmatch(r"\d{4}", terminal):
        terminal = ""
    memo = "" if terminal and len(parts) == 1 else parts[0]
    return UPIPayment(outgoing, address, merchant, memo, reference, terminal)

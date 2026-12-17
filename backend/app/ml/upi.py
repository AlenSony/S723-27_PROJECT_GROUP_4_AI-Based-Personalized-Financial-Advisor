"""Read structured UPI counterparties before removing statement punctuation."""

from dataclasses import dataclass
import re


UPI_MARKER = re.compile(r"\bupi(?:[\s_-]*(?:out|in))?\b", re.I)
HANDLE = r"[a-z0-9][a-z0-9._+\-]*@[a-z][a-z0-9]+"
_HANDLE = re.compile(HANDLE, re.I | re.ASCII)
_COMPACT = re.compile(
    r"\bupi[\s_-]*(?P<direction>out|in)\s*/\s*\d[\d\s]*/"
    r"(?P<payee>[^/]*)(?:/(?P<memo>[^/]*))?", re.I,
)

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

    @property
    def handle(self) -> str | None:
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
    address = "".join(match["payee"].split()).casefold()
    outgoing = match["direction"].casefold() == "out"
    # The end of the bank suffix may be cut off after the @. The local part
    # can still carry a recognizable merchant even when handle is unavailable.
    merchant = merchant_name(address) if outgoing and address.count("@") <= 1 else None
    return UPIPayment(outgoing, address, merchant, match["memo"] or "")

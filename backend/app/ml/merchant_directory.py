"""Offline merchant evidence. Public brand tokens and private exact addresses never mix."""

import csv
import re
from functools import lru_cache
from pathlib import Path

from .category_suggestions import EXPENSE_CATEGORIES
from .upi import parse_compact_upi
from .upi_review import extract_upi_debit_memo, upi_memo_categories

_DIRECTORY = Path(__file__).parent / "data" / "merchant_directory.csv"
_PROCESSOR = r"(?:cashfree|razorpay|payu|billdesk|ccavenue|rzp)"
_PREFIX = re.compile(rf"^{_PROCESSOR}[._-]")
_SUFFIX = re.compile(rf"[._-](?:{_PROCESSOR}|payments?|online|upi)$")
_GENERIC = {"cred.club", "gokiwitech.bdpg", "paytm", "googlepay", "phonepe", "gpay",
            "razorpay", "cashfree", "payu", "billdesk", "bharatpe"}
_INCOMING = re.compile(r"\bupi(?:[\s_-]*in\b|\s*/\s*cr\b)", re.I)
_OUTGOING = re.compile(r"\bupi(?:[\s_-]*out\b|\s*/\s*(?:dr|p2m)\b)", re.I)
# Industry hints can corroborate a model prediction, never resolve a payment alone.
_TYPES = {
    "Groceries": ("supermarket", "hypermarket", "grocerystore", "kirana", "grocers"),
    "Food & Delivery": ("restaurant", "canteen", "bakery", "cafeteria", "foodcourt"),
    "Healthcare": ("pharmacy", "diagnostics", "medicalstore", "dentalclinic"),
    "Transport": ("petrolpump", "fuelstation", "taxicabs", "metrocard"),
    "Education": ("schoolfees", "tuitioncentre", "collegefees"),
    "Entertainment": ("cinemas", "multiplex", "gamingarcade"),
}


@lru_cache(maxsize=1)
def directory():
    entries = {}
    with _DIRECTORY.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            for alias in row["aliases"].split("|"):
                if (not re.fullmatch("[a-z0-9]+", alias) or alias in entries
                        or alias in _GENERIC or row["category"] not in EXPENSE_CATEGORIES):
                    raise ValueError("Invalid or duplicate merchant directory entry")
                entries[alias] = row["name"], row["category"]
    return entries


def merchant_token(identity):
    kind, key = identity
    if kind == "pos":
        return re.sub(r"[\s.'’_-]", "", key)
    if kind != "upi":
        return ""
    local = key.partition("@")[0]
    if local in _GENERIC:
        return ""
    # Keep digits and unknown affixes. Do not strip arbitrary names from the VPA.
    return re.sub(r"[._-]", "", _SUFFIX.sub("", _PREFIX.sub("", local)))


def shared_processor(identity):
    return identity[0] != "pos" and identity[1].partition("@")[0] in _GENERIC


def direction_conflict(identity, description):
    marker = _OUTGOING if identity[0] == "upi_credit" else _INCOMING
    return bool(marker.search(description))


def purpose_hint(identity, description):
    """Return a single independent purpose or a conflict marker."""
    memo = extract_upi_debit_memo(description)
    labels = set(upi_memo_categories(memo)) if memo else set()
    token = merchant_token(identity)
    for category, endings in _TYPES.items():
        if token.endswith(endings):
            labels.add(category)
    return next(iter(labels)) if len(labels) == 1 else ("conflict" if labels else None)


def lookup_merchant(identity, description):
    """Match the whole structured merchant field, never a partial name or memo."""
    if identity[0] == "upi":
        if _INCOMING.search(description):
            return None
        if not (parse_compact_upi(description) or
                re.search(r"\bupi\s*/\s*(?:dr|p2m)\s*/\s*\d+\s*/", description, re.I)):
            return None
    merchant = directory().get(merchant_token(identity))
    if merchant and purpose_hint(identity, description) in (None, merchant[1]):
        return merchant
    return None

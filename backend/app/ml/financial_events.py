"""Financial evidence that needs the original bank fields and payment direction."""
import re

from .upi import parse_compact_upi
from .upi_review import review_upi_payee


DIVIDEND = "Investment Income"
SETTLEMENT = "Investment Settlement"
CARD_REPAYMENT = "Credit Card Repayment"
ADVERTISING = "Advertising"

_CLEARING = re.compile(r"^(?:achdr|nachdr)/(?:indianclearingcorp(?:oration)?(?:ltd)?|iccl)/")
_BRANCH = re.compile(r"^acxfrfromsol(\d+)to(\d+)$")
# Some issuers join DIV directly to the name and year. A bare suffix
# without a year (for instance INDIV) is not enough to establish income.
_DIVIDEND = re.compile(r"(?:^|[^a-z])(?:dividends?|div)(?=[^a-z]|$)|[a-z]div(?=[_\s-]*\d)")
_CARD_BILL = re.compile(
    r"\b(?:credit\s*card|cc)\s+(?:bill\s+)?(?:repayment|payment|pmt|billpay|autopay)\b"
)


def _compact(description: str) -> str:
    return re.sub(r"[\s_]+", "", description.casefold())


def is_clearing_debit(description: str) -> bool:
    return bool(_CLEARING.match(_compact(description)))


def is_reversed_payment(description: str) -> bool:
    return bool(re.search(
        r"(?<![a-z0-9])(?:refund|reversal|reversed|failed|rev)(?![a-z0-9])",
        description.casefold(),
    ))


def branch_movement(description: str) -> tuple[str, str] | None:
    match = _BRANCH.fullmatch(_compact(description))
    if match and match[1] != match[2]:
        return match[1], match[2]
    return None


def financial_event(description: str, debit: bool | None = None) -> str | None:
    """Return Transfer for incomplete or contradictory evidence, never infer salary."""
    text = description.casefold().strip()
    compact = _compact(text)
    reversed_payment = is_reversed_payment(text)
    if branch_movement(text):
        return "Transfer"  # a second, opposite leg must be present in the ledger
    if is_clearing_debit(text):
        if debit is False or reversed_payment:
            return "Transfer"
        if re.search(r"\b(?:sip|mutual fund|mf purchase)\b", text.replace("_", " ")):
            return SETTLEMENT
        return "Transfer"  # require supporting history for a generic clearing mandate

    words = re.sub(r"[^a-z0-9]+", " ", text)
    if compact.startswith(("achcr/", "nachcr/", "ifn/", "neft/", "ecs/")):
        if _DIVIDEND.search(text):
            credit = debit is False or (debit is None and compact.startswith(("achcr/", "nachcr/")))
            return DIVIDEND if credit and not reversed_payment else "Transfer"
    if compact.startswith(("dividendcredit", "dividendpaid", "dividend/")):
        return DIVIDEND if debit is False and not reversed_payment else "Transfer"

    payment = parse_compact_upi(text)
    if payment:
        if not payment.outgoing or debit is False:
            return "Transfer"
        local = payment.address.partition("@")[0]
    elif re.search(r"\bupi\s*/\s*(?:dr|p2m)\s*/", text):
        key, _ = review_upi_payee(text, "")
        local = key.partition("@")[0] if key and "@" in key else ""
    else:
        local = ""
    if local:
        if local in {"gpay-creditcard", "creditcard.billpay", "cred.creditcard"}:
            return CARD_REPAYMENT if debit is not False and not reversed_payment else "Transfer"
        if re.fullmatch(r"(?:facebook|meta|google)[._-]ads(?:manager)?(?:[._-](?:payu|razorpay))?", local):
            return ADVERTISING if debit is not False and not reversed_payment else "Transfer"
        if local in {"cred.club", "gokiwitech.bdpg"}:
            return "Transfer"
        return None

    if _CARD_BILL.search(words) and not re.search(r"\bupi\b", words):
        if reversed_payment or re.search(r"\b(?:purchase|fee)\b", words):
            return "Transfer"
        return CARD_REPAYMENT if debit is True else "Transfer"
    if re.match(r"^(?:pos |ecom |debit card )?(?:facebook|meta|google) ads(?:manager)?\b", words):
        return ADVERTISING if debit is True and not reversed_payment else "Transfer"
    return None


def excluded_from_spending(txn: dict) -> bool:
    """Settling a card balance is not another purchase of the items on the card."""
    return bool(txn.get("is_internal_transfer") or txn.get("category") in {
        "Own Account Transfer", CARD_REPAYMENT,
    })

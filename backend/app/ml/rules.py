"""
Rule-based merchant -> category matcher.
This is the fast, deterministic, auditable first pass. It runs BEFORE the ML
classifier so common, well-known merchants never need a model call at all.

Design notes (informed by real Indian bank narration formats and open UPI
transaction datasets):

1. ORDER IS LOAD-BEARING. RULES is checked top-to-bottom, first match wins.
   More SPECIFIC / compound patterns must come before more GENERIC ones that
   could also appear inside the same narration. Two concrete real-world
   collisions this file guards against:
     - "AMAZON PRIME VIDEO" contains both "amazon" (Shopping) and
       "prime video" (Subscriptions) - Subscriptions/Entertainment/Travel
       are therefore checked before the generic Shopping block.
     - "SWIGGY INSTAMART" contains both "swiggy" (Food & Delivery) and is
       actually a grocery order - Groceries is checked before Food & Delivery.

2. PAYMENT GATEWAYS ARE DELIBERATELY EXCLUDED. Narrations often route
   through an aggregator (Razorpay, Cashfree, PayU, Billdesk, CCAvenue,
   Paytm, PhonePe) rather than showing the underlying merchant. A rule like
   "razorpay -> Category X" would be wrong for most transactions since the
   same gateway processes payments across every category. These are left
   unmatched here on purpose and fall through to the ML/LLM layer, which can
   use the rest of the narration for context.

3. UPI/IMPS TRANSFER-TYPE MARKERS. Real narrations often include P2M
   (person-to-merchant), P2A (person-to-account) or P2P (person-to-person).
   P2A/P2P mean this is a peer transfer, not a spend category - see
   `detect_transfer_type()` below. The categorizer/orchestrator should use
   this to prefer the recurring-payee detector's "Recurring transfer" /
   generic "Transfer" label over forcing a merchant category.

4. SHORT/AMBIGUOUS TOKENS ARE AVOIDED. e.g. bare "vi" (Vodafone Idea's
   rebrand) or bare "google" were deliberately left out or narrowed to
   specific product names (e.g. "google play" not "google") because they
   produce false positives against unrelated narration text.
"""
import logging
import re

from .financial_events import ADVERTISING, CARD_REPAYMENT, DIVIDEND, SETTLEMENT

logger = logging.getLogger(__name__)

CASH_DEPOSIT_CATEGORY = "Cash Deposit"
UPI_REVERSAL_CATEGORY = "UPI Reversal"
PERSONAL_CREDITS = {
    "Family Support": "family_support",
    "Reimbursement": "reimbursement",
    "Shared Expense Settlement": "shared_expense_settlement",
    "Refund": "refund",
    "Personal Transfer": "personal_transfer",
}
VARIABLE_INCOME = {"Business Income", "Freelance Income"}
CREDIT_CATEGORIES = set(PERSONAL_CREDITS) | VARIABLE_INCOME
NON_INCOME_CREDIT_TYPES = {
    **PERSONAL_CREDITS,
    CASH_DEPOSIT_CATEGORY: "cash_deposit",
    UPI_REVERSAL_CATEGORY: "upi_reversal",
}

# (regex pattern, category, financial_role, spend_type) - order matters, first match wins.
RULES = [
    # Address-only UPI rows have no verified merchant or purpose.
    (r"^upi (?:dr|cr) vpa\b", "Transfer", "Ambiguous Transfer", "discretionary"),
    # --- Structural / non-merchant transaction types (checked first: these
    # are unambiguous statement codes, not merchant names, so there's no
    # risk of them being "stolen" by a later, more generic merchant rule) ---
    (r"\b(sms\s*chg|annual\s*fee|amc\s*chg|min\s*bal\s*chg|penal\s*charge|chq\s*bounce|gst\s*on\s*chg)\b", "Bank Charges & Fees", "Unclassified", "non_discretionary"), # May need refinement
    (r"\batm\s+(?:card\s+)?(?:pending\s+)?(?:amc|annual\s+maintenance(?:\s+charges?)?)\b", "Bank Charges & Fees", "Unclassified", "non_discretionary"),
    (r"\bupi\s+rev(?:ersal)?\b", UPI_REVERSAL_CATEGORY, "Payment Reversal", "non_discretionary"),
    (r"\b(int\.?\s*cr|interest\s*credit(ed)?|cashback)\b", "Interest & Cashback", "Income", "non_discretionary"),
    (r"^(?:c(?:a)?sh\s*dep(?:osit)?\b|cdm(?:\d+|\b)|atm\s+cash\s+dep(?:osit)?\b)", CASH_DEPOSIT_CATEGORY, "Cash Deposit", "non_discretionary"),
    (r"\b(atm[\s\-]?wdl|atm[\s\-]?cash|cash\s*withdrawal)\b", "ATM & Cash Withdrawal", "Unclassified Cash", "discretionary"),

    (r"\b(?:advance tax|self assessment tax|income tax (?:payment|challan)|tax challan)\b", "Income Tax", "Essential", "non_discretionary"),
    # A SIP collected via NACH is still an investment, not an EMI.
    (r"\b(?:sip|mutual fund)\b", "Investments", "Savings", "non_discretionary"),
    # --- Income (checked early so "salary" narration text doesn't get
    # swallowed by an unrelated merchant-name coincidence) ---
    (r"\b(salary|payroll|stipend)\b", "Salary/Income", "Income", "non_discretionary"),

    # Incoming UPI merchant names and payment handles don't establish the
    # source of a credit. Keep these in review unless an explicit rule above
    # already identified the source or type of credit.
    (r"\bupi\s+cr\b", "Transfer", "Ambiguous Transfer", "discretionary"),
    # The remitter on an ACH credit may also be a retailer or utility.
    # Only explicit income evidence above should override credit review.
    (r"^ach\s*cr\b", "Transfer", "Ambiguous Transfer", "discretionary"),
    (r"\bgoog\s*payme\b", "Interest & Cashback", "Income", "non_discretionary"),

    # --- Loans, EMIs, insurance, investments, education (fairly distinctive
    # vocab, low collision risk, but ahead of generic Shopping/Subscriptions) ---
    (r"\b(emi|bajaj\s*fin(ance)?|home\s*credit|muthoot|moneyview|\bnach\b|loan\s*repayment)\b", "Loan/EMI", "Essential", "non_discretionary"),
    (r"\b(\blic\b|hdfc\s*life|icici\s*prudential|policybazaar|max\s*life|star\s*health|bajaj\s*allianz|sbi\s*life|pmsby|pmjjby|new\s*india\s*assura)\b", "Insurance", "Essential", "non_discretionary"),
    (r"\b(zerodha|groww|upstox|coin\s*by\s*zerodha|kuvera|paytm\s*money|indmoney|smallcase|mutual\s*fund|\bsip\b|\bnps\b|\bppf\b|\bapy\b)\b", "Investments", "Savings", "non_discretionary"),
    # Banks truncate institution names and UPI payee handles in statement narrations.
    # Require both markers for abbreviated names, since "college" alone is ambiguous.
    (r"\b(?:apj\s+abdu(?:l)?\s+hdfc\s+apjabdulka\w*|college\s+sbin\s+cechengann(?:ur)?|apj\s+abdul\s+kalam\s+technological\s+university|college\s+of\s+engineering\s+chengannur)\b", "Education", "Essential", "non_discretionary"),
    (r"\b(byju'?s?|unacademy|vedantu|udemy|coursera|upgrad|tuition\s*fee|college\s*fee|school\s*fee|schoolfee)\b", "Education", "Essential", "non_discretionary"),

    # Merchant types extracted from compact UPI addresses. Keep these scoped
    # to the merchant field so that free-text notes cannot trigger them.
    (r"^upi dr [a-z]+ (?:supermarket|hypermarket|grocerystore)$", "Groceries", "Essential", "non_discretionary"),
    (r"^upi dr (?:chai hut|[a-z]+ (?:bakery|restaurant))$", "Food & Delivery", "Discretionary", "discretionary"),
    (r"^upi dr (?:kerala rtc|kmrl prepaid card|[a-z]+ (?:petrolpump|metrocard))$", "Transport", "Essential", "non_discretionary"),
    (r"^upi dr gpay (?:recharge|tv internet)$", "Utilities", "Essential", "non_discretionary"),
    (r"^upi dr [a-z]+ bookstore$", "Shopping", "Discretionary", "discretionary"),
    # --- Groceries BEFORE Food & Delivery (e.g. "swiggy instamart") ---
    (r"\b(bigbasket|blinkit|zepto|swiggy\s*instamart|dunzo|jiomart|\bdmart\b|reliance\s*fresh|reliance\s*smart|spencer'?s|nature'?s\s*basket|grofers|m\s*m\s*mart|\blulu\b)\b", "Groceries", "Essential", "non_discretionary"),
    # Match truncated restaurant names in the UPI payee field, using the
    # following bank code to distinguish them from personal names and memos.
    (
        r"\bupi\s+dr\s+(?:ifthar\s+ut\s*ib|funduq\s+a\s+yesb|"
        r"cafe\s+clu\s+sibl|kizza\s+gr\s+yesb|delicia\s+sibl|deva\s+cafe\s+ioba)\b",
        "Food & Delivery", "Discretionary", "discretionary",
    ),
    (r"\b(swiggy|zomato|ubereats|dominos|mcdonald'?s?|kfc|pizza\s*hut|faasos|box8|freshmenu|eatsure|le\s*kitchen|juice\s*hub|jo\s*bakery|burger\s*k)\b", "Food & Delivery", "Discretionary", "discretionary"),

    # --- Travel BEFORE local Transport (e.g. "indigo" flight vs local fuel) ---
    (r"\b(makemytrip|goibibo|ixigo|irctc|indigo|spicejet|vistara|air\s*india|\boyo\b|airbnb|redbus|bdpg2\s*ir)\b", "Travel", "Discretionary", "discretionary"),
    (r"railway", "Travel", "Discretionary", "discretionary"),
    (r"\b(uber|ola|rapido|petrol|\bfuel\b|fuels|indianoil|hpcl|bpcl|star\s*fuels|hp\s*petro|fastag|metro\s*card)\b", "Transport", "Essential", "non_discretionary"),

    # --- Entertainment / Subscriptions BEFORE Shopping (e.g. "amazon prime video") ---
    (r"\b(bookmyshow|\bpvr\b|\binox\b|cinepolis)\b", "Entertainment", "Discretionary", "discretionary"),
    # A Google Play payment handle identifies the channel, not a recurring
    # charge. Generic debits through this handle need review unless the memo
    # contains subscription or mandate evidence.
    (
        r"\bupi\s+dr\s+google\s+a\s+utib\s+playstoreg\b"
        r"(?!.*\b(?:mand(?:ate)?|auto\s*pay|subscription|recurring)\b)",
        "Transfer", "Ambiguous Transfer", "discretionary",
    ),
    (r"\b(netflix|spotify|hotstar|prime\s*video|youtube\s*premium|google\s*play|google\s*one|audible|sonyliv|zee5|jiocinema|gaana|wynk|apple\.com|scribd|jiosaavn)\b|\bplaystore", "Subscriptions", "Discretionary", "discretionary"),
    (r"\b(amazon|flipkart|myntra|ajio|nykaa|meesho|snapdeal|tata\s*cliq|\bcroma\b|reliance\s*digital|decathlon)\b", "Shopping", "Discretionary", "discretionary"),

    (r"\brent\b|\blandlord\b", "Rent", "Essential", "non_discretionary"),
    (r"\b(electricity|water\s*bill|broadband|airtel|\bjio\b|bsnl|act\s*fibernet|tata\s*power|adani\s*electricity|gas\s*cylinder|indane|hp\s*gas|bharat\s*gas|\bvodafon|gpay\s*bp\s*re|gpayrechar|bhimrechar)", "Utilities", "Essential", "non_discretionary"),
    (r"\b(hospital|pharmacy|apollo|clinic|medplus|practo|\b1mg\b|pharmeasy|netmeds|cult\.?fit|curefit|healthians|diagnostics)\b", "Healthcare", "Essential", "non_discretionary"),

    # --- Generic bank transaction-type / peer-transfer markers ---
    # These MUST be checked LAST among category rules. They are broad, structural 
    # catch-alls (e.g., a bank prefixing all UPI debits with "WDL TFR").
    # If placed earlier, they swallow valid merchant names (e.g. "WDL TFR SWIGGY" 
    # would incorrectly become Transfer instead of Food & Delivery).
    (r"\bwdl\s*tfr\b", "Transfer", "Ambiguous Transfer", "discretionary"),
    (r"\b(upi|imps)\b.*\b(p2p|p2a)\b|\b(p2p|p2a)\b.*\b(upi|imps)\b", "Transfer", "Ambiguous Transfer", "discretionary"),

    # --- Bare ATM catch-all (checked LAST so merchant-specific rules like
    # Travel/railway get first shot at POS-ATM-routed purchase narrations
    # that happen to contain "ATM" as a network prefix) ---
    (r"\batm\b", "ATM & Cash Withdrawal", "Unclassified Cash", "discretionary"),
]

_COMPILED_RULES = [(re.compile(pattern), category) for pattern, category, _, _ in RULES]

_CATEGORY_TO_ROLE = {category: role for _, category, role, _ in RULES}
_CATEGORY_TO_ROLE.update({
    **dict.fromkeys(PERSONAL_CREDITS, "Non-income Credit"),
    **dict.fromkeys(VARIABLE_INCOME, "Income"),
    DIVIDEND: "Income",
    SETTLEMENT: "Savings",
    CARD_REPAYMENT: "Card Repayment",
    ADVERTISING: "Discretionary",
    "Own Account Transfer": "Internal Transfer",
    "Salary/Income": "Income",
    "Recurring Income": "Income",
    "Transfer": "Ambiguous Transfer",
    "Uncategorized": "Unclassified",
})

_CATEGORY_TO_SPEND_TYPE = {category: spend_type for _, category, _, spend_type in RULES}
_CATEGORY_TO_SPEND_TYPE.update({
    **dict.fromkeys(CREDIT_CATEGORIES, "non_discretionary"),
    DIVIDEND: "non_discretionary",
    SETTLEMENT: "non_discretionary",
    CARD_REPAYMENT: "non_discretionary",
    ADVERTISING: "discretionary",
    "Own Account Transfer": "non_discretionary",
    "Salary/Income": "non_discretionary",
    "Recurring Income": "non_discretionary",
    "Transfer": "discretionary",
    "Uncategorized": "discretionary",
})

_TRANSFER_TYPE_PATTERN = re.compile(r"\b(p2m|p2a|p2p)\b")

def match_rule(normalized_text: str):
    """Return the matched category, or None if nothing matched."""
    for pattern, category in _COMPILED_RULES:
        if pattern.search(normalized_text):
            return category
    return None


def detect_transfer_type(normalized_text: str):
    """
    Returns 'p2m' (person-to-merchant), 'p2a' (person-to-account), 'p2p'
    (person-to-person), or None if no marker is present in the narration.
    Useful metadata for the orchestrator/recurring-payee logic: a p2a/p2p
    transaction is a peer transfer regardless of which category rule (if
    any) also matched, and should generally defer to recurring-payee
    detection rather than a merchant category.
    """
    match = _TRANSFER_TYPE_PATTERN.search(normalized_text)
    return match.group(1) if match else None


def get_financial_role(category: str) -> str:
    """
    Returns the financial_role associated with a category.
    Returns "Unclassified" and logs a warning for unrecognized categories.
    """
    if category in _CATEGORY_TO_ROLE:
        return _CATEGORY_TO_ROLE[category]
    logger.warning("Unmapped category %r encountered — bucketing as Unclassified.", category)
    return "Unclassified"


def get_spend_type(category: str) -> str:
    """
    Returns the spend_type associated with a category ("discretionary" or "non_discretionary").
    Returns "discretionary" and logs a warning for unrecognized categories.
    """
    if category in _CATEGORY_TO_SPEND_TYPE:
        return _CATEGORY_TO_SPEND_TYPE[category]
    logger.warning("Unmapped category %r encountered — bucketing as discretionary.", category)
    return "discretionary"


TRUST_TIER_FULL_WEIGHT = "full_weight"
TRUST_TIER_TOTALS_ONLY = "totals_only"
TRUST_TIER_FLAG_IF_DRIVING = "flag_if_driving"


def get_trust_tier(source: str, confidence: float) -> str:
    """
    Maps a categorization source + confidence to a trust tier:
      - "rule" or "recurring_pattern" or "temporal_pattern" -> full_weight
      - "ml" with confidence >= 0.7 -> full_weight
      - "ml" with confidence < 0.7 -> totals_only
      - "transfer_code_default" -> totals_only
      - "llm_fallback" / "llm_cache" -> flag_if_driving
      - "error" or unrecognized -> totals_only (with warning)
    """
    if source in ("rule", "recurring_pattern", "temporal_pattern"):
        return TRUST_TIER_FULL_WEIGHT
    elif source == "ml":
        if confidence >= 0.7:
            return TRUST_TIER_FULL_WEIGHT
        else:
            return TRUST_TIER_TOTALS_ONLY
    elif source == "transfer_code_default":
        return TRUST_TIER_TOTALS_ONLY
    elif source in ("llm_fallback", "llm_cache"):
        return TRUST_TIER_FLAG_IF_DRIVING
    else:
        logger.warning("Unrecognized source string %r encountered — mapping to totals_only.", source)
        return TRUST_TIER_TOTALS_ONLY

# Identifies the version of rules logic for future schema recategorizations
RULES_VERSION = "1.9.0"

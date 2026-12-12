"""
Deterministic Intent Router & Multi-Month Slot Extractor.

Runs *before* the LLM to classify known intents via regex/keyword patterns
and extract structured slots (months, categories, period types).  Relative
date references ("right now", "last 3 months") resolve against the user's
latest month with transaction data — not the system clock.

When no rule matches, returns ``Intent.UNKNOWN`` so the caller can fall
back to the LLM-based tool-calling loop.
"""

from __future__ import annotations

import re
from functools import lru_cache
import logging
from datetime import date
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


# ── Intent enum ──────────────────────────────────────────────────────────────

class Intent(str, Enum):
    SPENDING_ANALYSIS = "spending_analysis"
    OVERSPENDING_CHECK = "overspending_check"
    COMPARE_MONTHS = "compare_months"
    CATEGORY_TRANSACTIONS = "category_transactions"
    AVERAGE_SPEND = "average_spend"
    LOAN_AFFORDABILITY = "loan_affordability"
    INVESTMENT_RECOMMENDATIONS = "investment_recommendations"
    MARKET_RESEARCH = "market_research"
    INVESTMENT_EDUCATION = "investment_education"
    UNKNOWN = "unknown"


# ── Slot container ───────────────────────────────────────────────────────────

@dataclass
class ExtractedSlots:
    """Structured slots parsed from the user's message."""
    months: List[str] = field(default_factory=list)      # YYYY-MM strings
    category: Optional[str] = None
    period_type: str = "single"                           # single | range | relative
    raw_months: List[str] = field(default_factory=list)   # original text fragments


@dataclass
class IntentResult:
    """Output of the deterministic intent classifier."""
    intent: Intent
    confidence: float
    slots: ExtractedSlots
    clarification_needed: Optional[str] = None


# ── Month name mapping ──────────────────────────────────────────────────────

MONTH_NAMES: Dict[str, str] = {
    "january": "01", "jan": "01",
    "february": "02", "feb": "02",
    "march": "03", "mar": "03",
    "april": "04", "apr": "04",
    "may": "05",
    "june": "06", "jun": "06",
    "july": "07", "jul": "07",
    "august": "08", "aug": "08",
    "september": "09", "sep": "09", "sept": "09",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
}

# Build a regex that matches any month name (longest first to avoid partial)
_MONTH_NAME_RE = re.compile(
    r"\b(" + "|".join(sorted(MONTH_NAMES.keys(), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


# ── Intent keyword patterns ─────────────────────────────────────────────────
# Ordered by specificity (most specific first within each group).

_COMPARE_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bcompar(?:e|ing|ison)\b",
        r"\bvs\.?\b",
        r"\bversus\b",
        r"\bagainst\b",
        r"\bdifferen(?:ce|t)\b.*\bmonth",
        r"\bhow\s+does?\s+\w+\s+(?:compare|stack|measure)",
    ]
]

_AVERAGE_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\baverage\b.*\b(?:spend|month|across)\b",
        r"\bmean\b.*\bspend",
        r"\bacross\b.*\bmonth",
        r"\baverage\b.*\b(?:last|past)\s+\d+\s+months?\b",
        r"\b(?:last|past)\s+\d+\s+months?\b.*\baverage\b",
    ]
]

_OVERSPENDING_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\boverspend",
        r"\bover[\s-]*budget",
        r"\bspending\s+too\s+much",
        r"\bam\s+i\s+(?:spending|over)",
        r"\bexceed(?:ing|ed|s)?\b.*\b(?:budget|limit)",
        r"\bflagged\b",
        r"\babove\s+(?:normal|budget|average|baseline)\b",
    ]
]

_CATEGORY_TXN_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\btransactions?\s+(?:behind|for|in|from)\b",
        r"\bshow\s+(?:me\s+)?(?:the\s+)?transactions?\b",
        r"\bwhat\s+(?:did\s+i|transactions?|are\s+the)\b.*\bspend",
        r"\bdrill[\s-]*down\b",
        r"\bbreakdown\b.*\bcategory\b",
        r"\btop\s+(?:spending\s+)?category\b.*\btransaction",
        r"\btransaction.*\btop\s+(?:spending\s+)?category\b",
    ]
]

_SPENDING_ANALYSIS_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\banalyz(?:e|ing)\s+(?:my\s+)?spend",
        r"\bspending\s+pattern",
        r"\bhow\s+(?:did\s+i|much\s+did\s+i|am\s+i)\s+spend",
        r"\bspending\s+(?:summary|report|overview|analysis|breakdown)\b",
        r"\bwhere\s+(?:did|does|is)\s+my\s+money",
    ]
]

_LOAN_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bloan\b",
        r"\bemi\b",
        r"\bborrow",
        r"\bafford",
        r"\bfoir\b",
        r"\bmortgage\b",
    ]
]

_INVESTMENT_SUBJECT = re.compile(
    r"\b(?:stocks?|shares?|equities|etfs?|mutual funds?|invest(?:ments?|ing)?|"
    r"portfolios?|sips?|asset allocation|nifty(?:\s*50)?|sensex|nse|bse)\b"
    r"|\b[a-z][a-z0-9&-]*\.(?:ns|bo)\b"
)
_INVESTMENT_ADVICE = re.compile(
    r"\b(?:recommend(?:ations?|ed)?|stock picks?|suitable|suited|"
    r"for my (?:portfolio|goals?)|(?:good|best|right) for me|"
    r"my risk (?:profile|tolerance)|"
    r"based on my (?:income|savings|budget|finances)|"
    r"(?:should|could|can) (?:i|we) (?:buy|sell|hold|invest|allocate|pick)|"
    r"(?:where|what) (?:can|do|should) (?:i|we) invest|"
    r"(?:stocks?|shares?|etfs?|funds?) to (?:buy|sell|invest in)|"
    r"is .* (?:a good buy|a good investment|worth buying|worth investing in))\b"
)
_ALLOCATION_ADVICE = re.compile(
    r"\b(?:how (?:should|can) i allocate|allocate my)\b.*"
    r"\b(?:surplus|savings|money|portfolio)\b"
)
_INVESTMENT_EDUCATION = re.compile(
    r"^\s*(?:what (?:is|are)|what does|how (?:do|does|to|can)|"
    r"define|explain|teach me|what'?s the difference)\b"
)
_MARKET_DATA_LANGUAGE = re.compile(
    r"\b(?:price|quotes?|gainers?|losers?|highest|lowest|top|best|worst|"
    r"performed|perform(?:ance|ing)|profitable|profitability|market cap|"
    r"net profit|profit margins?|earnings|dividend yield|returns?|opportunity score|"
    r"trading|volume|today|right now)\b"
)
MARKET_COMPARISON_LANGUAGE = re.compile(
    r"\b(?:compar(?:e|ing|ison)|vs|versus|side[- ]by[- ]side|stack up against)\b"
)
_TICKER_QUESTION = re.compile(r"\b(?:buy|sell|hold|dividend|valuation|quote|price)\b")


@lru_cache(maxsize=1)
def _listed_company_pattern() -> re.Pattern:
    from app.services.investment_analysis_service import get_universe_metadata

    names = set()
    for symbol, metadata in get_universe_metadata().items():
        names.add(symbol.split(".")[0].casefold())
        names.add(re.sub(r"\s+(?:ltd\.?|limited)$", "", metadata["name"].casefold()))
    return re.compile(r"(?<![\w&.-])(?:" + "|".join(map(re.escape, sorted(names))) + r")(?![\w&.-])")


def classify_investment_intent(text: str) -> Optional[Intent]:
    """Resolve market facts, education and advice before personal spending rules."""
    lower = text.casefold()
    has_subject = bool(
        _INVESTMENT_SUBJECT.search(lower)
        or (
            (_TICKER_QUESTION.search(lower) or MARKET_COMPARISON_LANGUAGE.search(lower))
            and _listed_company_pattern().search(lower)
        )
    )
    if _ALLOCATION_ADVICE.search(lower) or (
        _INVESTMENT_ADVICE.search(lower)
        and (has_subject or re.search(r"\bwhich (?:one|of (?:these|those))\b", lower))
    ):
        return Intent.INVESTMENT_RECOMMENDATIONS
    if not has_subject and not re.search(r"\b(?:top|biggest) (?:gainers|losers)\b", lower):
        return None
    if _INVESTMENT_EDUCATION.search(lower) and (
        not _MARKET_DATA_LANGUAGE.search(lower)
        or re.search(r"\b(?:differ from|the difference between|what does .+ mean|way to invest)\b", lower)
    ):
        return Intent.INVESTMENT_EDUCATION
    return Intent.MARKET_RESEARCH


# ── Helpers ──────────────────────────────────────────────────────────────────

def get_latest_data_month(transactions: List[Dict[str, Any]]) -> Optional[str]:
    """Find the latest ``YYYY-MM`` that has transaction data.

    Returns ``None`` when the transaction list is empty.
    """
    latest: Optional[str] = None
    for txn in transactions:
        d = txn.get("date", "")
        if isinstance(d, str) and len(d) >= 7:
            month = d[:7]
            if latest is None or month > latest:
                latest = month
    return latest


def get_available_months(transactions: List[Dict[str, Any]]) -> List[str]:
    """Return a sorted list of all ``YYYY-MM`` months present in *transactions*."""
    months: set[str] = set()
    for txn in transactions:
        d = txn.get("date", "")
        if isinstance(d, str) and len(d) >= 7:
            months.add(d[:7])
    return sorted(months)


def _prev_month(yyyy_mm: str) -> str:
    """Return the YYYY-MM string for the month before *yyyy_mm*."""
    y, m = int(yyyy_mm[:4]), int(yyyy_mm[5:7])
    m -= 1
    if m == 0:
        m = 12
        y -= 1
    return f"{y}-{m:02d}"


def format_month_label(yyyy_mm: str) -> str:
    """Return a human-friendly label like ``'June 2026'`` for a YYYY-MM string."""
    _labels = {
        "01": "January", "02": "February", "03": "March", "04": "April",
        "05": "May", "06": "June", "07": "July", "08": "August",
        "09": "September", "10": "October", "11": "November", "12": "December",
    }
    parts = yyyy_mm.split("-")
    if len(parts) == 2 and parts[1] in _labels:
        return f"{_labels[parts[1]]} {parts[0]}"
    return yyyy_mm


# ── Month-name resolution ───────────────────────────────────────────────────

def resolve_month_name(
    name: str,
    latest_data_month: Optional[str] = None,
) -> Optional[str]:
    """Convert a month name or relative phrase to ``YYYY-MM``.

    Resolution priority:
      1. Already ``YYYY-MM`` → pass through.
      2. Named month → infer year from *latest_data_month* (or system clock).
      3. Relative phrase → resolve against *latest_data_month*.
      4. Unrecognised → return ``None``.
    """
    normalized = name.strip().lower()

    # 1. Already YYYY-MM
    if re.match(r"^\d{4}-\d{2}$", normalized):
        return normalized

    # Reference point
    if latest_data_month:
        ref_year = int(latest_data_month[:4])
        ref_month_num = int(latest_data_month[5:7])
    else:
        today = date.today()
        ref_year = today.year
        ref_month_num = today.month

    # 2. Named month
    if normalized in MONTH_NAMES:
        month_num = int(MONTH_NAMES[normalized])
        # If named month is strictly after the reference month, assume prev year
        year = ref_year - 1 if month_num > ref_month_num else ref_year
        return f"{year}-{month_num:02d}"

    # 3. Relative phrases
    if normalized in ("this month", "current", "current month",
                      "now", "right now", "currently"):
        return latest_data_month or date.today().strftime("%Y-%m")

    if normalized in ("last month", "previous", "previous month", "last"):
        base = latest_data_month or date.today().strftime("%Y-%m")
        return _prev_month(base)

    # "N months ago"
    ago_match = re.match(r"(\d+)\s*months?\s*ago", normalized)
    if ago_match:
        n = int(ago_match.group(1))
        base = latest_data_month or date.today().strftime("%Y-%m")
        result = base
        for _ in range(n):
            result = _prev_month(result)
        return result

    return None


# ── Slot extraction ─────────────────────────────────────────────────────────

def extract_slots(
    text: str,
    latest_data_month: Optional[str] = None,
) -> ExtractedSlots:
    """Extract structured month / category / period-type slots from *text*.

    Handles named months, multiple months, ``"last N months"``, and relative
    phrases.  All month resolution uses *latest_data_month* rather than the
    system clock.
    """
    slots = ExtractedSlots()
    lower = text.lower()

    # ── 1. "last N months" pattern ──
    last_n_match = re.search(r"(?:last|past|previous)\s+(\d+)\s+months?", lower)
    if last_n_match:
        n = int(last_n_match.group(1))
        base = latest_data_month or date.today().strftime("%Y-%m")
        months: List[str] = []
        cursor = base
        for _ in range(n):
            months.append(cursor)
            cursor = _prev_month(cursor)
        months.reverse()
        slots.months = months
        slots.period_type = "range"
        slots.raw_months = [last_n_match.group(0)]
        return slots

    # ── 2. Explicit YYYY-MM values ──
    yyyy_mm_matches = re.findall(r"\b(\d{4}-\d{2})\b", text)
    if yyyy_mm_matches:
        slots.months = list(dict.fromkeys(yyyy_mm_matches))
        slots.period_type = "single" if len(slots.months) == 1 else "range"
        slots.raw_months = yyyy_mm_matches
        return slots

    # ── 3. Named months ──
    found_names = _MONTH_NAME_RE.findall(lower)
    if found_names:
        seen: set[str] = set()
        unique_names: List[str] = []
        for name in found_names:
            canonical = MONTH_NAMES.get(name.lower(), name.lower())
            if canonical not in seen:
                seen.add(canonical)
                unique_names.append(name.lower())

        resolved: List[str] = []
        for name in unique_names:
            r = resolve_month_name(name, latest_data_month)
            if r:
                resolved.append(r)

        if resolved:
            slots.months = resolved
            slots.raw_months = unique_names
            slots.period_type = "single" if len(resolved) == 1 else "range"
            return slots

    # ── 4. Relative phrases ──
    for phrase in ("right now", "currently", "this month", "current month"):
        if phrase in lower:
            r = resolve_month_name(phrase, latest_data_month)
            if r:
                slots.months = [r]
                slots.period_type = "relative"
                slots.raw_months = [phrase]
                return slots

    for phrase in ("last month", "previous month"):
        if phrase in lower:
            r = resolve_month_name(phrase, latest_data_month)
            if r:
                slots.months = [r]
                slots.period_type = "relative"
                slots.raw_months = [phrase]
                return slots

    # ── 5. No month detected → default to latest data month ──
    if latest_data_month:
        slots.months = [latest_data_month]
        slots.period_type = "relative"

    return slots


# ── Intent classification ───────────────────────────────────────────────────

def classify_intent(text: str, slots: ExtractedSlots) -> IntentResult:
    """Rule-based intent classification.

    Checks patterns in order of specificity (most specific first).
    Returns ``Intent.UNKNOWN`` with ``confidence=0`` when no pattern matches,
    allowing the caller to fall through to the LLM.
    """
    lower = text.lower()

    # Stock comparisons must not be mistaken for comparisons of spending months.
    investment_intent = classify_investment_intent(text)
    if investment_intent is not None:
        return IntentResult(intent=investment_intent, confidence=0.92, slots=slots)

    # ── 1. Compare months ──
    has_compare_kw = any(p.search(lower) for p in _COMPARE_PATTERNS)
    if has_compare_kw:
        # If we have a compare keyword but only one month, try to infer a pair
        if len(slots.months) == 1:
            prev = _prev_month(slots.months[0])
            slots.months = [prev, slots.months[0]]
            slots.period_type = "range"
        return IntentResult(intent=Intent.COMPARE_MONTHS, confidence=0.92, slots=slots)

    # ── 2. Average spend ──
    if any(p.search(lower) for p in _AVERAGE_PATTERNS):
        return IntentResult(intent=Intent.AVERAGE_SPEND, confidence=0.90, slots=slots)

    # ── 3. Category transactions ──
    if any(p.search(lower) for p in _CATEGORY_TXN_PATTERNS):
        return IntentResult(intent=Intent.CATEGORY_TRANSACTIONS, confidence=0.88, slots=slots)

    # ── 4. Overspending check ──
    if any(p.search(lower) for p in _OVERSPENDING_PATTERNS):
        return IntentResult(intent=Intent.OVERSPENDING_CHECK, confidence=0.92, slots=slots)

    # ── 5. Spending analysis (general) ──
    if any(p.search(lower) for p in _SPENDING_ANALYSIS_PATTERNS):
        return IntentResult(intent=Intent.SPENDING_ANALYSIS, confidence=0.88, slots=slots)

    # ── 6. Loan affordability ──
    if any(p.search(lower) for p in _LOAN_PATTERNS):
        # Loans still go through the LLM tool-calling loop (complex params)
        return IntentResult(intent=Intent.LOAN_AFFORDABILITY, confidence=0.70, slots=slots)

    # ── Unknown ──
    return IntentResult(intent=Intent.UNKNOWN, confidence=0.0, slots=slots)


# ── Suggestion chip generator ────────────────────────────────────────────────

def format_month_name(yyyy_mm: str) -> str:
    """Return friendly month name like 'June' for '2026-06'."""
    _names = {
        "01": "January", "02": "February", "03": "March", "04": "April",
        "05": "May", "06": "June", "07": "July", "08": "August",
        "09": "September", "10": "October", "11": "November", "12": "December",
    }
    parts = yyyy_mm.split("-")
    if len(parts) == 2 and parts[1] in _names:
        return _names[parts[1]]
    return yyyy_mm


def generate_suggestion_chips(
    intent: Intent,
    slots: ExtractedSlots,
    available_months: Optional[List[str]] = None,
    top_category: Optional[str] = None,
) -> List[str]:
    """Generate capability-aligned, data-grounded suggestion chips.

    Every generated chip maps to an implemented intent and uses real months
    present in the user's data.
    """
    avail = list(available_months or [])
    latest_m = avail[-1] if avail else (slots.months[-1] if slots.months else None)
    prev_m = avail[-2] if len(avail) >= 2 else (_prev_month(latest_m) if latest_m else None)

    target_m = slots.months[-1] if slots.months else latest_m
    target_name = format_month_name(target_m) if target_m else "recent"
    prev_name = format_month_name(prev_m) if prev_m else None
    latest_name = format_month_name(latest_m) if latest_m else "current"

    chips: List[str] = []

    if intent in (Intent.OVERSPENDING_CHECK, Intent.SPENDING_ANALYSIS):
        chips.append(f"Show me the transactions behind my top spending category in {target_name}")
        if prev_name and target_name != prev_name:
            chips.append(f"How does {target_name} compare to {prev_name}?")
        chips.append("What's my average monthly spend across recent months?")

    elif intent == Intent.COMPARE_MONTHS:
        chips.append("What's my average monthly spend across recent months?")
        chips.append(f"Show me the transactions behind my top spending category in {target_name}")
        chips.append("Am I overspending in any category right now?")

    elif intent == Intent.AVERAGE_SPEND:
        chips.append("Am I overspending in any category right now?")
        if prev_name:
            chips.append(f"How does {latest_name} compare to {prev_name}?")
        chips.append(f"Show me the transactions behind my top spending category in {latest_name}")

    elif intent == Intent.CATEGORY_TRANSACTIONS:
        if prev_name and target_name != prev_name:
            chips.append(f"How does {target_name} compare to {prev_name}?")
        chips.append("Am I overspending in any category right now?")
        chips.append("What's my average monthly spend across recent months?")

    elif intent == Intent.LOAN_AFFORDABILITY:
        chips.append("Which banks offer personal loans?")
        chips.append("What's my maximum safe loan amount?")
        chips.append("Am I overspending in any category right now?")

    elif intent == Intent.INVESTMENT_RECOMMENDATIONS:
        chips.append("Show technology stocks suited to my risk profile")
        chips.append("How should I allocate my investable surplus?")
        chips.append("Show large-cap investment recommendations")

    else:
        chips.append("Am I overspending in any category right now?")
        chips.append(f"Show me the transactions behind my top spending category in {target_name}")
        chips.append(f"Analyze my spending pattern in {target_name}")

    # Return at most 3 distinct chips
    seen = set()
    result = []
    for c in chips:
        if c not in seen:
            seen.add(c)
            result.append(c)
        if len(result) >= 3:
            break
    return result

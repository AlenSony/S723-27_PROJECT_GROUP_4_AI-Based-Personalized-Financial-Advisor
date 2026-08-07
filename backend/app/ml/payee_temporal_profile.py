"""
Payee Temporal Profile — Stage 2 pattern analysis for P2P transactions.

Builds a statistical profile of a payee's transaction history (frequency,
day-of-week/month clustering, amount consistency, interval regularity) and
optionally applies deterministic heuristic rules to classify the payee
*before* falling back to the LLM.

This module is the data-producing counterpart to the LLM fallback prompt's
``build_temporal_pattern_block()`` consumer in ``llm_fallback.py``.

Limitation — Time-of-day data
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Indian bank statement PDFs contain only transaction *dates* (YYYY-MM-DD),
not timestamps.  The parser's ``parse_date()`` in ``amount_normalizer.py``
outputs date-only strings, and the ``financial_data.csv`` schema has no
time column.  As a result:

- ``PayeeProfile.time_of_day_buckets`` is always ``None`` with a reason.
- The "Food & Delivery" daily meal-time heuristic in
  ``match_deterministic_pattern()`` is explicitly **skipped** (returns
  ``None`` for that rule) rather than fabricating synthetic times.
- Time-of-day bucket constants are defined for future use if a timestamp
  source is added (e.g. UPI settlement timestamps from an API).
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import mean, median, pstdev
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Named constants — time-of-day buckets (for future use)
# ---------------------------------------------------------------------------
# Defined here so they're discoverable and ready when a timestamp source is
# added.  Currently unused because bank statement data has no time component.

MORNING_HOURS = (5, 11)      # 05:00–10:59
AFTERNOON_HOURS = (11, 16)   # 11:00–15:59
EVENING_HOURS = (16, 20)     # 16:00–19:59
NIGHT_HOURS = (20, 5)        # 20:00–04:59 (wraps midnight)

# ---------------------------------------------------------------------------
# Named constants — interval classification thresholds (days)
# ---------------------------------------------------------------------------
# Median inter-transaction interval in days → pattern label.
# These are checked in order: daily < weekly < monthly; anything above
# MONTHLY_MAX is "irregular".

DAILY_MAX_MEDIAN_DAYS = 2     # median gap ≤ 2 days → "daily"
WEEKLY_MAX_MEDIAN_DAYS = 10   # median gap ≤ 10 days → "weekly"
MONTHLY_MAX_MEDIAN_DAYS = 45  # median gap ≤ 45 days → "monthly"

# ---------------------------------------------------------------------------
# Named constants — amount variance thresholds
# ---------------------------------------------------------------------------
# Reuses recurring.py's default tolerance (0.15 = ±15% relative spread) for
# the "low" boundary.  "medium" is a new tier for amounts that vary somewhat
# but not wildly.

AMOUNT_TOLERANCE_LOW = 0.15    # pstdev/mean ≤ 0.15 → "low"
AMOUNT_TOLERANCE_MEDIUM = 0.35 # pstdev/mean ≤ 0.35 → "medium"
# Anything above AMOUNT_TOLERANCE_MEDIUM → "high"

# ---------------------------------------------------------------------------
# Named constants — deterministic pattern matching
# ---------------------------------------------------------------------------

# Day-of-month clustering: if the standard deviation of transaction days
# is ≤ this value, the payee pays around the same day each month.
DAY_OF_MONTH_CLUSTER_STDDEV = 3

# Dominant weekday concentration: the most frequent weekday must account
# for at least this fraction of transactions.
WEEKDAY_DOMINANCE_THRESHOLD = 0.70

# Dominant time-of-day bucket concentration (for future Food & Delivery rule).
TIME_BUCKET_DOMINANCE_THRESHOLD = 0.70

# "Large" amount threshold for Rent heuristic.  This is inherently subjective
# and depends on the user's income/geography.  Flagged here as a TUNABLE
# PARAMETER — a future improvement could derive this from the user's median
# transaction size or allow per-user configuration.
LARGE_AMOUNT_THRESHOLD_INR = 5000.0

# Reason string when time-of-day data is unavailable.
_TIME_UNAVAILABLE_REASON = (
    "No timestamp available in bank statement data (date-only format YYYY-MM-DD)"
)


# ---------------------------------------------------------------------------
# Data structure
# ---------------------------------------------------------------------------

@dataclass
class PayeeProfile:
    """Statistical profile of a single payee's transaction history."""

    occurrence_count: int
    date_span_weeks: int
    first_date: str                                  # ISO YYYY-MM-DD
    last_date: str                                   # ISO YYYY-MM-DD

    # Time-of-day (None when timestamp unavailable)
    time_of_day_buckets: Optional[dict[str, int]]    # e.g. {"morning": 3, ...}
    time_of_day_unavailable_reason: Optional[str]
    dominant_bucket: Optional[str]
    dominant_bucket_pct: Optional[float]

    # Day distributions
    day_of_week_distribution: dict[str, int]          # e.g. {"Monday": 4, ...}
    day_of_month_distribution: dict[int, int]         # e.g. {1: 3, 15: 2, ...}

    # Interval / frequency
    interval_pattern: str   # "daily" | "weekly" | "monthly" | "irregular"

    # Amount
    amount_variance_label: str   # "low" | "medium" | "high"
    average_amount: float


# ---------------------------------------------------------------------------
# Profile builder
# ---------------------------------------------------------------------------

def build_payee_profile(
    transactions: list[dict],
    payee_id: str,
    min_occurrences: int = 5,
    min_week_span: int = 2,
) -> Optional[PayeeProfile]:
    """Build a temporal profile for a payee from their transaction history.

    Parameters
    ----------
    transactions
        All transactions (caller may pass the full list — filtering by
        *payee_id* happens inside this function, consistent with how
        ``run_categorization.py`` iterates row-by-row).
    payee_id
        Stable identifier for the payee (UPI VPA, account fragment, etc.).
    min_occurrences
        Minimum number of transactions required to build a profile.
    min_week_span
        Minimum date span in weeks.

    Returns
    -------
    PayeeProfile or None
        ``None`` if the payee has fewer than *min_occurrences* transactions or
        the date span is less than *min_week_span* weeks — the caller should
        fall through to the existing "insufficient data" path in
        ``llm_fallback.py``.
    """
    if not payee_id or not payee_id.strip():
        return None

    # Filter transactions for this payee
    payee_txns = []
    for t in transactions:
        t_payee = str(t.get("payee_id", "") or "").strip()
        if t_payee and t_payee == payee_id.strip():
            try:
                d = _parse_date(t.get("transaction_date", ""))
                if d is None:
                    continue
                amount = float(t.get("debit_amount", 0) or 0)
                if amount <= 0:
                    amount = float(t.get("credit_amount", 0) or 0)
                if amount <= 0:
                    # If both are 0 we still count the occurrence but amount
                    # stats will be skewed — acceptable edge case.
                    amount = 0.0
                payee_txns.append({"date": d, "amount": amount})
            except (ValueError, TypeError):
                continue

    # Gate: minimum occurrence count
    if len(payee_txns) < min_occurrences:
        return None

    # Sort by date
    payee_txns.sort(key=lambda t: t["date"])

    first = payee_txns[0]["date"]
    last = payee_txns[-1]["date"]
    span_days = (last - first).days
    span_weeks = span_days / 7.0

    # Gate: minimum week span
    if span_weeks < min_week_span:
        return None

    # -- Interval pattern -----------------------------------------------------
    intervals = []
    for i in range(1, len(payee_txns)):
        gap = (payee_txns[i]["date"] - payee_txns[i - 1]["date"]).days
        intervals.append(gap)

    if intervals:
        med_interval = median(intervals)
    else:
        med_interval = 0

    if med_interval <= DAILY_MAX_MEDIAN_DAYS:
        interval_pattern = "daily"
    elif med_interval <= WEEKLY_MAX_MEDIAN_DAYS:
        interval_pattern = "weekly"
    elif med_interval <= MONTHLY_MAX_MEDIAN_DAYS:
        interval_pattern = "monthly"
    else:
        interval_pattern = "irregular"

    # -- Amount variance ------------------------------------------------------
    amounts = [t["amount"] for t in payee_txns]
    avg_amount = mean(amounts)
    if avg_amount > 0:
        relative_spread = pstdev(amounts) / avg_amount
    else:
        relative_spread = 0.0

    if relative_spread <= AMOUNT_TOLERANCE_LOW:
        variance_label = "low"
    elif relative_spread <= AMOUNT_TOLERANCE_MEDIUM:
        variance_label = "medium"
    else:
        variance_label = "high"

    # -- Day-of-week distribution ---------------------------------------------
    dow_counter: Counter[str] = Counter()
    for t in payee_txns:
        dow_counter[t["date"].strftime("%A")] += 1  # e.g. "Monday"

    # -- Day-of-month distribution --------------------------------------------
    dom_counter: Counter[int] = Counter()
    for t in payee_txns:
        dom_counter[t["date"].day] += 1

    return PayeeProfile(
        occurrence_count=len(payee_txns),
        date_span_weeks=int(span_weeks),
        first_date=first.isoformat(),
        last_date=last.isoformat(),
        time_of_day_buckets=None,
        time_of_day_unavailable_reason=_TIME_UNAVAILABLE_REASON,
        dominant_bucket=None,
        dominant_bucket_pct=None,
        day_of_week_distribution=dict(dow_counter),
        day_of_month_distribution=dict(dom_counter),
        interval_pattern=interval_pattern,
        amount_variance_label=variance_label,
        average_amount=round(avg_amount, 2),
    )


# ---------------------------------------------------------------------------
# Summary string builder
# ---------------------------------------------------------------------------

def build_pattern_summary_string(profile: PayeeProfile) -> str:
    """Format a *PayeeProfile* into the plain-language string expected by
    ``build_temporal_pattern_block()`` in ``llm_fallback.py``.

    The output is a structured, human-readable summary (under ~120 words) that
    the LLM can reason about — not a raw JSON dump.
    """
    # Time-of-day line
    if profile.time_of_day_buckets and profile.dominant_bucket is not None:
        dominant_pct = profile.dominant_bucket_pct or 0.0
        bucket_parts = [
            f"{bucket}: {count}" for bucket, count in profile.time_of_day_buckets.items()
        ]
        time_line = (
            f"Time-of-day distribution: {profile.dominant_bucket} accounts for "
            f"{dominant_pct:.0f}% of payments ({', '.join(bucket_parts)})."
        )
    else:
        time_line = (
            "Time-of-day distribution: not available (no timestamp in source data)."
        )

    # Day pattern line
    day_line = _format_day_pattern(profile)

    summary = (
        f"Payee payment history: {profile.occurrence_count} payments over "
        f"{profile.date_span_weeks} weeks "
        f"(from {profile.first_date} to {profile.last_date}).\n"
        f"{time_line}\n"
        f"Day pattern: {day_line}.\n"
        f"Amount consistency: {profile.amount_variance_label} variance, "
        f"average amount {profile.average_amount:.2f} INR."
    )
    return summary


def _format_day_pattern(profile: PayeeProfile) -> str:
    """Build a readable day-of-week / day-of-month summary string."""
    parts = []

    if profile.day_of_week_distribution:
        # Find the dominant weekday
        top_day = max(profile.day_of_week_distribution, key=profile.day_of_week_distribution.get)
        top_count = profile.day_of_week_distribution[top_day]
        total = sum(profile.day_of_week_distribution.values())
        pct = (top_count / total * 100) if total > 0 else 0
        parts.append(f"most frequent weekday is {top_day} ({pct:.0f}%)")

    if profile.day_of_month_distribution:
        days = list(profile.day_of_month_distribution.keys())
        if len(days) >= 2:
            avg_day = mean(days)
            day_std = pstdev(days)
            if day_std <= DAY_OF_MONTH_CLUSTER_STDDEV:
                parts.append(f"clustered around day {int(avg_day)} of month (±{int(day_std)} days)")
            else:
                parts.append(f"spread across days {min(days)}–{max(days)} of month")
        elif len(days) == 1:
            parts.append(f"always on day {days[0]} of month")

    if profile.interval_pattern:
        parts.append(f"interval pattern: {profile.interval_pattern}")

    return ", ".join(parts) if parts else "no clear pattern detected"


# ---------------------------------------------------------------------------
# Deterministic pattern matching (Stage 2)
# ---------------------------------------------------------------------------

# Pattern rules are checked in order — specific/high-confidence first.
# This mirrors the RULES list convention in app/ml/rules.py.
#
# Future extension: a "Domestic Help" pattern (daily/weekly consistent small
# payments) could be added here once that category is defined in the rules
# category list.  Currently omitted because introducing an unlisted category
# would violate the single-source-of-truth category constraint.

def match_deterministic_pattern(profile: PayeeProfile) -> Optional[dict]:
    """Attempt to classify a payee using deterministic pattern heuristics.

    Returns
    -------
    dict or None
        ``{"category": str, "confidence": float, "reasoning": str}`` if the
        profile confidently matches a known pattern shape.  ``None`` if the
        pattern is ambiguous — the caller should proceed to the LLM fallback
        with this profile's summary as context.

    All confidence values are ``< 1.0`` because these are statistical
    inferences about informal arrangements, not verified facts.
    """

    # -- Rule 1: Food & Delivery (daily meal-time) ----------------------------
    # Requires: daily interval, dominant time-of-day bucket ≥ 70%,
    # low amount variance, AND time-of-day data actually available.
    if (
        profile.interval_pattern == "daily"
        and profile.amount_variance_label == "low"
        and profile.time_of_day_buckets is not None
        and profile.dominant_bucket_pct is not None
        and profile.dominant_bucket_pct >= TIME_BUCKET_DOMINANCE_THRESHOLD * 100
    ):
        return {
            "category": "Food & Delivery",
            "confidence": 0.75,
            "reasoning": (
                f"Daily payments with {profile.dominant_bucket_pct:.0f}% "
                f"concentration in {profile.dominant_bucket} time window and "
                f"low amount variance (avg ₹{profile.average_amount:.0f}) — "
                f"likely an informal food/tiffin arrangement."
            ),
        }

    # If daily + low variance but no time data → explicitly skip and log
    if (
        profile.interval_pattern == "daily"
        and profile.amount_variance_label == "low"
        and profile.time_of_day_buckets is None
    ):
        logger.debug(
            "Skipping Food & Delivery heuristic for payee: daily + low "
            "variance pattern detected but time-of-day data is unavailable "
            "(%s). Deferring to LLM.",
            profile.time_of_day_unavailable_reason,
        )

    # -- Rule 2: Rent (monthly, fixed amount, large) --------------------------
    # Requires: monthly interval, day-of-month clustering (std ≤ 3),
    # low amount variance, average amount ≥ LARGE_AMOUNT_THRESHOLD_INR.
    if (
        profile.interval_pattern == "monthly"
        and profile.amount_variance_label == "low"
        and profile.average_amount >= LARGE_AMOUNT_THRESHOLD_INR
    ):
        # Check day-of-month clustering
        days = list(profile.day_of_month_distribution.keys())
        if len(days) >= 2:
            day_std = pstdev(days)
            clustered = day_std <= DAY_OF_MONTH_CLUSTER_STDDEV
        elif len(days) == 1:
            clustered = True
        else:
            clustered = False

        if clustered:
            return {
                "category": "Rent",
                "confidence": 0.60,
                "reasoning": (
                    f"Monthly payments with low amount variance "
                    f"(avg ₹{profile.average_amount:.0f}), consistent "
                    f"day-of-month pattern — likely rent or a recurring "
                    f"household obligation."
                ),
            }

    # -- Rule 3: Education (weekly, same weekday, low variance) ---------------
    # Requires: weekly interval, dominant weekday ≥ 70%, low amount variance.
    # Note: the time-of-day "evening" check is skipped because no timestamp
    # data is available — this lowers confidence slightly compared to the
    # full check described in the plan.
    if (
        profile.interval_pattern == "weekly"
        and profile.amount_variance_label == "low"
    ):
        total_txns = sum(profile.day_of_week_distribution.values())
        if total_txns > 0:
            top_day = max(
                profile.day_of_week_distribution,
                key=profile.day_of_week_distribution.get,
            )
            top_pct = profile.day_of_week_distribution[top_day] / total_txns
            if top_pct >= WEEKDAY_DOMINANCE_THRESHOLD:
                return {
                    "category": "Education",
                    "confidence": 0.55,
                    "reasoning": (
                        f"Weekly payments on {top_day} ({top_pct * 100:.0f}% "
                        f"concentration) with low amount variance "
                        f"(avg ₹{profile.average_amount:.0f}) — likely "
                        f"tuition/coaching fees. Note: evening time-of-day "
                        f"check skipped (no timestamp data available)."
                    ),
                }

    # -- No match: ambiguous — defer to LLM -----------------------------------
    return None


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _parse_date(raw: str | None) -> Optional[date]:
    """Parse an ISO date string (YYYY-MM-DD) into a date object."""
    if not raw or not str(raw).strip():
        return None
    try:
        parts = str(raw).strip().split("-")
        if len(parts) == 3:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except (ValueError, IndexError):
        pass
    return None

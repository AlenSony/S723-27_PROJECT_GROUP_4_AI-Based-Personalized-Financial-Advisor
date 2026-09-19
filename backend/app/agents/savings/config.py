"""
Centralized configuration for the Savings Recommender.

All tunable thresholds, weights, and assumed rates live here so nothing
is hardcoded inline in detector or ranker logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SubscriptionConfig:
    """Thresholds for the subscription / recurring-charge detector."""

    min_occurrences: int = 3
    """Minimum number of transactions to qualify as recurring."""

    amount_variance_pct: float = 0.05
    """Maximum allowed relative std-dev / mean for "near-constant" amounts."""

    interval_tolerance_days: int = 5
    """Allowed deviation from the canonical interval (7, 30, 365 days)."""

    canonical_intervals_days: list[int] = field(
        default_factory=lambda: [7, 30, 365],
    )
    """Reference intervals for weekly / monthly / annual subscriptions."""

    service_groups: dict[str, list[str]] = field(
        default_factory=lambda: {
            "video_streaming": [
                "netflix", "hotstar", "prime video", "sonyliv", "zee5",
                "jiocinema",
            ],
            "music": [
                "spotify", "gaana", "wynk", "jiosaavn", "youtube premium",
            ],
            "cloud_storage": [
                "google one", "icloud", "onedrive",
            ],
        },
    )
    """Groups of overlapping services.  If a user has ≥2 active subs in
    the same group, a secondary "overlap" opportunity is flagged."""


@dataclass
class OverspendConfig:
    """Thresholds for the category-overspend detector."""

    overspend_ratio: float = 1.25
    """Flag when current-month spend ≥ this multiple of trailing avg."""

    trailing_months: int = 3
    """Number of trailing months for the user's own average."""

    needs_ratio: float = 0.50
    """50/30/20 split — needs portion."""

    wants_ratio: float = 0.30
    """50/30/20 split — wants portion."""

    savings_ratio: float = 0.20
    """50/30/20 split — savings portion."""

    max_saving_cap_ratio: float = 0.50
    """Cap monthly_saving at this fraction of the excess (prevents absurd
    numbers when the baseline is near-zero)."""


@dataclass
class LeakageConfig:
    """Thresholds for the discretionary-leakage detector."""

    target_categories: list[str] = field(
        default_factory=lambda: [
            "Food & Delivery",
            "Transport",
            "Shopping",
        ],
    )
    """Categories considered discretionary-leakage candidates."""

    reduction_pct: float = 0.20
    """Realistic reduction percentage (20 %, not total elimination)."""

    min_transactions: int = 5
    """Minimum number of transactions in a category to flag leakage."""

    min_monthly_spend: float = 500.0
    """Ignore categories where the monthly spend is below this (INR)."""


@dataclass
class FeesConfig:
    """Thresholds for the fees-and-interest detector."""

    fee_categories: list[str] = field(
        default_factory=lambda: ["Bank Charges & Fees"],
    )
    """Categories that map to bank fees."""

    description_patterns: list[str] = field(
        default_factory=lambda: [
            r"\b(late\s*fee|penalty|penal\s*charge|min\s*bal|minimum\s*balance)",
            r"\b(atm\s*chg|atm\s*charge|atm\s*fee)",
            r"\b(annual\s*fee|amc\s*chg|sms\s*chg|chq\s*bounce)",
            r"\b(finance\s*charge|interest\s*charg|int\.?\s*chg|revolving)",
            r"\b(gst\s*on\s*chg)",
        ],
    )
    """Regex patterns (case-insensitive) for fee-type descriptions."""


@dataclass
class IdleCashConfig:
    """Thresholds for the idle-cash detector."""

    balance_multiple: float = 3.0
    """Flag if estimated avg balance exceeds this × avg monthly expenses."""

    assumed_fd_rate_annual_pct: float = 7.0
    """Assumed annual FD / liquid-fund rate for gain estimation.
    Clearly labelled as illustrative, not a recommendation."""

    rate_label: str = "illustrative FD/liquid-fund rate"
    """Display label for the assumed rate."""


@dataclass
class RepeatAnomalyConfig:
    """Thresholds for the repeat-anomaly detector."""

    min_months_flagged: int = 2
    """Minimum number of distinct months a category must be flagged in."""


@dataclass
class RankerConfig:
    """Weights and limits for the ranker."""

    weight_saving: float = 1.0
    """Weight for monthly_saving in the priority formula."""

    weight_confidence: float = 1.0
    """Weight for confidence in the priority formula."""

    weight_ease: float = 1.0
    """Weight for ease in the priority formula."""

    top_n: int = 5
    """Maximum number of opportunities to return."""

    dismissal_down_weight: float = 0.5
    """Factor applied to a type's priority when the user has repeatedly
    dismissed items of that type."""

    dismissal_threshold: int = 3
    """Number of dismissals of the same *type* before down-weighting kicks in."""


@dataclass
class SavingsConfig:
    """Top-level config aggregating all sub-configs."""

    subscriptions: SubscriptionConfig = field(default_factory=SubscriptionConfig)
    overspend: OverspendConfig = field(default_factory=OverspendConfig)
    leakage: LeakageConfig = field(default_factory=LeakageConfig)
    fees: FeesConfig = field(default_factory=FeesConfig)
    idle_cash: IdleCashConfig = field(default_factory=IdleCashConfig)
    repeat_anomaly: RepeatAnomalyConfig = field(default_factory=RepeatAnomalyConfig)
    ranker: RankerConfig = field(default_factory=RankerConfig)


DEFAULT_CONFIG = SavingsConfig()

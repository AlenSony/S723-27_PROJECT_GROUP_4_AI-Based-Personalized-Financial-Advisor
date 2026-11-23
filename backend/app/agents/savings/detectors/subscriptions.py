"""
Subscription / Recurring-Charge Detector.

Groups transactions by payee_id (fallback: normalized_text), identifies
near-constant amounts at regular intervals (weekly / monthly / annual),
and flags overlapping services in the same group.

Pure function — no DB or LLM calls.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, pstdev
from typing import Any

from app.agents.savings.config import SavingsConfig, DEFAULT_CONFIG
from app.agents.savings.models import Opportunity

logger = logging.getLogger(__name__)


def _group_key(txn: dict[str, Any]) -> str:
    """Return the best grouping key for a transaction."""
    payee = str(txn.get("payee_id", "") or "").strip()
    if payee:
        return payee
    return str(txn.get("normalized_text", "") or "").strip()


def _parse_date(date_str: str) -> date | None:
    """Parse a YYYY-MM-DD string to a date object, returning None on failure."""
    try:
        return date.fromisoformat(date_str)
    except (ValueError, TypeError):
        return None


def _median_interval(dates: list[date]) -> float | None:
    """Return the median gap in days between consecutive sorted dates."""
    if len(dates) < 2:
        return None
    sorted_dates = sorted(dates)
    gaps = [(sorted_dates[i + 1] - sorted_dates[i]).days
            for i in range(len(sorted_dates) - 1)]
    gaps.sort()
    mid = len(gaps) // 2
    if len(gaps) % 2 == 0:
        return (gaps[mid - 1] + gaps[mid]) / 2
    return float(gaps[mid])


def _best_canonical_interval(
    median_gap: float,
    canonical: list[int],
    tolerance: int,
) -> int | None:
    """Return the canonical interval closest to *median_gap*, or None."""
    for ci in canonical:
        if abs(median_gap - ci) <= tolerance:
            return ci
    return None


def _normalize_to_monthly(amount: float, interval_days: int) -> float:
    """Convert a per-interval cost to a monthly equivalent."""
    if interval_days <= 0:
        return 0.0
    return round(amount * (30.0 / interval_days), 2)


def _find_overlapping_services(
    active_subs: dict[str, dict[str, Any]],
    service_groups: dict[str, list[str]],
) -> list[tuple[str, list[str]]]:
    """Return (group_name, [keys]) for groups with ≥2 active subscriptions."""
    overlaps: list[tuple[str, list[str]]] = []
    for group_name, keywords in service_groups.items():
        matching_keys: list[str] = []
        for key, info in active_subs.items():
            norm = info.get("display_name", key).lower()
            if any(kw in norm for kw in keywords):
                matching_keys.append(key)
        if len(matching_keys) >= 2:
            overlaps.append((group_name, matching_keys))
    return overlaps


def detect_subscriptions(
    transactions: list[dict[str, Any]],
    config: SavingsConfig | None = None,
) -> list[Opportunity]:
    """Detect recurring charges and overlapping service subscriptions.

    Parameters
    ----------
    transactions
        Categorized, enriched transaction dicts.  Only expenses
        (``is_expense=True``) are considered.
    config
        Tunable thresholds; defaults to ``DEFAULT_CONFIG``.

    Returns
    -------
    list[Opportunity]
        One opportunity per detected subscription.  Overlapping-service
        opportunities are appended as separate items.
    """
    if config is None:
        config = DEFAULT_CONFIG
    cfg = config.subscriptions

    if not transactions:
        return []

    # ── 1. Filter to expenses only ────────────────────────────────────────
    expenses = [t for t in transactions if t.get("is_expense", True)]
    if not expenses:
        return []

    # ── 2. Group by payee_id / normalized_text ────────────────────────────
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for txn in expenses:
        key = _group_key(txn)
        if not key:
            continue
        groups[key].append(txn)

    opportunities: list[Opportunity] = []
    active_subs: dict[str, dict[str, Any]] = {}  # for overlap detection

    for key, txns in groups.items():
        if len(txns) < cfg.min_occurrences:
            continue

        amounts = [abs(float(t.get("amount", 0.0))) for t in txns]
        avg_amount = mean(amounts)
        if avg_amount == 0:
            continue

        # ── Amount consistency check ──────────────────────────────────────
        rel_spread = pstdev(amounts) / avg_amount if avg_amount > 0 else 0
        if rel_spread > cfg.amount_variance_pct:
            continue

        # ── Interval regularity check ─────────────────────────────────────
        dates = [_parse_date(str(t.get("date", ""))) for t in txns]
        valid_dates = [d for d in dates if d is not None]
        if len(valid_dates) < cfg.min_occurrences:
            continue

        med_gap = _median_interval(valid_dates)
        if med_gap is None:
            continue

        matched_interval = _best_canonical_interval(
            med_gap, cfg.canonical_intervals_days, cfg.interval_tolerance_days,
        )
        if matched_interval is None:
            continue

        monthly_cost = _normalize_to_monthly(avg_amount, matched_interval)

        # Build a human-readable display name from the first description
        display_name = str(txns[0].get("description", key))[:60]
        evidence_ids = [
            str(t.get("transaction_id", "")) for t in txns
            if t.get("transaction_id")
        ]
        category = str(txns[0].get("category", "Subscriptions"))

        interval_label = {7: "weekly", 30: "monthly", 365: "annual"}.get(
            matched_interval, f"every {matched_interval}d",
        )

        opp = Opportunity(
            type="subscription",
            category=category,
            title=f"Recurring charge: {display_name}",
            monthly_saving=monthly_cost,
            confidence=0.85,
            ease=0.7,
            evidence=evidence_ids,
            action=f"Cancel or downgrade {display_name}",
            meta={
                "payee_key": key,
                "avg_amount": round(avg_amount, 2),
                "interval_days": matched_interval,
                "interval_label": interval_label,
                "occurrences": len(txns),
                "display_name": display_name,
            },
        )
        opportunities.append(opp)
        active_subs[key] = {
            "display_name": display_name,
            "monthly_cost": monthly_cost,
        }

    # ── 3. Overlapping-service detection ──────────────────────────────────
    overlaps = _find_overlapping_services(active_subs, cfg.service_groups)
    for group_name, keys in overlaps:
        names = [active_subs[k]["display_name"] for k in keys]
        costs = [active_subs[k]["monthly_cost"] for k in keys]
        min_cost = min(costs)
        # Saving = cheapest sub (user keeps one, cancels the cheapest
        # duplicate; conservative estimate).
        opp = Opportunity(
            type="subscription",
            category="Subscriptions",
            title=f"Overlapping {group_name.replace('_', ' ')} subscriptions",
            monthly_saving=min_cost,
            confidence=0.75,
            ease=0.6,
            evidence=[],  # no single txn — it's a cross-sub insight
            action=f"You have {len(names)} {group_name.replace('_', ' ')} subs ({', '.join(names)}). Consider keeping one.",
            meta={
                "group": group_name,
                "services": names,
                "individual_costs": costs,
            },
        )
        opportunities.append(opp)

    return opportunities

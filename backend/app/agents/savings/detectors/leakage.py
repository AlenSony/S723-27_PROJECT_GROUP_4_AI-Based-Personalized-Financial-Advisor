"""
Discretionary Leakage Detector.

Targets high-frequency, low-ticket discretionary categories (food delivery,
ride-hailing, impulse shopping).  Estimates saving from a realistic 20 %
reduction — not total elimination.

Pure function — no DB or LLM calls.
"""

from __future__ import annotations

from app.utils.currency import format_inr

import logging
from collections import defaultdict
from statistics import mean
from typing import Any

from app.agents.savings.config import SavingsConfig, DEFAULT_CONFIG
from app.agents.savings.models import Opportunity

logger = logging.getLogger(__name__)


def detect_leakage(
    transactions: list[dict[str, Any]],
    target_month: str,
    config: SavingsConfig | None = None,
) -> list[Opportunity]:
    """Detect discretionary leakage categories.

    Parameters
    ----------
    transactions
        All categorized transactions for the user.
    target_month
        ``"YYYY-MM"`` month to analyse.
    config
        Tunable thresholds.

    Returns
    -------
    list[Opportunity]
    """
    if config is None:
        config = DEFAULT_CONFIG
    cfg = config.leakage

    if not transactions:
        return []

    # ── 1. Filter to target-month expenses in leakage categories ──────────
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for txn in transactions:
        d = str(txn.get("date", ""))
        if len(d) < 7 or d[:7] != target_month:
            continue
        if not txn.get("is_expense", True):
            continue
        cat = txn.get("category", "")
        if cat in cfg.target_categories:
            by_category[cat].append(txn)

    opportunities: list[Opportunity] = []

    for category, txns in by_category.items():
        if len(txns) < cfg.min_transactions:
            continue

        amounts = [abs(float(t.get("amount", 0.0))) for t in txns]
        total = sum(amounts)

        if total < cfg.min_monthly_spend:
            continue

        avg_ticket = round(mean(amounts), 2) if amounts else 0
        freq = len(txns)
        estimated_saving = round(total * cfg.reduction_pct, 2)

        evidence_ids = [
            str(t.get("transaction_id", "")) for t in txns
            if t.get("transaction_id")
        ]

        opp = Opportunity(
            type="leakage",
            category=category,
            title=f"Frequent {category} spending: {freq} transactions this month",
            monthly_saving=estimated_saving,
            confidence=0.65,
            ease=0.5,
            evidence=evidence_ids,
            action=(
                f"Reducing {category} by {int(cfg.reduction_pct * 100)}% "
                f"(~{freq * cfg.reduction_pct:.0f} fewer orders) "
                f"could save {format_inr(estimated_saving, include_decimals=False)}/mo"
            ),
            meta={
                "total_spend": round(total, 2),
                "transaction_count": freq,
                "avg_ticket": avg_ticket,
                "reduction_pct": cfg.reduction_pct,
            },
        )
        opportunities.append(opp)

    return opportunities

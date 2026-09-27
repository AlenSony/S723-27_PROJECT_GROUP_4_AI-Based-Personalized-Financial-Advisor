"""
Fees and Interest Detector.

Detects bank fees, late-payment penalties, ATM charges, minimum-balance
penalties, and credit-card finance/interest charges via category and
description pattern matching.  High confidence because these are
unambiguously avoidable.

Pure function — no DB or LLM calls.
"""

from __future__ import annotations

from app.utils.currency import format_inr

import logging
import re
from collections import defaultdict
from typing import Any

from app.agents.savings.config import SavingsConfig, DEFAULT_CONFIG
from app.agents.savings.models import Opportunity

logger = logging.getLogger(__name__)


def detect_fees(
    transactions: list[dict[str, Any]],
    target_month: str,
    config: SavingsConfig | None = None,
) -> list[Opportunity]:
    """Detect avoidable fees and interest charges.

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
    cfg = config.fees

    if not transactions:
        return []

    compiled_patterns = [
        re.compile(p, re.IGNORECASE) for p in cfg.description_patterns
    ]

    # ── 1. Identify fee transactions ──────────────────────────────────────
    fee_txns: list[dict[str, Any]] = []
    for txn in transactions:
        d = str(txn.get("date", ""))
        if len(d) < 7 or d[:7] != target_month:
            continue
        if not txn.get("is_expense", True):
            continue

        cat = txn.get("category", "")
        desc = str(txn.get("description", "")).lower()
        norm = str(txn.get("normalized_text", "")).lower()

        is_fee = False
        matched_pattern = ""

        # Check by category first
        if cat in cfg.fee_categories:
            is_fee = True
            matched_pattern = f"category:{cat}"

        # Then check description patterns
        if not is_fee:
            for pat in compiled_patterns:
                if pat.search(desc) or pat.search(norm):
                    is_fee = True
                    matched_pattern = pat.pattern
                    break

        if is_fee:
            txn_copy = dict(txn)
            txn_copy["_matched_pattern"] = matched_pattern
            fee_txns.append(txn_copy)

    if not fee_txns:
        return []

    # ── 2. Group by fee type for distinct opportunities ───────────────────
    # We group loosely — all fees from the same month become one opportunity.
    total_fees = sum(abs(float(t.get("amount", 0.0))) for t in fee_txns)
    evidence_ids = [
        str(t.get("transaction_id", "")) for t in fee_txns
        if t.get("transaction_id")
    ]

    # Build a human-readable breakdown
    patterns_hit: dict[str, float] = defaultdict(float)
    for t in fee_txns:
        pat = t.get("_matched_pattern", "unknown")
        patterns_hit[pat] += abs(float(t.get("amount", 0.0)))

    opp = Opportunity(
        type="fee",
        category="Bank Charges & Fees",
        title=f"{format_inr(total_fees, include_decimals=False)} in avoidable fees this month",
        monthly_saving=round(total_fees, 2),
        confidence=0.95,
        ease=0.8,
        evidence=evidence_ids,
        action=(
            "Maintain minimum balance, avoid late payments, "
            "and use your own bank's ATMs to eliminate these charges"
        ),
        meta={
            "total_fees": round(total_fees, 2),
            "fee_count": len(fee_txns),
            "breakdown": {k: round(v, 2) for k, v in patterns_hit.items()},
        },
    )

    return [opp]

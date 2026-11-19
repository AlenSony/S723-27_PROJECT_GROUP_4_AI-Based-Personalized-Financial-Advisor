"""
MongoDB repository for user risk profiles.

Maintains:
  - ``user_risk_profiles``: The single current active profile per user (unique on user_id).
  - ``user_risk_profile_history``: Historical audit log of previous assessments for the user.
"""

from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Optional
from bson import ObjectId

from app.db.mongo import get_database
from app.ml.financial_evidence import EVIDENCE_WINDOW_MONTHS, month_index, planning_guidance
from app.ml.risk_tolerance_config import (
    OLD_QUESTIONNAIRE_VERSIONS,
    RETAINED_ATTITUDE_QUESTION_IDS,
    CANONICAL_FACTOR_KEYS,
    RISK_TOLERANCE_QUESTIONNAIRE_VERSION,
)

RISK_REASSESSMENT_INTERVAL_MONTHS = 6
"""Default interval in months before a risk profile is flagged as due for review."""

REASSESSMENT_TIMEDELTA = timedelta(days=182)
"""Approximate 6-month timedelta (26 weeks / 182 days) for next reassessment calculation."""


def _ensure_object_id(user_id: ObjectId | str) -> ObjectId:
    if isinstance(user_id, str):
        return ObjectId(user_id)
    return user_id


def normalize_legacy_profile_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Normalize legacy risk profile documents for backward compatibility.

    Maps legacy factor breakdown keys (debt_burden, emergency_fund, disposable_income)
    to canonical keys (debt_ratio, savings_buffer, expense_ratio).
    Flags needs_reassessment if Section A/B declaration is missing or legacy version.
    """
    if not doc:
        return None

    normalized = dict(doc)

    # Normalize factor breakdown keys
    breakdown = dict(normalized.get("factor_breakdown") or {})
    if "debt_burden" in breakdown and "debt_ratio" not in breakdown:
        breakdown["debt_ratio"] = breakdown["debt_burden"]
    if "emergency_fund" in breakdown and "savings_buffer" not in breakdown:
        breakdown["savings_buffer"] = breakdown["emergency_fund"]
    if "disposable_income" in breakdown and "expense_ratio" not in breakdown:
        breakdown["expense_ratio"] = breakdown["disposable_income"]
    for k in CANONICAL_FACTOR_KEYS:
        if k not in breakdown:
            breakdown[k] = "insufficient_data"
    normalized["factor_breakdown"] = breakdown

    # Normalize factor scores
    scores = dict(normalized.get("factor_scores") or {})
    for k in CANONICAL_FACTOR_KEYS:
        if k not in scores:
            scores[k] = None
    normalized["factor_scores"] = scores

    # Normalize final_risk_score and tolerance_score
    normalized.setdefault("tolerance_score", None)
    normalized.setdefault("tolerance_category", None)
    if normalized.get("final_risk_score") is None:
        normalized["final_risk_score"] = (
            normalized["tolerance_score"] if normalized["tolerance_score"] is not None
            else normalized.get("capacity_score") if normalized.get("capacity_score") is not None
            else 50.0
        )

    # Normalize llm_explanation
    if not normalized.get("llm_explanation"):
        cat = normalized.get("final_category", "Moderate")
        normalized["llm_explanation"] = (
            f"Your risk profile is classified as {cat} based on your assessed responses."
        )

    # Backward compatibility for legacy versions
    version = normalized.get("questionnaire_version", "v1")
    has_declaration = bool(normalized.get("financial_declaration"))

    complete_answers = RETAINED_ATTITUDE_QUESTION_IDS.issubset(normalized.get("tolerance_responses") or {})
    if version != RISK_TOLERANCE_QUESTIONNAIRE_VERSION or not has_declaration or not complete_answers:
        normalized["needs_reassessment"] = True
    else:
        normalized["needs_reassessment"] = False

    if "confidence" not in normalized:
        normalized["confidence"] = "low" if not has_declaration else "medium"
    if "binding_constraint" not in normalized:
        normalized["binding_constraint"] = "none"
    if "data_source" not in normalized:
        normalized["data_source"] = {}
    if "goals" not in normalized or normalized["goals"] is None:
        normalized["goals"] = []

    due = normalized.get("next_reassessment_due")
    now = datetime.now(timezone.utc)
    overdue = isinstance(due, datetime) and due.replace(tzinfo=due.tzinfo or timezone.utc) <= now
    evidence = normalized.get("evidence") or {}
    coverage = evidence.get("statement_coverage")
    if coverage is not None:
        current = now.year * 12 + now.month
        aged_out = any(
            (index := month_index(month)) is None or current - index > EVIDENCE_WINDOW_MONTHS
            for month in coverage.get("months", [])
        )
        if aged_out:
            evidence = {**evidence, "statement_coverage": {**coverage, "status": "stale"}}
            normalized["evidence"] = evidence
        if overdue or aged_out:
            normalized["confidence"] = "low"
        normalized["guidance"] = planning_guidance(
            evidence, normalized["confidence"], normalized["goals"], expired=overdue or aged_out
        )
    else:
        normalized["guidance"] = planning_guidance({}, "low", normalized["goals"], expired=overdue)
    if overdue:
        normalized["needs_reassessment"] = True
    return normalized


async def get_current_risk_profile(user_id: ObjectId | str) -> Optional[Dict[str, Any]]:
    """Fetch the active risk profile for the given user, or None if unassessed."""
    uid = _ensure_object_id(user_id)
    db = get_database()
    doc = await db.user_risk_profiles.find_one({"user_id": uid})
    return normalize_legacy_profile_doc(doc)


async def upsert_risk_profile(
    user_id: ObjectId | str,
    profile_dict: Dict[str, Any],
    is_recomputation: bool = False,
) -> Dict[str, Any]:
    """Upsert the current risk profile for a user.

    If an existing current profile is present, copies the existing document
    to ``user_risk_profile_history`` before overwriting to preserve full
    audit history.

    When is_recomputation=True (e.g. after statement upload):
      Preserves original computed_at and next_reassessment_due, setting updated_at.
    Otherwise:
      Sets computed_at to now and next_reassessment_due to +6 months.
    """
    uid = _ensure_object_id(user_id)
    db = get_database()
    now = datetime.now(tz=timezone.utc)
    next_due = now + REASSESSMENT_TIMEDELTA

    # 1. Check for existing profile to preserve history
    existing_doc = await db.user_risk_profiles.find_one({"user_id": uid})
    if existing_doc:
        history_copy = dict(existing_doc)
        history_copy.pop("_id", None)
        history_copy["archived_at"] = now
        await db.user_risk_profile_history.insert_one(history_copy)

    # 2. Prepare updated active document
    save_doc = dict(profile_dict)
    save_doc.pop("_id", None)
    save_doc["user_id"] = uid

    if is_recomputation and existing_doc:
        save_doc["computed_at"] = existing_doc.get("computed_at", now)
        save_doc["next_reassessment_due"] = existing_doc.get("next_reassessment_due", next_due)
        save_doc["updated_at"] = now
    else:
        save_doc["computed_at"] = now
        save_doc["next_reassessment_due"] = next_due
        save_doc["updated_at"] = None

    await db.user_risk_profiles.update_one(
        {"user_id": uid},
        {"$set": save_doc},
        upsert=True,
    )

    # Assessment and statement-driven capacity recomputation both change advice.
    from app.db.recommendations_repository import invalidate_cache
    await invalidate_cache(uid)

    return normalize_legacy_profile_doc(save_doc) or save_doc

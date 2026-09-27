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

RISK_REASSESSMENT_INTERVAL_MONTHS = 6
"""Default interval in months before a risk profile is flagged as due for review."""

REASSESSMENT_TIMEDELTA = timedelta(days=182)
"""Approximate 6-month timedelta (26 weeks / 182 days) for next reassessment calculation."""


def _ensure_object_id(user_id: ObjectId | str) -> ObjectId:
    if isinstance(user_id, str):
        return ObjectId(user_id)
    return user_id


async def get_current_risk_profile(user_id: ObjectId | str) -> Optional[Dict[str, Any]]:
    """Fetch the active risk profile for the given user, or None if unassessed."""
    uid = _ensure_object_id(user_id)
    db = get_database()
    doc = await db.user_risk_profiles.find_one({"user_id": uid})
    return doc


async def upsert_risk_profile(user_id: ObjectId | str, profile_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Upsert the current risk profile for a user.

    If an existing current profile is present, copies the existing document
    to ``user_risk_profile_history`` before overwriting to preserve full
    audit history. Sets ``computed_at`` to now (UTC) and ``next_reassessment_due``
    to computed_at + 6 months.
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
    save_doc["computed_at"] = now
    save_doc["next_reassessment_due"] = next_due

    await db.user_risk_profiles.update_one(
        {"user_id": uid},
        {"$set": save_doc},
        upsert=True,
    )

    return save_doc

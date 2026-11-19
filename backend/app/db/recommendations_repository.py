"""
MongoDB repository for personalized investment recommendations.

Provides optional caching of recommendation results so that repeated
requests within a short window don't re-run the full pipeline.

Collections:
  - ``user_recommendations_cache``: TTL-managed cache of most recent
    recommendation result per user.  Keyed on user_id (unique).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any, Dict, Optional

from bson import ObjectId

from app.db.mongo import get_database


CACHE_TTL_MINUTES: int = 30
"""How long a cached recommendation result remains valid.

Rationale: Market scan data is cached for 5 minutes, but the full
recommendation pipeline includes surplus and regime calculations that
are unlikely to change within 30 minutes.  This reduces DB/compute
load. Profile saves invalidate the cache; a profile fingerprint also
prevents reuse after verification flags, goals or assessment dates change."""

CACHE_TTL = timedelta(minutes=CACHE_TTL_MINUTES)


def risk_profile_cache_key(profile: Optional[Dict[str, Any]]) -> str:
    """Bind cached output to the normalized profile and recommendation policy.

    Includes time-sensitive verification flags, goals and recomputation timestamps.
    An old request finishing after an update cannot make its result valid again.
    """
    # Revision 3 regenerates entries containing the pre-gateway template fallback.
    payload = json.dumps({"policy": 3, "profile": profile}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _ensure_object_id(user_id: ObjectId | str) -> ObjectId:
    if isinstance(user_id, str):
        return ObjectId(user_id)
    return user_id


async def cache_recommendations(
    user_id: ObjectId | str,
    result_dict: Dict[str, Any],
    *,
    profile_key: Optional[str] = None,
) -> None:
    """Cache the recommendation result for a user.

    Overwrites any existing cached result for this user.
    """
    uid = _ensure_object_id(user_id)
    db = get_database()
    now = datetime.now(tz=timezone.utc)

    cache_doc = dict(result_dict)
    cache_doc.pop("_id", None)
    cache_doc["user_id"] = uid
    cache_doc["cached_at"] = now
    cache_doc["expires_at"] = now + CACHE_TTL
    cache_doc["risk_profile_key"] = profile_key

    await db.user_recommendations_cache.update_one(
        {"user_id": uid},
        {"$set": cache_doc},
        upsert=True,
    )


async def get_cached_recommendations(
    user_id: ObjectId | str,
    *,
    profile_key: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Retrieve cached recommendations if they exist and are not expired.

    Returns None if no cache entry exists, the entry has expired, or the
    supplied profile fingerprint differs (including legacy cache entries).
    """
    uid = _ensure_object_id(user_id)
    db = get_database()
    now = datetime.now(tz=timezone.utc)

    doc = await db.user_recommendations_cache.find_one({"user_id": uid})
    if not doc:
        return None
    if profile_key is not None and doc.get("risk_profile_key") != profile_key:
        return None

    expires_at = doc.get("expires_at")
    if expires_at and isinstance(expires_at, datetime):
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < now:
            return None

    return doc


async def invalidate_cache(user_id: ObjectId | str) -> None:
    """Remove cached recommendations for a user.

    Call this when user data changes (e.g., new statement upload,
    risk profile update) to ensure fresh recommendations.
    """
    uid = _ensure_object_id(user_id)
    db = get_database()
    await db.user_recommendations_cache.delete_one({"user_id": uid})

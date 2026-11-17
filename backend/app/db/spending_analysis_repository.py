"""
MongoDB repository for spending analysis results and user budget caps.

Collections:
  - ``spending_analysis``    — cached per-user, per-month analysis results
  - ``user_budget_caps``     — per-user, per-category budget caps

Follows the same pattern as ``monthly_summaries_repository.py`` and
``risk_profile_repository.py``.
"""

from datetime import date, datetime, timezone
from typing import Any, Optional

from bson import ObjectId

from app.db.mongo import get_database


# ---------------------------------------------------------------------------
# Spending analysis cache
# ---------------------------------------------------------------------------

SPENDING_CACHE_VERSION = 2


async def get_spending_analysis_revision(user_id: ObjectId | str) -> int:
    state = await get_database().spending_analysis_state.find_one({"_id": ObjectId(str(user_id))})
    return state.get("revision", 0) if state else 0


async def invalidate_spending_analysis(user_id: ObjectId | str, *, database=None) -> None:
    """Invalidate every dependent month, including historical baselines.

    Revision tags also reject computations that finish after invalidation.
    The optional database handle supports the offline identity migration.
    """
    db = database if database is not None else get_database()
    uid = ObjectId(str(user_id))
    await db.spending_analysis_state.update_one({"_id": uid}, {"$inc": {"revision": 1}}, upsert=True)
    await db.spending_analysis.delete_many({"user_id": uid})


async def _cache_filter(user_id: ObjectId | str) -> dict:
    return {"user_id": ObjectId(str(user_id)),
            "data_revision": await get_spending_analysis_revision(user_id),
            "cache_version": SPENDING_CACHE_VERSION,
            "calendar_month": date.today().strftime("%Y-%m")}

async def upsert_spending_analysis(
    user_id: ObjectId | str,
    month: str,
    payload: dict[str, Any],
    *, data_revision: int | None = None, calendar_month: str | None = None,
) -> dict[str, Any]:
    """Upsert a computed spending analysis result.

    Parameters
    ----------
    user_id
        User's ObjectId or string representation.
    month
        ``"YYYY-MM"`` month string.
    payload
        The full analysis payload (output of ``generate_summary_payload``).

    Returns
    -------
    dict
        The constructed document; obsolete snapshots are not persisted.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)
    current_revision = await get_spending_analysis_revision(user_id)
    revision = current_revision if data_revision is None else data_revision
    current_month = date.today().strftime("%Y-%m")
    analysis_month = current_month if calendar_month is None else calendar_month

    doc = {
        **payload,
        "user_id": user_id,
        "month": month,
        "computed_at": now,
        "data_revision": revision,
        "cache_version": SPENDING_CACHE_VERSION,
        "calendar_month": analysis_month,
    }

    if revision != current_revision or analysis_month != current_month:
        return doc  # Never publish a result computed from an older input revision.

    await db.spending_analysis.update_one(
        {"user_id": user_id, "month": month},
        {"$set": doc},
        upsert=True,
    )

    return doc


async def get_spending_analysis(
    user_id: ObjectId | str,
    month: str,
) -> Optional[dict[str, Any]]:
    """Fetch a cached spending analysis for a specific month.

    Returns ``None`` if no cached result exists.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    doc = await db.spending_analysis.find_one(
        {**(await _cache_filter(user_id)), "month": month},
    )

    if doc:
        doc["_id"] = str(doc["_id"])
        doc["user_id"] = str(doc["user_id"])

    return doc


async def get_spending_analysis_history(
    user_id: ObjectId | str,
    limit: int = 6,
) -> list[dict[str, Any]]:
    """Fetch the most recent N months of spending analyses for a user.

    Results are sorted descending by month (most recent first).
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    cursor = db.spending_analysis.find(
        await _cache_filter(user_id),
    ).sort("month", -1).limit(limit)

    docs = await cursor.to_list(length=limit)

    for doc in docs:
        doc["_id"] = str(doc["_id"])
        doc["user_id"] = str(doc["user_id"])

    return docs


# ---------------------------------------------------------------------------
# User budget caps
# ---------------------------------------------------------------------------

async def get_user_budget_caps(
    user_id: ObjectId | str,
) -> dict[str, float]:
    """Fetch all budget caps for a user.

    Returns
    -------
    dict
        ``{category: amount}`` mapping, empty dict if no caps set.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    cursor = db.user_budget_caps.find({"user_id": user_id})
    docs = await cursor.to_list(length=None)

    return {doc["category"]: doc["amount"] for doc in docs}


async def set_user_budget_cap(
    user_id: ObjectId | str,
    category: str,
    amount: float,
) -> dict[str, Any]:
    """Set or update a per-category budget cap for a user.

    Parameters
    ----------
    user_id
        User's ObjectId or string.
    category
        Category name (must match categorizer output, e.g. ``"Food & Delivery"``).
    amount
        Budget cap in currency units (INR).

    Returns
    -------
    dict
        The stored document.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    doc = {
        "user_id": user_id,
        "category": category,
        "amount": round(amount, 2),
        "updated_at": now,
    }

    try:
        await db.user_budget_caps.update_one(
            {"user_id": user_id, "category": category},
            {"$set": doc}, upsert=True,
        )
    finally:
        await invalidate_spending_analysis(user_id)

    return doc


async def delete_user_budget_cap(
    user_id: ObjectId | str,
    category: str,
) -> bool:
    """Delete a budget cap for a specific category.

    Returns ``True`` if a cap was deleted, ``False`` if none existed.
    """
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    try:
        result = await db.user_budget_caps.delete_one({"user_id": user_id, "category": category})
    except Exception:
        await invalidate_spending_analysis(user_id)
        raise
    if result.deleted_count:
        await invalidate_spending_analysis(user_id)

    return result.deleted_count > 0

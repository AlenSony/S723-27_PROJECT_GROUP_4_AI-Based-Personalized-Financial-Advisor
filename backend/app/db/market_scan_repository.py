"""
MongoDB repository for persisting the latest good market scan snapshot.

Survives backend restarts and allows routes to serve the last known good
snapshot with ``is_stale=True`` and a warning if a live refresh fails,
rather than returning HTTP 503 or silently switching to demo data.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, Optional

from app.db.mongo import get_database

logger = logging.getLogger(__name__)

COLLECTION_NAME = "market_scan_snapshots"
LATEST_SNAPSHOT_ID = "latest_market_scan"


async def save_scan_snapshot(scan_result: Dict[str, Any]) -> bool:
    """Persist the latest good market scan result to MongoDB."""
    if not scan_result or scan_result.get("candidates_succeeded", 0) <= 0:
        return False

    try:
        db = get_database()
        doc = dict(scan_result)
        doc["_id"] = LATEST_SNAPSHOT_ID
        doc["persisted_at"] = datetime.now(tz=timezone.utc).isoformat()
        await db[COLLECTION_NAME].replace_one(
            {"_id": LATEST_SNAPSHOT_ID},
            doc,
            upsert=True,
        )
        return True
    except Exception as e:
        logger.warning("Failed to persist market scan snapshot to MongoDB: %s", e)
        return False


async def load_latest_scan_snapshot(allow_demo: bool = False) -> Optional[Dict[str, Any]]:
    """Load the most recent persisted market scan snapshot from MongoDB.

    If ``allow_demo`` is False, a demo-mode snapshot will not be loaded when
    the server is running in live mode (and vice versa).
    """
    try:
        db = get_database()
        doc = await db[COLLECTION_NAME].find_one({"_id": LATEST_SNAPSHOT_ID})
        if not doc:
            return None
        doc.pop("_id", None)
        doc.pop("persisted_at", None)
        if bool(doc.get("is_demo_mode", False)) != bool(allow_demo):
            return None
        return doc
    except Exception as e:
        logger.warning("Failed to load market scan snapshot from MongoDB: %s", e)
        return None
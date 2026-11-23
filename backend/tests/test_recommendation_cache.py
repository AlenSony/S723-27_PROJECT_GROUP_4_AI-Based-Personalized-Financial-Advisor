"""Cache freshness across assessments, recomputations and late old requests."""
import asyncio
from bson import ObjectId

from app.db.recommendations_repository import (
    cache_recommendations, get_cached_recommendations, risk_profile_cache_key,
)
from app.db.risk_profile_repository import upsert_risk_profile


def test_profile_writes_invalidate_only_that_users_cache(mongo_db):
    async def scenario():
        uid, other = ObjectId(), ObjectId()
        for recompute in (False, True):
            await cache_recommendations(uid, {"risk_category_used": "Aggressive"})
            await cache_recommendations(other, {"risk_category_used": "Moderate"})
            await upsert_risk_profile(uid, {"final_category": "Conservative"}, is_recomputation=recompute)
            assert await get_cached_recommendations(uid) is None
            assert await get_cached_recommendations(other) is not None
    asyncio.run(scenario())


def test_old_in_flight_result_cannot_match_new_profile(mongo_db):
    async def scenario():
        uid = ObjectId()
        old_key = risk_profile_cache_key({"final_category": "Aggressive"})
        new_key = risk_profile_cache_key({"final_category": "Conservative"})
        await upsert_risk_profile(uid, {"final_category": "Conservative"})
        # An already-running request finishes after the assessment was saved.
        await cache_recommendations(uid, {"risk_category_used": "Aggressive"}, profile_key=old_key)
        assert await get_cached_recommendations(uid, profile_key=new_key) is None
        await cache_recommendations(uid, {"risk_category_used": "Conservative"}, profile_key=new_key)
        assert (await get_cached_recommendations(uid, profile_key=new_key))["risk_category_used"] == "Conservative"
    asyncio.run(scenario())


def test_legacy_cache_without_profile_fingerprint_is_not_used(mongo_db):
    async def scenario():
        uid = ObjectId()
        await cache_recommendations(uid, {"risk_category_used": "Moderate"})
        assert await get_cached_recommendations(uid, profile_key=risk_profile_cache_key(None)) is None
    asyncio.run(scenario())

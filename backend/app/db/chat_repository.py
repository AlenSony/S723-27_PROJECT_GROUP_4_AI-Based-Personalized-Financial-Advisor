"""
MongoDB Repository for Chat Conversations (`chat_conversations` collection).

Provides persistence for multi-turn chatbot conversations, message history,
and context lookup.
"""

from datetime import datetime, timezone
import uuid
from typing import Optional, Dict, Any, List
from bson import ObjectId

from app.db.mongo import get_database


async def get_or_create_conversation(
    user_id: ObjectId | str,
    conversation_id: Optional[str] = None
) -> Dict[str, Any]:
    """Retrieve an existing conversation document or create a new one."""
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    if conversation_id and conversation_id.strip():
        existing = await db.chat_conversations.find_one({
            "conversation_id": conversation_id,
            "user_id": user_id
        })
        if existing:
            return existing

    # Create new conversation
    new_id = conversation_id if (conversation_id and conversation_id.strip()) else f"conv_{uuid.uuid4().hex[:12]}"
    
    doc = {
        "conversation_id": new_id,
        "user_id": user_id,
        "messages": [
            {
                "role": "system",
                "content": (
                    "I can help explain your recommendations and retrieved loan product details. "
                    "I rely strictly on verified eligibility evidence and bank documents."
                ),
                "timestamp": now.isoformat()
            }
        ],
        "created_at": now,
        "updated_at": now
    }

    await db.chat_conversations.insert_one(doc)
    return doc


async def append_messages(
    user_id: ObjectId | str,
    conversation_id: str,
    new_messages: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Append new user/assistant messages to conversation history."""
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    result = await db.chat_conversations.find_one_and_update(
        {"conversation_id": conversation_id, "user_id": user_id},
        {
            "$push": {"messages": {"$each": new_messages}},
            "$set": {"updated_at": now}
        },
        return_document=True
    )

    if not result:
        # Fallback create if missing
        conv = await get_or_create_conversation(user_id, conversation_id)
        return await append_messages(user_id, conv["conversation_id"], new_messages)

    return result


async def get_conversation_by_id(
    user_id: ObjectId | str,
    conversation_id: str
) -> Optional[Dict[str, Any]]:
    """Fetch conversation by conversation_id for a given user."""
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    db = get_database()
    return await db.chat_conversations.find_one({
        "conversation_id": conversation_id,
        "user_id": user_id
    })

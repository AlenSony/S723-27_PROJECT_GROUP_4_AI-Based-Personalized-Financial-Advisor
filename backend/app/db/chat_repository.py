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


async def setup_chat_indexes():
    """Ensure indexes exist for chat conversations."""
    db = get_database()
    # Index: {user_id, last_message_at} for listing a user's conversations chronologically
    await db.chat_conversations.create_index(
        [("user_id", 1), ("last_message_at", -1)],
        background=True
    )


async def create_conversation(
    user_id: ObjectId | str,
    initial_messages: List[Dict[str, Any]]
) -> str:
    """Creates a new conversation document, returns its id."""
    if isinstance(user_id, str) and ObjectId.is_valid(user_id):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    # Use _id for conversation_id as requested
    conversation_id = f"conv_{uuid.uuid4().hex[:12]}"

    doc = {
        "_id": conversation_id,
        "user_id": user_id,
        "messages": initial_messages,
        "created_at": now,
        "last_message_at": now
    }

    await db.chat_conversations.insert_one(doc)
    return conversation_id


async def append_messages(
    conversation_id: str,
    user_id: ObjectId | str,
    new_messages: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Appends to the messages array and updates last_message_at."""
    if isinstance(user_id, str) and ObjectId.is_valid(user_id):
        user_id = ObjectId(user_id)

    db = get_database()
    now = datetime.now(tz=timezone.utc)

    result = await db.chat_conversations.find_one_and_update(
        {"_id": conversation_id, "user_id": user_id},
        {
            "$push": {"messages": {"$each": new_messages}},
            "$set": {"last_message_at": now}
        },
        return_document=True
    )

    return result


async def get_conversation(
    conversation_id: str,
    user_id: ObjectId | str,
    include_internal_messages: bool = False
) -> Optional[Dict[str, Any]]:
    """Returns the conversation ONLY if it belongs to the requesting user_id.

    By default, FILTER OUT "system", "tool", and intermediate assistant tool-call
    messages from the response, as they are backend-internal and must not leak into
    the displayed conversation.
    """
    if isinstance(user_id, str) and ObjectId.is_valid(user_id):
        user_id = ObjectId(user_id)

    db = get_database()
    conv = await db.chat_conversations.find_one({
        "_id": conversation_id,
        "user_id": user_id
    })

    if not conv:
        return None

    if not include_internal_messages and "messages" in conv:
        filtered_messages = []
        for m in conv["messages"]:
            role = m.get("role")
            if role == "user":
                filtered_messages.append(m)
            elif role == "assistant":
                # Filter out pure tool-call requests with empty or no content
                content = m.get("content")
                if (content and content.strip()) or m.get("structured_response"):
                    filtered_messages.append(m)
        conv["messages"] = filtered_messages

    return conv

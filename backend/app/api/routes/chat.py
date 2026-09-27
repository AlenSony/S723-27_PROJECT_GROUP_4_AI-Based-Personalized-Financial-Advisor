"""
Chat API Endpoints.

  POST /chat/messages           — Send message and receive AI reply
  GET  /chat/conversations/{id} — Retrieve past conversation history

"""

import logging
from typing import Optional, List, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Any, Dict

from app.core.security import get_current_user
from app.models.user import UserOut
from app.services.chat_service import handle_chat_message
from app.db.chat_repository import get_conversation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

MAX_MESSAGE_LENGTH = 2000

class ChatMessageContext(BaseModel):
    recommendation_id: Optional[str] = None


class ChatMessageRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    context: Optional[ChatMessageContext] = None

class KeyFigureModel(BaseModel):
    label: str
    value: str
    source_tool: str

class StructuredResponseModel(BaseModel):
    summary: str
    key_figures: List[KeyFigureModel] = Field(default_factory=list)
    suggested_actions: List[str] = Field(default_factory=list)
    follow_up_questions: List[str] = Field(default_factory=list)
    disclaimer_required: bool = True
    insufficient_data_note: Optional[str] = None
    schemes: Optional[List[Dict[str, Any]]] = None

class ChatMessageResponse(BaseModel):
    conversation_id: str
    reply: str
    tool_calls_used: Optional[List[str]] = None
    structured_response: Optional[StructuredResponseModel] = None


class ChatMessageItem(BaseModel):
    role: str
    content: str
    timestamp: Optional[str] = None # Some DB messages might not have timestamp
    structured_response: Optional[StructuredResponseModel] = None


class ConversationResponse(BaseModel):
    messages: List[ChatMessageItem]


@router.post(
    "/messages",
    response_model=ChatMessageResponse,
    summary="Send a message to the financial advisor chat"
)
async def post_chat_message(
    payload: ChatMessageRequest,
    current_user: UserOut = Depends(get_current_user)
):
    """Process user message and generate a response with tools."""
    if not payload.message or not payload.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message body cannot be empty."
        )
        
    if len(payload.message) > MAX_MESSAGE_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Message exceeds maximum length of {MAX_MESSAGE_LENGTH} characters."
        )

    context_dict = payload.context.model_dump() if payload.context else None

    # Call the chat service
    result = await handle_chat_message(
        user_id=str(current_user.id),
        message=payload.message.strip(),
        conversation_id=payload.conversation_id,
        context=context_dict
    )

    return ChatMessageResponse(
        conversation_id=result["conversation_id"],
        reply=result["reply"],
        tool_calls_used=result.get("tool_calls_used"),
        structured_response=result.get("structured_response")
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Retrieve chat conversation history by ID"
)
async def get_conversation_history(
    conversation_id: str,
    current_user: UserOut = Depends(get_current_user)
):
    """Fetch stored conversation history for the authenticated user.

    Returns 404 if the conversation ID does not exist or belong to the user.
    """
    conv = await get_conversation(conversation_id, current_user.id, include_internal_messages=False)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found."
        )

    # Format messages
    out_messages = []
    for m in conv.get("messages", []):
        ts = m.get("timestamp")
        # Ensure timestamp is ISO formatted string if it's a datetime
        if ts and hasattr(ts, "isoformat"):
            ts = ts.isoformat()
            
        out_messages.append(ChatMessageItem(
            role=m.get("role", "user"),
            content=m.get("content", ""),
            timestamp=ts,
            structured_response=m.get("structured_response")
        ))

    return ConversationResponse(
        messages=out_messages
    )

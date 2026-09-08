"""
RAG Chatbot API Endpoints.

  POST /chat/messages          — Send message and receive RAG explanation reply
  GET  /chat/conversations/{id} — Retrieve past conversation history
"""

from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.security import get_current_user
from app.models.user import UserOut
from app.agents.loan_recommendation_agent import LoanRecommendationAgent
from app.db.chat_repository import get_conversation_by_id

router = APIRouter(prefix="/chat", tags=["chat"])
agent = LoanRecommendationAgent()


class ChatMessageContext(BaseModel):
    recommendation_id: Optional[str] = None


class ChatMessageRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    context: Optional[ChatMessageContext] = None


class ChatMessageResponse(BaseModel):
    conversation_id: str
    reply: str
    recommendation_id: Optional[str] = None
    retrieved_sources: List[Dict[str, Any]] = []


class ChatMessageItem(BaseModel):
    role: str
    content: str
    timestamp: str


class ConversationResponse(BaseModel):
    conversation_id: str
    user_id: str
    messages: List[ChatMessageItem]
    created_at: str
    updated_at: str


@router.post(
    "/messages",
    response_model=ChatMessageResponse,
    summary="Send a message to the RAG chatbot explanation assistant"
)
async def post_chat_message(
    payload: ChatMessageRequest,
    current_user: UserOut = Depends(get_current_user)
):
    """Process user message using RAG workflow via LoanRecommendationAgent.

    Contextually retrieves recommendation evidence, financial metrics, and
    vector store loan documents to generate grounded explanations.
    """
    if not payload.message or not payload.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message body cannot be empty."
        )

    context_dict = payload.context.model_dump() if payload.context else None

    res = await agent.explain_with_rag(
        user_id=current_user.id,
        message=payload.message.strip(),
        conversation_id=payload.conversation_id,
        context=context_dict
    )

    return ChatMessageResponse(
        conversation_id=res["conversation_id"],
        reply=res["reply"],
        recommendation_id=res.get("recommendation_id"),
        retrieved_sources=res.get("retrieved_sources", [])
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
    conv = await get_conversation_by_id(current_user.id, conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' not found."
        )

    # Format dates to string
    created_at_str = conv["created_at"].isoformat() if hasattr(conv["created_at"], "isoformat") else str(conv["created_at"])
    updated_at_str = conv["updated_at"].isoformat() if hasattr(conv["updated_at"], "isoformat") else str(conv["updated_at"])

    return ConversationResponse(
        conversation_id=conv["conversation_id"],
        user_id=str(conv["user_id"]),
        messages=[ChatMessageItem(**m) for m in conv.get("messages", [])],
        created_at=created_at_str,
        updated_at=updated_at_str
    )

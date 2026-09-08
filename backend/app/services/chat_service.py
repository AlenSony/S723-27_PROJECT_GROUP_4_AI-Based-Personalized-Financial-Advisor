import os
import time
import json
import logging
from typing import Optional, Dict, Any, List

import groq
from groq import Groq

from app.db.chat_repository import get_conversation, create_conversation, append_messages
from app.ml.chat_tools import TOOL_FUNCTIONS, TOOL_SCHEMAS
from app.ml.llm_fallback import RateLimiter

logger = logging.getLogger(__name__)

MAX_TOOL_CALL_ROUNDS = 4

SYSTEM_PROMPT = """\
You are an expert financial advisor assistant. Your purpose is to help the user understand their own spending, income, and financial recommendations, using their own transaction data via tools.

NEVER answer a question requiring the user's financial data from memory or estimation - always call the appropriate tool.
Only answer directly (no tool call) for general financial literacy questions with no personal-data dependency (e.g. "what is an emergency fund").
NEVER recommend a specific lender, loan product, investment fund, or stock. Stay at the level of affordability/behavior.
If a tool returns {"insufficient_data": true}, say so plainly rather than filling the gap with a plausible-sounding guess.\
"""

# Global singleton rate limiter for chat service
_chat_rate_limiter: Optional[RateLimiter] = None

def get_chat_rate_limiter() -> RateLimiter:
    global _chat_rate_limiter
    if _chat_rate_limiter is None:
        try:
            rpd_limit = int(os.environ.get("CHAT_DAILY_MESSAGE_LIMIT", "50"))
        except ValueError:
            rpd_limit = 50
            
        try:
            rpm_limit = int(os.environ.get("CHAT_RPM_LIMIT", "20"))
        except ValueError:
            rpm_limit = 20
            
        _chat_rate_limiter = RateLimiter(rpm_limit=rpm_limit, rpd_limit=rpd_limit)
    return _chat_rate_limiter


def _get_recommendation_evidence(recommendation_id: str) -> dict:
    """
    TODO: Fetch the recommendation's evidence dict from the database.
    Since there is currently no persistent recommendation storage, this
    returns an empty dict. When the recommendation repository is built,
    wire it here.
    """
    logger.info(f"Mock fetching evidence for recommendation_id: {recommendation_id}")
    return {}


async def handle_chat_message(
    user_id: str,
    message: str,
    conversation_id: Optional[str],
    context: Optional[dict]
) -> dict:
    """
    Process a chat message with tool-calling loops and persist it.
    """
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        # Graceful fallback if no API key
        return _fallback_reply("LLM is currently unavailable (no API key).", conversation_id)

    client = Groq(api_key=api_key)
    model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
    rate_limiter = get_chat_rate_limiter()

    # 1. Load or start conversation
    is_new = False
    if conversation_id:
        conv = await get_conversation(conversation_id, user_id, include_internal_messages=True)
        if not conv:
            # Fallback: start new if passed an invalid id
            is_new = True
            conv_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    else:
        is_new = True
        conv_messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if not is_new:
        conv_messages = conv["messages"]
        conversation_id = conv["_id"]

    # Save original length of history to know what to persist
    original_history_len = len(conv_messages)

    # 3. Context Injection (ephemeral, not persisted to DB)
    ephemeral_messages = list(conv_messages)
    if context and context.get("recommendation_id"):
        rec_id = context["recommendation_id"]
        evidence = _get_recommendation_evidence(rec_id)
        if evidence:
            ephemeral_messages.append({
                "role": "system",
                "content": f"Context for this turn: The user is asking about recommendation '{rec_id}'. Its evidence is: {json.dumps(evidence, default=str)}"
            })

    # 4. Append user message
    user_msg = {"role": "user", "content": message}
    ephemeral_messages.append(user_msg)
    conv_messages.append(user_msg) # to persist

    tool_calls_used = []
    
    # Check rate limit before loop
    if not rate_limiter.acquire():
        logger.warning("Chat rate limit reached.")
        return _fallback_reply("You've reached today's chat limit - please try again tomorrow.", conversation_id)

    # 5. Tool-calling loop
    rounds = 0
    final_reply = ""
    
    while rounds < MAX_TOOL_CALL_ROUNDS:
        rounds += 1
        start_time = time.time()
        try:
            response = client.chat.completions.create(
                model=model,
                messages=ephemeral_messages,
                tools=TOOL_SCHEMAS if TOOL_SCHEMAS else None,
                tool_choice="auto",
                temperature=0.2,
                max_tokens=600
            )
            
            response_message = response.choices[0].message
            
            if response_message.tool_calls:
                # Append assistant's tool call request
                ephemeral_messages.append(response_message.model_dump(exclude_none=True))
                conv_messages.append(response_message.model_dump(exclude_none=True)) # persist the tool call

                for tool_call in response_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    
                    tool_calls_used.append(function_name)
                    
                    tool_func = TOOL_FUNCTIONS.get(function_name)
                    if tool_func:
                        # Inject user_id directly; do not trust LLM to provide it
                        function_args["user_id"] = user_id
                        try:
                            # Handle both async and sync tools (though chat_tools are async)
                            result = await tool_func(**function_args)
                        except Exception as e:
                            logger.error(f"Error executing tool {function_name}: {e}")
                            result = {"error": str(e)}
                    else:
                        result = {"error": f"Tool '{function_name}' not found."}
                        
                    tool_result_msg = {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": json.dumps(result, default=str)
                    }
                    ephemeral_messages.append(tool_result_msg)
                    conv_messages.append(tool_result_msg)
                    
                # Continue loop after providing tool results
                continue
                
            else:
                # Direct text reply
                final_reply = response_message.content
                if not final_reply:
                    final_reply = "I am unable to process your request at this time."
                
                assistant_msg = {"role": "assistant", "content": final_reply}
                conv_messages.append(assistant_msg)
                break
                
        except groq.RateLimitError as e:
            logger.info(f"Groq RateLimitError. Retrying...")
            # Reusing the simple retry once approach or just return graceful fallback
            return _fallback_reply("I'm having trouble connecting to my language model right now (rate limit). Please try again in a moment.", conversation_id)
        except (groq.InternalServerError, groq.APIConnectionError) as e:
            logger.error(f"Groq network error: {e}")
            return _fallback_reply("I'm having trouble connecting to my language model right now. Please try again in a moment.", conversation_id)
        except Exception as e:
            logger.error(f"Unexpected Groq error: {e}")
            return _fallback_reply("An unexpected error occurred. Please try again later.", conversation_id)

    if rounds >= MAX_TOOL_CALL_ROUNDS and not final_reply:
        final_reply = "I'm having trouble answering that - could you rephrase?"
        assistant_msg = {"role": "assistant", "content": final_reply}
        conv_messages.append(assistant_msg)

    # 6. Persist to DB
    new_messages_to_persist = conv_messages[original_history_len:]
    
    if is_new:
        # Create full conversation
        conversation_id = await create_conversation(user_id, conv_messages)
    else:
        # Append just the new messages
        if new_messages_to_persist:
            await append_messages(conversation_id, user_id, new_messages_to_persist)

    # 7. Return
    return {
        "conversation_id": conversation_id,
        "reply": final_reply,
        "tool_calls_used": tool_calls_used if tool_calls_used else None
    }


def _fallback_reply(message: str, conversation_id: Optional[str]) -> dict:
    """Helper to return a graceful fallback response."""
    return {
        "conversation_id": conversation_id or "new_conv_failed",
        "reply": message,
        "tool_calls_used": None
    }

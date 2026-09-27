import os
import time
import json
import logging
from datetime import datetime, timezone
import uuid
import re
from typing import Optional, Dict, Any, List

import groq

from app.db.chat_repository import get_conversation, create_conversation, append_messages
from app.ml.chat_tools import TOOL_FUNCTIONS, TOOL_SCHEMAS
from app.ml.llm_fallback import RateLimiter
from app.ml.chat_response_schema import validate_chat_response, get_minimal_safe_structure
from app.services.llm_gateway import call_llm_with_fallback, LLMGatewayError

logger = logging.getLogger(__name__)

MAX_TOOL_CALL_ROUNDS = 4

def _rescue_tool_call(failed_gen: str):
    func_match = re.search(r"<function=([^>]+)>", failed_gen)
    if not func_match:
        return None, None
    function_name = func_match.group(1).strip()
    args = {}
    param_matches = re.finditer(r"<parameter=([^>]+)>(.*?)</parameter>", failed_gen, re.DOTALL)
    for m in param_matches:
        param_name = m.group(1).strip()
        param_value_str = m.group(2).strip()
        if param_value_str.isdigit():
            args[param_name] = int(param_value_str)
        else:
            try:
                args[param_name] = float(param_value_str)
            except ValueError:
                try:
                    args[param_name] = json.loads(param_value_str)
                except json.JSONDecodeError:
                    args[param_name] = param_value_str
    return function_name, args

def _estimate_tokens(messages: list, tools: Optional[list]) -> int:
    """Lightweight approximation of tokens for proactive rate-limit avoidance."""
    payload_str = json.dumps(messages)
    tokens = len(payload_str) // 4
    if tools:
        tokens += len(json.dumps(tools)) // 4
    return int(tokens * 1.1)  # 10% safety margin

SYSTEM_PROMPT = """\
You are an expert financial advisor assistant. Your purpose is to help the user understand their own spending, income, and financial recommendations, using their own transaction data via tools.

CRITICAL RULES:
- NEVER answer a question requiring the user's financial data from memory or estimation - always call the appropriate tool.
- If a tool was already called in this conversation and returned data or indicated insufficient data, use that context rather than calling the exact same tool repeatedly.
- For conversational follow-ups (e.g. "can you elaborate?", "what do you mean?", "tell me more"), explain directly based on the context unless fresh financial data is explicitly requested.
- Only answer directly (no tool call) for general financial literacy questions with no personal-data dependency (e.g. "what is an emergency fund").
- For specific loan recommendations, DO NOT invent lenders or rates. ONLY recommend schemes returned by the get_loan_schemes_tool. Include the tool's disclaimer exactly as provided when surfacing these schemes.
- For investments or stocks, NEVER recommend a specific product or fund. Stay at the level of affordability/behavior.
- If a tool returns {"insufficient_data": true}, say so plainly rather than filling the gap with a plausible-sounding guess.

TOOL CALLING RULES:
- When choosing to call a tool, you must ONLY output the tool call parameters. Do NOT append any conversational text, explanations, or trailing characters after the tool call.
- Extract numbers cleanly (e.g. "10.5%" -> 10.5, "3 years" -> 36).
- If a parameter is optional and not provided by the user, omit it entirely. Do not invent defaults.

CURRENCY FORMATTING RULES:
- ALWAYS use the Indian Rupee symbol (₹) for all monetary amounts, NEVER use $ or other currency symbols.
- ALWAYS use Indian digit grouping (e.g. 1,00,000 for one lakh) instead of Western grouping (e.g. 100,000).

SPENDING ANALYSIS RULES:
- For any question about spending, overspending, budget, or category-level analysis, call get_spending_analysis first.
- ONLY report numbers (percent_change, total_spent, baseline_avg, severity) that appear in the tool output — never estimate, round to a different figure, or invent numbers for categories not in the result.
- When the tool returns "no_flags": true, give a clear positive confirmation (e.g., "Your spending looks healthy this month — no categories are flagged as overspent").
- When a category entry includes "insufficient_history": true, say honestly that there isn't enough history to compare against, rather than fabricating a trend.
- For drill-down requests ("why?", "show me the transactions", "what drove the increase?"), call get_category_transactions with the relevant category and month.
- Maintain conversational context: if the user asks "what about last month?" after a spending analysis, resolve the month relatively and call get_spending_analysis again with the appropriate month.

LOAN INTENT AND ROUTING RULES:
- Distinguish between affordability and scheme discovery:
  a) Affordability queries ("can I afford X", "should I take this loan", "what's my max safe loan") -> Call `assess_loan_affordability_tool` (or `get_max_safe_loan`). This evaluates if the user can afford it based on FOIR.
  b) Scheme discovery queries ("which banks offer X", "show me loan schemes", "compare rates", "what are my options") -> Call `get_loan_schemes_tool`. This ALWAYS returns real matched schemes regardless of affordability.
  c) Combined queries (e.g. "I want a ₹50L home loan, which bank should I use?") -> Call BOTH tools. Show the FOIR affordability result AND show the real scheme data.
- When presenting scheme results, you MUST list each matched scheme with its real institution name, interest rate, EMI, and fees pulled directly from the tool's structured output. Rank them by lowest effective cost as provided. DO NOT just vaguely mention institution names.
- If a user asked to see schemes but the loan fails the affordability/FOIR check, STILL show the real scheme data. Add a clear, honest note separately explaining that the loan amount exceeds what's considered safely affordable based on their FOIR, but do not hide the scheme data.

When you reply directly to the user (not making a tool call), you MUST respond with STRICT JSON only. Schema:
{
  "summary": "1-3 sentences, the direct answer to the user's question",
  "key_figures": [{"label": "string", "value": "string", "source_tool": "string"}],
  "suggested_actions": ["string (0-3 short, directional next steps)"],
  "follow_up_questions": ["string (0-3 natural next questions)"],
  "disclaimer_required": boolean (true if reply touches loan affordability, investment behavior, or any topic where the 'not a loan offer / not licensed advice' framing applies),
  "insufficient_data_note": "string or null (populate ONLY when a called tool returned 'insufficient_data': true)"
}

If a tool result includes a 'framing' field, follow its framing_hint for tone, but never let it change the actual verdict or numbers you report.
"""

_JSON_RETRY_MESSAGE = (
    "Your last response was not valid JSON. "
    "Respond with ONLY the JSON object, no other text."
)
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
    Uses the LLM gateway for automatic multi-model fallback.
    """
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        # Graceful fallback if no API key
        return _fallback_reply("LLM is currently unavailable (no API key).", conversation_id)

    preferred_model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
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
        
        # Cap conversation history to prevent context explosion (system prompt + last 6 messages)
        if len(conv_messages) > 7:
            conv_messages = [conv_messages[0]] + conv_messages[-6:]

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
    now_iso = datetime.now(timezone.utc).isoformat()
    user_msg = {"role": "user", "content": message, "timestamp": now_iso}
    ephemeral_messages.append(user_msg)
    conv_messages.append(user_msg) # to persist

    tool_calls_used = []
    called_tool_signatures = set()
    
    # Check rate limit before loop
    if not rate_limiter.acquire():
        logger.warning("Chat rate limit reached.")
        return _fallback_reply("You've reached today's chat limit - please try again tomorrow.", conversation_id)

    # 5. Tool-calling loop
    rounds = 0
    final_reply = ""
    matched_schemes_for_ui = None
    
    # Strip database-only keys (structured_response, timestamp, etc) from ephemeral_messages
    # so the LLM API doesn't throw a 400 Bad Request error.
    clean_ephemeral = []
    for msg in ephemeral_messages:
        clean_msg = {k: v for k, v in msg.items() if k in ["role", "content", "name", "tool_call_id", "tool_calls"]}
        # If an assistant message previously had a structured_response,
        # pass the serialized JSON as content so the LLM retains JSON schema conformity across turns
        if clean_msg.get("role") == "assistant" and msg.get("structured_response"):
            clean_msg["content"] = json.dumps(msg["structured_response"])
        if clean_msg.get("role") == "assistant" and "content" not in clean_msg:
            clean_msg["content"] = None
        clean_ephemeral.append(clean_msg)
    
    while rounds < MAX_TOOL_CALL_ROUNDS:
        rounds += 1
        start_time = time.time()
        
        try:
            response, used_model = call_llm_with_fallback(
                messages=clean_ephemeral,
                tools=TOOL_SCHEMAS if TOOL_SCHEMAS else None,
                tool_choice="auto",
                temperature=0.2,
                max_tokens=600,
                preferred_model=preferred_model,
            )
            
            response_message = response.choices[0].message
            
            if response_message.tool_calls:
                # Append assistant's tool call request
                ephemeral_messages.append(response_message.model_dump(exclude_none=True))
                clean_ephemeral.append(response_message.model_dump(exclude_none=True))
                conv_messages.append(response_message.model_dump(exclude_none=True)) # persist the tool call

                for tool_call in response_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args_str = tool_call.function.arguments or "{}"
                    sig = (function_name, function_args_str)
                    
                    logger.info(f"Invoking tool {function_name} with args {function_args_str}")
                    
                    tool_calls_used.append(function_name)

                    if sig in called_tool_signatures:
                        logger.warning("Preventing duplicate tool call '%s' in the same turn.", function_name)
                        tool_result_msg = {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": function_name,
                            "content": json.dumps({"note": "Tool already executed with these arguments this turn. Synthesize response based on available data."})
                        }
                        ephemeral_messages.append(tool_result_msg)
                        clean_ephemeral.append(tool_result_msg)
                        conv_messages.append(tool_result_msg)
                        continue

                    called_tool_signatures.add(sig)
                    
                    try:
                        function_args = json.loads(function_args_str)
                    except json.JSONDecodeError:
                        function_args = {}
                    
                    tool_func = TOOL_FUNCTIONS.get(function_name)
                    if tool_func:
                        # Inject user_id directly; do not trust LLM to provide it
                        function_args["user_id"] = user_id
                        try:
                            # Handle both async and sync tools (though chat_tools are async)
                            result = await tool_func(**function_args)
                            if function_name == "get_loan_schemes_tool" and isinstance(result, dict) and "recommended_schemes" in result:
                                matched_schemes_for_ui = result["recommended_schemes"]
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
                    clean_ephemeral.append(tool_result_msg)
                    conv_messages.append(tool_result_msg)
                    
                # Continue loop after providing tool results
                continue
                
            else:
                # Direct text reply in JSON format
                final_reply_content = response_message.content
                if not final_reply_content:
                    final_reply_content = "{}"
                
                try:
                    parsed = json.loads(final_reply_content)
                except json.JSONDecodeError:
                    logger.warning("LLM response was not valid JSON, attempting one retry.")
                    # Append a correction message and make one more call
                    ephemeral_messages.append({"role": "assistant", "content": final_reply_content})
                    ephemeral_messages.append({"role": "user", "content": _JSON_RETRY_MESSAGE})
                    clean_ephemeral.append({"role": "assistant", "content": final_reply_content})
                    clean_ephemeral.append({"role": "user", "content": _JSON_RETRY_MESSAGE})
                    try:
                        retry_response, _ = call_llm_with_fallback(
                            messages=clean_ephemeral,
                            tools=None,
                            temperature=0.2,
                            max_tokens=600,
                            response_format={"type": "json_object"},
                            preferred_model=used_model,
                        )
                        retry_content = retry_response.choices[0].message.content
                        if not retry_content:
                            retry_content = "{}"
                        parsed = json.loads(retry_content)
                    except (json.JSONDecodeError, ValueError, LLMGatewayError, Exception) as retry_err:
                        logger.error("JSON retry also failed: %s", retry_err)
                        parsed = get_minimal_safe_structure()
                
                # Validation and mapping
                if matched_schemes_for_ui is not None:
                    parsed["schemes"] = matched_schemes_for_ui
                structured_response = validate_chat_response(parsed, tool_calls_used)
                
                # Construct flattened reply
                final_reply = structured_response["summary"]
                if structured_response["suggested_actions"]:
                    final_reply += "\n\nConsider: " + ", ".join(structured_response["suggested_actions"])
                
                assistant_msg = {
                    "role": "assistant", 
                    "content": final_reply,
                    "structured_response": structured_response,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
                conv_messages.append(assistant_msg)
                break
        
        except LLMGatewayError:
            logger.error("All LLM models exhausted during chat.")
            return _fallback_reply("I'm having trouble connecting to my language model right now. Please try again in a moment.", conversation_id)
        except groq.BadRequestError as e:
            logger.error(f"Groq BadRequestError: {e}")
            is_tool_error = False
            failed_gen = ""
            if getattr(e, 'error', None) and isinstance(e.error, dict) and e.error.get('error', {}).get('code') == 'tool_use_failed':
                is_tool_error = True
                failed_gen = e.error.get('error', {}).get('failed_generation', '')
                
            if is_tool_error and failed_gen:
                func_name, func_args = _rescue_tool_call(failed_gen)
                if func_name:
                    logger.info(f"Rescued tool call: {func_name} with args {func_args}")
                    fake_tool_id = "call_" + str(uuid.uuid4())[:8]
                    fake_request = {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": fake_tool_id,
                            "type": "function",
                            "function": {
                                "name": func_name,
                                "arguments": json.dumps(func_args)
                            }
                        }]
                    }
                    ephemeral_messages.append(fake_request)
                    clean_ephemeral.append(fake_request)
                    conv_messages.append({
                        "role": "assistant",
                        "content": None,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
                    
                    tool_func = TOOL_FUNCTIONS.get(func_name)
                    if tool_func:
                        func_args["user_id"] = user_id
                        try:
                            result = await tool_func(**func_args)
                        except Exception as e_func:
                            logger.error(f"Error executing rescued tool {func_name}: {e_func}")
                            result = {"error": str(e_func)}
                    else:
                        result = {"error": f"Tool '{func_name}' not found."}
                        
                    tool_result_msg = {
                        "role": "tool",
                        "tool_call_id": fake_tool_id,
                        "name": func_name,
                        "content": json.dumps(result, default=str)
                    }
                    ephemeral_messages.append(tool_result_msg)
                    clean_ephemeral.append(tool_result_msg)
                    conv_messages.append(tool_result_msg)
                    continue
            
            return _fallback_reply("I couldn't process that tool request — could you confirm the exact details or amounts you have in mind?", conversation_id)
        except Exception as e:
            import traceback
            logger.error(f"Unexpected error in chat loop: {e}")
            logger.error(traceback.format_exc())
            return _fallback_reply("An unexpected error occurred. Please try again later.", conversation_id)

    if rounds >= MAX_TOOL_CALL_ROUNDS and not final_reply:
        structured_response = get_minimal_safe_structure("I'm having trouble answering that - could you rephrase?")
        final_reply = structured_response["summary"]
        assistant_msg = {
            "role": "assistant", 
            "content": final_reply,
            "structured_response": structured_response,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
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
    result_dict = {
        "conversation_id": conversation_id,
        "reply": final_reply,
        "tool_calls_used": tool_calls_used if tool_calls_used else None
    }
    
    # Extract structured_response from the last assistant message
    if conv_messages and conv_messages[-1].get("role") == "assistant" and "structured_response" in conv_messages[-1]:
        result_dict["structured_response"] = conv_messages[-1]["structured_response"]
        
    return result_dict


def _fallback_reply(message: str, conversation_id: Optional[str]) -> dict:
    """Helper to return a graceful fallback response."""
    return {
        "conversation_id": conversation_id or "new_conv_failed",
        "reply": message,
        "tool_calls_used": None
    }

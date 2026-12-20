import os
import time
import json
import logging
from datetime import datetime, timezone
import uuid
import re
from typing import Optional, Dict, Any, List

import groq
from groq import Groq
from starlette.concurrency import run_in_threadpool
from app.db.transaction_read_scope import transaction_read_scope

from app.db.chat_repository import get_conversation, create_conversation, append_messages
from app.db.transactions_repository import get_user_transactions
from app.ml.chat_tools import TOOL_FUNCTIONS, TOOL_SCHEMAS
from app.ml.llm_fallback import RateLimiter
from app.ml.chat_response_schema import (
    build_no_data_response,
    get_minimal_safe_structure,
    StructuredResponseModel,
    validate_chat_response,
)
from app.ml.intent_router import (
    classify_intent,
    classify_investment_intent,
    is_fund_question,
    is_sip_scenario,
    extract_slots,
    Intent,
    IntentResult,
    ExtractedSlots,
    get_latest_data_month,
    get_available_months,
    generate_suggestion_chips,
    format_month_label,
)
from app.services.llm_gateway import call_llm_with_fallback, LLMGatewayError
from app.services.chat_followups import get_followup_explanation, topic_followups
from app.services.investment_chat import build_investment_chat_response
from app.services.fund_chat import fund_reply
from app.services.loan_chat import build_loan_chat_response, build_loan_options_attachment, parse_loan_request
from app.services.market_research_chat import build_market_research_response
from app.services.spending_chat import (
    MONTHLY_SPENDING_REQUEST,
    TOP_SPENDING_TRANSACTIONS_REQUEST,
    build_spending_chat_response,
    build_top_spending_response,
    resolve_spending_month,
)

logger = logging.getLogger(__name__)

MAX_TOOL_CALL_ROUNDS = 4

_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|thanks|thank\s+you|bye|goodbye)\s*[!.?]?\s*$",
    re.IGNORECASE,
)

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
- For planning and goal questions, use get_risk_profile. Follow its guidance status and message. If financial details need verification, ask for an update and avoid suggesting contribution amounts or treating a risk score as current financial capacity. Goal funding needs are simple target-over-time estimates, not projected returns or recommended allocations.
- Call get_investment_recommendations for investment advice or requests for suitable picks and personal allocations. Use only filters the user requested. Market rankings, factual comparisons, and investment definitions do not require this tool or the user's financial profile.
- Fetch investment recommendations again for each new investment request; earlier picks may predate profile or market changes. For a pure explanation of the previous result, use its context.
- Only discuss specific investment candidates returned by this turn's tool. Never invent tickers, prices, scores, returns, or suitability, or relax risk limits to satisfy a request. Preserve warnings, demo/stale labels, snapshot date, and disclaimer.
- If recommendation_status is blocked, unavailable, invalid_request or no_matches, explain its reason and do not substitute old conversation picks or suggested purchases.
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
  b) Scheme discovery queries ("which banks offer X", "show me loan schemes", "compare rates", "what are my options") -> Call `get_loan_schemes_tool`. Its available offers come from the lender catalogue. Only its recommended schemes passed the affordability check.
  c) Combined queries -> Call BOTH tools. The published offers and personal affordability outcome are displayed separately.
- Use only current tool results for loan products, published pricing and recommendations. Keep the tool's affordability verdict, including warnings.

When you reply directly to the user (not making a tool call), you MUST respond with STRICT JSON only. Schema:
{
  "summary": "1-3 sentences, the direct answer to the user's question",
  "key_figures": [{"label": "string", "value": "string", "source_tool": "string"}],
  "suggested_actions": ["string (0-3 short, directional next steps)"],
  "follow_up_questions": [],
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
    with transaction_read_scope():
        return await _handle_chat_message(user_id, message, conversation_id, context)


async def _handle_chat_message(user_id, message, conversation_id, context) -> dict:
    """
    Process a chat message with tool-calling loops and persist it.
    Uses the LLM gateway for automatic multi-model fallback.
    """
    request = message.strip()
    overview_request = MONTHLY_SPENDING_REQUEST.fullmatch(request)
    drilldown_request = TOP_SPENDING_TRANSACTIONS_REQUEST.fullmatch(request)
    monthly_spending_request = overview_request or drilldown_request
    explanation = get_followup_explanation(request)
    loan_request = parse_loan_request(request) if not monthly_spending_request and not explanation else None
    investment_intent = (
        None if monthly_spending_request or explanation or loan_request else classify_investment_intent(message)
    )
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
        conv_messages = [dict(item) for item in conv["messages"]]
        # Existing conversations must use current tool and risk policies too.
        if conv_messages and conv_messages[0].get("role") == "system":
            conv_messages[0]["content"] = SYSTEM_PROMPT
        else:
            conv_messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
        conversation_id = conv["_id"]
        
        # Cap conversation history to prevent context explosion (system prompt + last 6 messages)
        if len(conv_messages) > 7:
            conv_messages = [conv_messages[0]] + conv_messages[-6:]

    prior_assistant = next((m for m in reversed(conv_messages) if m.get("role") == "assistant"), {})
    previous_funds = (prior_assistant.get("structured_response") or {}).get("fund_action")
    fund_followup = (
        previous_funds
        and not re.search(r"\b(?:stocks?|shares?|etfs?)\b", request, re.I)
        and re.search(r"\b(?:(?:compare|backtest|why|which of) (?:these|those|it|them)|"
                      r"(?:split|distribute|allocate) .+ (?:among|across|between) (?:them|these))\b",
                      request, re.I)
    )
    fund_request = not (monthly_spending_request or explanation or loan_request) and (
        is_fund_question(request) or fund_followup or (
            previous_funds and (previous_funds.get("kind") == "scenario" or previous_funds.get("split"))
            and is_sip_scenario(request, followup=True))
    )
    if fund_request and investment_intent is None:
        investment_intent = Intent.MARKET_RESEARCH
    if (not fund_request and not monthly_spending_request and not explanation and not loan_request
            and investment_intent != Intent.MARKET_RESEARCH and not os.environ.get("GROQ_API_KEY")):
        return _fallback_reply("LLM is currently unavailable (no API key).", conversation_id)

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

    # 5. Intent Routing and Slot Extraction
    transactions_unavailable = False
    all_txns = []
    if investment_intent is None and not explanation and not loan_request:
        try:
            all_txns = await get_user_transactions(user_id)
        except Exception as e:
            logger.warning(f"Could not load transactions for intent routing: {e}")
            transactions_unavailable = True

    latest_data_month = get_latest_data_month(all_txns)
    available_months = get_available_months(all_txns)

    slots = extract_slots(message, latest_data_month=latest_data_month)

    # Session context: if slots had no month and this is a follow-up, check conversation history
    if investment_intent is None and not slots.months and not is_new:
        for prev_m in reversed(conv_messages[:-1]):
            if prev_m.get("role") == "assistant" and prev_m.get("structured_response"):
                prev_text = prev_m.get("content", "")
                prev_slots = extract_slots(prev_text, latest_data_month=latest_data_month)
                if prev_slots.months:
                    slots.months = prev_slots.months[:1]
                    break

    direct_intent = Intent.LOAN_AFFORDABILITY if loan_request else investment_intent
    intent_res = (
        IntentResult(intent=direct_intent, confidence=0.92, slots=slots)
        if direct_intent is not None
        else classify_intent(message, slots)
    )

    rounds = 0
    final_reply = ""
    matched_schemes_for_ui = None
    scheme_result_for_ui = None
    investment_result_for_ui = None
    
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
    
    # Provide router guidance to the assistant context
    if investment_intent is None and intent_res.intent != Intent.UNKNOWN:
        router_guidance = (
            f"[System Routing]: Identified user intent as '{intent_res.intent.value}' "
            f"with months={slots.months}, category={slots.category}. "
            f"User's latest data month with transactions is '{latest_data_month or 'none'}'. "
            f"Available months: {available_months}."
        )
        clean_ephemeral.append({"role": "system", "content": router_guidance})

    monthly_reply = None
    if monthly_spending_request:
        month = resolve_spending_month(monthly_spending_request, available_months)
        if transactions_unavailable:
            monthly_reply = get_minimal_safe_structure(
                "I couldn't load your transaction history right now. Please try again shortly."
            )
        elif month not in available_months:
            follow_ups = (
                [f"Show my spending pattern in {latest_data_month}"]
                if latest_data_month else []
            )
            monthly_reply = build_no_data_response(month, latest_data_month, follow_ups=follow_ups)
        else:
            try:
                if drilldown_request:
                    tool = "get_top_category_transactions"
                    result = await TOOL_FUNCTIONS[tool](user_id=user_id, month=month)
                    monthly_reply = build_top_spending_response(result, month)
                else:
                    tool = "get_spending_analysis"
                    analysis = await TOOL_FUNCTIONS[tool](user_id=user_id, month=month)
                    monthly_reply = (
                        build_no_data_response(month, latest_data_month)
                        if analysis.get("insufficient_data")
                        else build_spending_chat_response(analysis, month)
                    )
                tool_calls_used.append(tool)
            except Exception:
                logger.exception("Could not analyze the requested spending month.")
                monthly_reply = get_minimal_safe_structure(
                    "I couldn't analyze your spending right now. Please try again shortly."
                )

    market_reply = None
    if fund_request:
        market_reply = await fund_reply(request, user_id, investment_intent, previous_funds)
    elif investment_intent == Intent.MARKET_RESEARCH:
        market_reply = await build_market_research_response(message)
    elif investment_intent == Intent.INVESTMENT_EDUCATION:
        clean_ephemeral = [
            {"role": "system", "content": (
                "Answer the investment education question in plain language. Use hypothetical "
                "examples where helpful. Do not provide personal recommendations, name current "
                "picks or claim to know current prices or returns. "
                "Return a JSON object matching the requested schema."
            )},
            {"role": "user", "content": message},
        ]

    loan_reply = None
    loan_scenario = None
    loan_options = None
    if loan_request:
        loan_reply, loan_scenario, loan_options = await build_loan_chat_response(user_id, loan_request)
        if loan_request.tenure is not None:
            tool_calls_used.append("get_loan_schemes_tool")

    needs_tools = (
        monthly_reply is None
        and market_reply is None
        and loan_reply is None
        and not explanation
        and investment_intent != Intent.INVESTMENT_EDUCATION
        and bool(TOOL_SCHEMAS)
    )
    
    # --- Tool Calling Loop ---
    if needs_tools:
        while rounds < MAX_TOOL_CALL_ROUNDS:
            rounds += 1
            
            try:
                investment_routing = rounds == 1 and intent_res.intent == Intent.INVESTMENT_RECOMMENDATIONS
                # Investment filtering needs the request, not past financial tool
                # outputs. A separate extraction prompt prevents reuse of old
                # allocations and avoids the final-answer JSON instruction.
                request_messages = clean_ephemeral
                request_tools = TOOL_SCHEMAS
                if investment_routing:
                    request_messages = [
                        {"role": "system", "content": (
                            "Extract the investment filters from the user's current request and call "
                            "get_investment_recommendations exactly once. Do not answer the request. "
                            "Only supply explicitly requested symbols/company search, sector, asset class, "
                            "instrument risk level and result limit. Omit filters that were not requested. "
                            "For a general allocation or surplus question, call with no filters. "
                            "Never infer a risk category or override suitability."
                        )},
                        {"role": "user", "content": message},
                    ]
                    request_tools = [schema for schema in TOOL_SCHEMAS
                                     if schema["function"]["name"] == "get_investment_recommendations"]
                response, used_model = await run_in_threadpool(call_llm_with_fallback,
                    messages=request_messages,
                    tools=request_tools,
                    tool_choice=(
                        {"type": "function", "function": {"name": "get_investment_recommendations"}}
                        if investment_routing
                        else "auto"
                    ),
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
                                if function_name == "get_investment_recommendations":
                                    investment_result_for_ui = result if isinstance(result, dict) else {}
                                if function_name == "get_loan_schemes_tool" and isinstance(result, dict) and "recommended_schemes" in result:
                                    scheme_result_for_ui = result
                                    matched_schemes_for_ui = [
                                        s for s in result["recommended_schemes"]
                                        if result.get("verdict") == "recommended" and s.get("affordability", {}).get("verdict") == "recommended"
                                    ]
                                    if "available_schemes" in result:
                                        loan_options = build_loan_options_attachment(result)
                            except Exception as e:
                                logger.error(f"Error executing tool {function_name}: {e}")
                                result = {"error": str(e)}
                                if function_name == "get_investment_recommendations":
                                    investment_result_for_ui = {}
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
                    if investment_result_for_ui is not None or loan_options is not None:
                        break
                    continue
                    
                else:
                    # Model chose not to call tools anymore.
                    if response_message.content:
                        clean_ephemeral.append({"role": "assistant", "content": response_message.content})
                    break
                    
            except groq.BadRequestError as e:
                logger.error(f"Groq BadRequestError in tool loop: {e}")
                break
            except Exception as e:
                logger.error(f"Unexpected error in tool loop: {e}")
                break
        else:
            # Reached MAX_TOOL_CALL_ROUNDS without break
            logger.warning("Reached MAX_TOOL_CALL_ROUNDS with active tool calls. Returning fallback.")
            return _fallback_reply("I'm having trouble answering that - could you rephrase?", conversation_id)

    # --- Final Structured Answer Generation ---
    direct_reply = monthly_reply or market_reply or loan_reply
    if explanation:
        direct_reply = get_minimal_safe_structure(explanation)
    if direct_reply is None and loan_options is not None:
        direct_reply = get_minimal_safe_structure(
            "Here are the published loan products and the affordability result."
            if loan_options.available_schemes else "Here is the result of the loan comparison."
        )
        direct_reply["disclaimer_required"] = True
    final_reply_content = json.dumps(direct_reply) if direct_reply is not None else None
    if final_reply_content is None and (
        investment_result_for_ui is not None or intent_res.intent == Intent.INVESTMENT_RECOMMENDATIONS
    ):
        final_reply_content = json.dumps(build_investment_chat_response(investment_result_for_ui or {}))
    if final_reply_content is None and rounds > 0 and 'response_message' in locals() and response_message.content:
        try:
            candidate = json.loads(response_message.content)
            if isinstance(candidate, dict) and "summary" in candidate:
                final_reply_content = response_message.content
        except (json.JSONDecodeError, TypeError):
            pass

    if final_reply_content is None:
        try:
            schema = StructuredResponseModel.model_json_schema()
            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": "advisor_response",
                    "strict": True,
                    "schema": schema
                }
            }
            
            response, used_model = await run_in_threadpool(call_llm_with_fallback,
                messages=clean_ephemeral,
                tools=None, # DO NOT pass tools here to avoid hallucinated tool calls
                temperature=0.2,
                max_tokens=800,
                preferred_model=preferred_model,
                response_format=response_format
            )
            final_reply_content = response.choices[0].message.content or "{}"
        except LLMGatewayError:
            logger.error("All LLM models exhausted during chat.")
            return _fallback_reply("I'm having trouble connecting right now. Please try again in a moment.", conversation_id)
        except Exception as e:
            import traceback
            logger.error(f"Unexpected error in final generation: {e}")
            logger.error(traceback.format_exc())
            return _fallback_reply("An unexpected error occurred. Please try again later.", conversation_id)

    try:
        parsed = json.loads(final_reply_content)
    except (json.JSONDecodeError, TypeError):
        parsed = get_minimal_safe_structure()
            
    if loan_reply is None:
        invented_schemes = bool(parsed.get("schemes")) and scheme_result_for_ui is None
        # Product cards always come from this turn's gated server tool.
        parsed["schemes"] = matched_schemes_for_ui
        if invented_schemes or (
            loan_options is None
            and scheme_result_for_ui is not None
            and scheme_result_for_ui.get("verdict") != "recommended"
        ):
            parsed["summary"] = (
                scheme_result_for_ui.get("reason", "No schemes passed the affordability check.")
                if scheme_result_for_ui else "I need to check your loan amount, tenure and financial history before recommending schemes."
            )
            parsed["key_figures"] = []
            parsed["suggested_actions"] = []
            parsed["disclaimer_required"] = True
        
    structured_response = validate_chat_response(parsed, tool_calls_used)
    if market_reply is not None and market_reply.get("stock_comparison"):
        structured_response["stock_comparison"] = market_reply["stock_comparison"]
    if loan_scenario is not None:
        structured_response["loan_scenario"] = loan_scenario.model_dump()
    if loan_options is not None:
        structured_response["loan_options"] = loan_options.model_dump()
    
    # The model's prompts are never promoted to clickable follow-up questions.
    if fund_request:
        chips = market_reply.get("follow_up_questions", [])
        if market_reply.get("fund_action"):
            structured_response["fund_action"] = market_reply["fund_action"]
    elif monthly_reply is not None:
        chips = monthly_reply["follow_up_questions"]
    elif explanation:
        chips = []
    else:
        chips = topic_followups(
            intent_res.intent, has_chart=bool(structured_response.get("stock_comparison")),
        ) or generate_suggestion_chips(intent_res.intent, slots, available_months)
    structured_response["follow_up_questions"] = chips

    final_reply = structured_response["summary"]
    if structured_response["suggested_actions"]:
        final_reply += "\n\nConsider: " + ", ".join(structured_response["suggested_actions"])
        
    assistant_msg = {
        "role": "assistant", 
        "content": final_reply,
        "structured_response": structured_response,
        "follow_ups_verified": True,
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
    """Helper to return a graceful fallback response with degraded structured_response."""
    from app.ml.chat_response_schema import StructuredResponseModel
    degraded = StructuredResponseModel(
        summary=message,
        key_figures=[],
        suggested_actions=[],
        follow_up_questions=[],
        disclaimer_required=False,
        insufficient_data_note="System is currently experiencing issues. Please try again shortly."
    ).model_dump()
    
    return {
        "conversation_id": conversation_id or "new_conv_failed",
        "reply": message,
        "tool_calls_used": None,
        "structured_response": degraded
    }

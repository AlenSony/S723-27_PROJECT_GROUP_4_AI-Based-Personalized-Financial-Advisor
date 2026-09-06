import os
import json
import time
import logging
from typing import Protocol, Any, Dict, List, Optional
from dotenv import load_dotenv
from groq import Groq
import groq

from .rules import RULES

load_dotenv()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants — single source of truth
# ---------------------------------------------------------------------------

VALID_EXPENSE_PATTERNS = frozenset({
    "daily_routine",
    "monthly_recurring",
    "infrequent",
    "one_off",
    "insufficient_data",
})

_EXTRA_CATEGORIES = ("Salary/Income", "Transfer", "Uncategorized")

_INSUFFICIENT_DATA_STRING = (
    "Payee payment history: insufficient data (fewer than 5 prior "
    "occurrences) - pattern-based inference not available for this payee."
)

_MAX_REASONING_LENGTH = 300

_SYSTEM_PROMPT_TEMPLATE = """\
You are a financial transaction classification assistant for an Indian \
personal finance app. Classify the given transaction into EXACTLY ONE \
of the following categories: {known_categories_comma_separated}.

This transaction could not be matched to a known merchant by rule-based \
or machine-learning classification, so you are the final step. You will \
receive the transaction description, any memo/note text, and - when \
enough history exists - a statistical summary of this payee's past \
payment pattern.

Use the pattern summary as your PRIMARY evidence whenever no memo is \
present or the memo is uninformative. Common patterns to recognize:
- Frequent small payments clustered at consistent meal-time windows \
(morning/afternoon/evening) across many days -> likely an informal \
food/tiffin arrangement -> "Food & Delivery"
- A single consistent payment on/near the same day each month, larger \
and tightly consistent in amount -> likely rent or a recurring \
household obligation -> "Rent" if amount is large and round, \
otherwise consider "Utilities" or leave as "Transfer" if genuinely \
ambiguous
- Regular weekly payments on the same weekday, evening, consistent \
amount over multiple months -> likely tuition/coaching -> \
"Education"
- Irregular, infrequent, or highly variable-amount payments with no \
discernible pattern -> do not force a category -> "Transfer"

If a memo/note is present and clearly states a purpose, prioritize it \
over the pattern - use the pattern only to sanity-check, not override, \
a clear stated memo.

If pattern data is marked "insufficient" (not enough history yet), rely \
only on the description/memo, and if those are also uninformative, \
return category "Transfer" with expense_pattern "insufficient_data" \
rather than guessing.

Respond with STRICT JSON only. No text before or after the JSON object. \
No markdown code fences. Schema:
{{"category": "<one of the listed categories, exactly as written>", \
"expense_pattern": "daily_routine" | "monthly_recurring" | "infrequent" | "one_off" | "insufficient_data", \
"confidence": <float 0.0 to 1.0>, \
"reasoning": "<one or two plain sentences, no more>"}}\
"""

_JSON_RETRY_MESSAGE = (
    "Your last response was not valid JSON. "
    "Respond with ONLY the JSON object, no other text."
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_known_categories() -> List[str]:
    """Build the canonical category list from rules.py + required extras.

    This is the single source of truth that both prompt construction and
    response validation should use, so the category list and the rules
    never drift out of sync.
    """
    cats = list({cat for _, cat, _ in RULES})
    for extra in _EXTRA_CATEGORIES:
        if extra not in cats:
            cats.append(extra)
    cats.sort()
    return cats


def build_temporal_pattern_block(pattern_summary: Optional[str] = None) -> str:
    """Return the '## Payee history' section for the user prompt.

    *pattern_summary* is the pre-formatted, human-readable summary string
    produced by the caller (e.g. from the payee_temporal_profile module).
    If ``None`` or empty the exact "insufficient data" fallback string is
    returned instead.
    """
    header = "## Payee history\n"
    if pattern_summary:
        return header + pattern_summary
    return header + _INSUFFICIENT_DATA_STRING


def _build_messages(
    description: str,
    memo: Optional[str],
    few_shot_examples: List[Dict[str, str]],
    known_categories: List[str],
    pattern_summary: Optional[str],
) -> List[Dict[str, str]]:
    """Assemble the full message list for the Groq chat completion call."""

    # -- System message -------------------------------------------------------
    system_content = _SYSTEM_PROMPT_TEMPLATE.format(
        known_categories_comma_separated=", ".join(known_categories),
    )
    messages: List[Dict[str, str]] = [
        {"role": "system", "content": system_content},
    ]

    # -- Few-shot examples (up to 5) -----------------------------------------
    user_parts: List[str] = []

    if few_shot_examples:
        example_lines = []
        for ex in few_shot_examples[:5]:
            example_lines.append(f"- \"{ex['description']}\" -> {ex['category']}")
        examples_block = "## Examples\n" + "\n".join(example_lines)
        user_parts.append(examples_block)

    # -- Payee history --------------------------------------------------------
    user_parts.append(build_temporal_pattern_block(pattern_summary))

    # -- Transaction to classify ----------------------------------------------
    txn_block = f"## Transaction to classify\nDescription: {description}"
    if memo:
        txn_block += f"\nMemo/Note: {memo}"
    user_parts.append(txn_block)

    # -- Classification priority instruction ----------------------------------
    if memo and memo.strip():
        priority = (
            "## Classification priority\n"
            "A memo/note is present. If it clearly states a purpose, treat "
            "it as PRIMARY evidence and use the payee history only to "
            "sanity-check. If the memo is vague or uninformative, fall back "
            "to pattern-based inference."
        )
    else:
        priority = (
            "## Classification priority\n"
            "No memo is present. Use the payee payment history as your "
            "PRIMARY evidence for classification. If the history is also "
            "insufficient, return category \"Transfer\" with expense_pattern "
            "\"insufficient_data\"."
        )
    user_parts.append(priority)

    messages.append({"role": "user", "content": "\n\n".join(user_parts)})
    return messages


def _validate_response(
    parsed: Dict[str, Any],
    known_categories: List[str],
) -> Dict[str, Any]:
    """Validate and sanitize a parsed LLM JSON response.

    Always returns a clean dict with exactly four keys:
    category, reasoning, confidence, expense_pattern.
    """
    # -- category -------------------------------------------------------------
    category = parsed.get("category", "Uncategorized")
    if category not in known_categories:
        logger.warning("Model returned invalid category: %s", category)
        category = "Uncategorized"

    # -- expense_pattern ------------------------------------------------------
    expense_pattern = parsed.get("expense_pattern", "insufficient_data")
    if expense_pattern not in VALID_EXPENSE_PATTERNS:
        logger.warning(
            "Model returned invalid expense_pattern: %s — defaulting to "
            "'insufficient_data'", expense_pattern,
        )
        expense_pattern = "insufficient_data"

    # -- confidence -----------------------------------------------------------
    try:
        confidence = float(parsed.get("confidence", 0.0))
        confidence = max(0.0, min(1.0, confidence))
    except (ValueError, TypeError):
        confidence = 0.0

    # -- reasoning (truncate if overly verbose) -------------------------------
    reasoning = str(parsed.get("reasoning", ""))
    if len(reasoning) > _MAX_REASONING_LENGTH:
        reasoning = reasoning[:_MAX_REASONING_LENGTH]

    return {
        "category": category,
        "reasoning": reasoning,
        "confidence": confidence,
        "expense_pattern": expense_pattern,
    }


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------

class LLMFallbackProvider(Protocol):
    def categorize(
        self, 
        description: str, 
        memo: Optional[str], 
        few_shot_examples: List[Dict[str, str]], 
        known_categories: List[str],
        pattern_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Returns {"category": str, "reasoning": str, "confidence": float, "expense_pattern": str}"""
        ...

class RateLimiter:
    """Simple in-memory token bucket rate limiter for RPM and RPD."""
    def __init__(self, rpm_limit: int, rpd_limit: int):
        self.rpm_limit = rpm_limit
        self.rpd_limit = rpd_limit
        
        self.minute_tokens = rpm_limit
        self.day_tokens = rpd_limit
        
        self.last_minute_reset = time.time()
        self.last_day_reset = time.time()

    def acquire(self) -> bool:
        now = time.time()
        
        # Reset minute tokens if a minute has passed
        if now - self.last_minute_reset >= 60:
            self.minute_tokens = self.rpm_limit
            self.last_minute_reset = now
            
        # Reset day tokens if a day has passed (86400 seconds)
        if now - self.last_day_reset >= 86400:
            self.day_tokens = self.rpd_limit
            self.last_day_reset = now
            
        if self.minute_tokens > 0 and self.day_tokens > 0:
            self.minute_tokens -= 1
            self.day_tokens -= 1
            return True
        return False

class GroqFallbackProvider:
    def __init__(self):
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY environment variable is missing or empty.")
            
        self.model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
        
        try:
            rpd_limit = int(os.environ.get("GROQ_DAILY_LIMIT", "13000"))
        except ValueError:
            rpd_limit = 13000
            
        # Groq free tier typical RPM for versatile model is ~30. Using 29 as safety.
        self.rate_limiter = RateLimiter(rpm_limit=29, rpd_limit=rpd_limit)
        self.client = Groq(api_key=api_key)
        self.quota_warned = False
        
    def categorize(
        self, 
        description: str, 
        memo: Optional[str], 
        few_shot_examples: List[Dict[str, str]], 
        known_categories: List[str],
        pattern_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        
        if not self.rate_limiter.acquire():
            if not self.quota_warned:
                logger.warning("Groq rate limit (RPM or RPD) reached. Falling back to Uncategorized.")
                self.quota_warned = True
            return {"category": "Uncategorized", "reasoning": "rate_limit_reached", "confidence": 0.0, "expense_pattern": "one_off"}
            
        # Reset quota warning if tokens acquired
        self.quota_warned = False

        messages = _build_messages(
            description=description,
            memo=memo,
            few_shot_examples=few_shot_examples,
            known_categories=known_categories,
            pattern_summary=pattern_summary,
        )
        
        retries = 0
        max_retries = 2
        
        while retries <= max_retries:
            start_time = time.time()
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    response_format={"type": "json_object"},
                    temperature=0.0
                )
                
                latency = time.time() - start_time
                logger.info(f"Groq LLM call succeeded in {latency:.2f}s")
                
                content = response.choices[0].message.content
                if not content:
                    raise ValueError("Empty response from model")

                # -- Attempt JSON parse; retry once on failure ----------------
                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError:
                    logger.warning("LLM response was not valid JSON, attempting one retry.")
                    # Append a correction message and make one more call
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": _JSON_RETRY_MESSAGE})
                    try:
                        retry_response = self.client.chat.completions.create(
                            model=self.model,
                            messages=messages,
                            response_format={"type": "json_object"},
                            temperature=0.0,
                        )
                        retry_content = retry_response.choices[0].message.content
                        if not retry_content:
                            raise ValueError("Empty retry response from model")
                        parsed = json.loads(retry_content)
                    except (json.JSONDecodeError, ValueError, Exception) as retry_err:
                        logger.error("JSON retry also failed: %s", retry_err)
                        return {
                            "category": "Uncategorized",
                            "reasoning": "llm_parse_error",
                            "confidence": 0.0,
                            "expense_pattern": "insufficient_data",
                        }

                return _validate_response(parsed, known_categories)
                
            except groq.RateLimitError as e:
                # Catch 429
                latency = time.time() - start_time
                if retries < max_retries:
                    retry_after = 1.0 * (2 ** retries) # Default exponential backoff
                    
                    if e.response is not None:
                        # Try to get retry-after header
                        header_val = e.response.headers.get("retry-after")
                        if header_val:
                            try:
                                retry_after = float(header_val)
                            except ValueError:
                                pass
                                
                    logger.info(f"Groq RateLimitError ({latency:.2f}s). Retrying in {retry_after}s...")
                    time.sleep(retry_after)
                    retries += 1
                else:
                    logger.error(f"Groq RateLimitError ({latency:.2f}s) after max retries.")
                    return {"category": "Uncategorized", "reasoning": "llm_error", "confidence": 0.0, "expense_pattern": "one_off"}
                    
            except groq.InternalServerError as e:
                # Catch 503
                latency = time.time() - start_time
                if retries < max_retries:
                    retry_after = 1.0 * (2 ** retries)
                    logger.info(f"Groq InternalServerError ({latency:.2f}s). Retrying in {retry_after}s...")
                    time.sleep(retry_after)
                    retries += 1
                else:
                    logger.error(f"Groq InternalServerError ({latency:.2f}s) after max retries.")
                    return {"category": "Uncategorized", "reasoning": "llm_error", "confidence": 0.0, "expense_pattern": "one_off"}

            except groq.APIConnectionError as e:
                latency = time.time() - start_time
                logger.error(f"Groq APIConnectionError ({latency:.2f}s): {e}")
                return {"category": "Uncategorized", "reasoning": "llm_error", "confidence": 0.0, "expense_pattern": "one_off"}
                
            except Exception as e:
                latency = time.time() - start_time
                logger.error(f"Groq LLM error ({latency:.2f}s): {e}")
                return {"category": "Uncategorized", "reasoning": "llm_error", "confidence": 0.0, "expense_pattern": "one_off"}

def get_llm_fallback_provider() -> LLMFallbackProvider:
    provider_name = os.environ.get("LLM_PROVIDER", "").lower()
    
    if provider_name == "groq":
        return GroqFallbackProvider()
    else:
        raise NotImplementedError(f"LLM Provider '{provider_name}' is not supported.")

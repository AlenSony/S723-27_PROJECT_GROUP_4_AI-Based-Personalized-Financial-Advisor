"""
LLM Gateway — centralised, resilient wrapper around Groq chat completions.

Provides ``call_llm_with_fallback()`` which transparently retries across
multiple Groq models when one hits a rate limit (429/413) or is unavailable.

Features:
  • Per-model cooldown tracking (in-memory) — a model that just failed is
    skipped for its configured cooldown window.
  • Rate-limit header caching — stores ``x-ratelimit-remaining-*`` headers
    from each successful call so the gateway can pre-emptively skip a model
    that is close to exhaustion.
  • Context-window–aware trimming — before trying a smaller-context model the
    payload is proactively trimmed.
  • Tool-support gating — models that don't support tool-calling are skipped
    when tools are in the payload.
  • Capped fallback attempts — at most ``MAX_FALLBACK_ATTEMPTS`` model
    switches per request.
  • Structured logging of every fallback event for observability.
"""

import json
import logging
import os
import time
from functools import wraps
from threading import RLock
from typing import Any, Dict, List, Optional, Tuple

import httpx
import groq
from groq import Groq

from app.config.model_fallback import (
    MAX_FALLBACK_ATTEMPTS,
    get_fallback_chain,
    get_model_spec,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level singletons
# ---------------------------------------------------------------------------

_groq_client: Optional[Groq] = None
_client_lock = RLock()


def _get_groq_client() -> Groq:
    """Lazily initialise a shared Groq client."""
    global _groq_client
    with _client_lock:
        if _groq_client is None:
            api_key = os.environ.get("GROQ_API_KEY")
            if not api_key:
                raise ValueError("GROQ_API_KEY environment variable is not set")
            _groq_client = Groq(api_key=api_key, http_client=httpx.Client())
        return _groq_client


def reset_client() -> None:
    """Force re-creation of the Groq client (useful for tests)."""
    global _groq_client
    with _client_lock:
        _groq_client = None


def validate_models_on_startup() -> None:
    """Check that all configured models exist via the Groq models endpoint."""
    try:
        client = _get_groq_client()
        response = client.models.list()
        available_models = {m.id for m in response.data}
        chain = get_fallback_chain()
        valid_chain = []
        for model_id in chain:
            if model_id not in available_models:
                logger.warning(
                    "STARTUP WARNING: Configured fallback model '%s' was NOT FOUND in "
                    "Groq's active model list. Removing it from fallback chain.",
                    model_id,
                )
            else:
                valid_chain.append(model_id)
        
        if not valid_chain:
            raise RuntimeError("STARTUP ERROR: No valid models remaining in the fallback chain. All configured models are missing from Groq's active list.")
            
        # Update the global chain by setting the environment variable
        os.environ["MODEL_FALLBACK_CHAIN"] = json.dumps(valid_chain)
        logger.info("Validated LLM fallback chain against active Groq models.")
    except Exception as exc:
        if isinstance(exc, RuntimeError) and "STARTUP ERROR" in str(exc):
            raise
        logger.warning(
            "Could not validate models against Groq API on startup: %s", exc
        )


# ---------------------------------------------------------------------------
# Per-model health / cooldown tracker  (in-memory, process-scoped)
# ---------------------------------------------------------------------------

def _locked_health(method):
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return locked


class ModelHealthTracker:
    """Tracks per-model failure timestamps and rate-limit header snapshots."""

    def __init__(self) -> None:
        self._lock = RLock()
        # model_id -> timestamp when cooldown expires
        self._cooldown_until: Dict[str, float] = {}
        # model_id -> {remaining_requests, remaining_tokens, recorded_at}
        self._rate_limit_headers: Dict[str, Dict[str, Any]] = {}
        # model_id -> last successful call timestamp
        self._last_success: Dict[str, float] = {}
        # model_id -> count of consecutive tool_use_failed errors
        self._consecutive_tool_failures: Dict[str, int] = {}

    # -- cooldown management --------------------------------------------------

    @_locked_health
    def mark_failure(self, model_id: str, cooldown_seconds: float) -> None:
        """Put *model_id* into cooldown for *cooldown_seconds*."""
        self._cooldown_until[model_id] = time.time() + cooldown_seconds
        logger.info(
            "Model '%s' entering cooldown for %ds", model_id, cooldown_seconds
        )

    @_locked_health
    def mark_tool_failure(self, model_id: str, base_cooldown: float) -> None:
        """Mark a tool failure, extending cooldown if it happens twice in a row."""
        count = self._consecutive_tool_failures.get(model_id, 0) + 1
        self._consecutive_tool_failures[model_id] = count
        multiplier = 2 if count >= 2 else 1
        self.mark_failure(model_id, base_cooldown * multiplier)

    @_locked_health
    def is_cooling_down(self, model_id: str) -> bool:
        expires = self._cooldown_until.get(model_id, 0)
        if time.time() < expires:
            return True
        # Cooldown expired — clean up
        self._cooldown_until.pop(model_id, None)
        return False

    @_locked_health
    def mark_success(self, model_id: str) -> None:
        """Clear cooldown and record success timestamp."""
        self._cooldown_until.pop(model_id, None)
        self._consecutive_tool_failures.pop(model_id, None)
        self._last_success[model_id] = time.time()

    # -- rate-limit header cache ----------------------------------------------

    @_locked_health
    def record_rate_limit_headers(
        self, model_id: str, headers: Dict[str, str]
    ) -> None:
        """Cache Groq's rate-limit response headers for *model_id*."""
        try:
            remaining_requests = int(
                headers.get("x-ratelimit-remaining-requests", -1)
            )
            remaining_tokens = int(
                headers.get("x-ratelimit-remaining-tokens", -1)
            )
        except (ValueError, TypeError):
            return

        self._rate_limit_headers[model_id] = {
            "remaining_requests": remaining_requests,
            "remaining_tokens": remaining_tokens,
            "recorded_at": time.time(),
        }

    @_locked_health
    def is_near_limit(
        self, model_id: str, min_requests: int = 2, min_tokens: int = 500
    ) -> bool:
        """Return True if cached headers suggest *model_id* is near exhaustion.

        Stale data older than 120 s is ignored (returns False).
        """
        info = self._rate_limit_headers.get(model_id)
        if not info:
            return False
        # Ignore stale snapshots
        if time.time() - info["recorded_at"] > 120:
            return False
        if (
            0 <= info["remaining_requests"] < min_requests
            or 0 <= info["remaining_tokens"] < min_tokens
        ):
            logger.info(
                "Model '%s' near rate limit (remaining requests=%s, tokens=%s)",
                model_id,
                info["remaining_requests"],
                info["remaining_tokens"],
            )
            return True
        return False

    # -- diagnostics ----------------------------------------------------------

    @_locked_health
    def get_status(self) -> Dict[str, Any]:
        """Return a snapshot of all models' health for debugging."""
        now = time.time()
        status: Dict[str, Any] = {}
        for model_id in get_fallback_chain():
            spec = get_model_spec(model_id)
            cooldown_expires = self._cooldown_until.get(model_id, 0)
            headers = self._rate_limit_headers.get(model_id, {})
            status[model_id] = {
                "description": spec.get("description", ""),
                "is_cooling_down": now < cooldown_expires,
                "cooldown_remaining_s": max(0, round(cooldown_expires - now, 1)),
                "cached_remaining_requests": headers.get("remaining_requests"),
                "cached_remaining_tokens": headers.get("remaining_tokens"),
                "last_success": self._last_success.get(model_id),
            }
        return status


# Global singleton
_health_tracker = ModelHealthTracker()


def get_health_tracker() -> ModelHealthTracker:
    """Return the module-level health tracker (for tests / debug endpoint)."""
    return _health_tracker


# ---------------------------------------------------------------------------
# Context trimming helper
# ---------------------------------------------------------------------------

def _estimate_tokens(messages: list, tools: Optional[list] = None) -> int:
    """Lightweight approximation of prompt tokens."""
    payload_str = json.dumps(messages, default=str)
    tokens = len(payload_str) // 4
    if tools:
        tokens += len(json.dumps(tools, default=str)) // 4
    return int(tokens * 1.1)  # 10 % safety margin


def _trim_messages_for_context(
    messages: List[Dict[str, Any]],
    max_tokens: int,
    tools: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Return a copy of *messages* trimmed to fit within *max_tokens*.

    Keeps the system prompt (index 0) and the most recent messages, removing
    from the middle.
    """
    trimmed = list(messages)
    while _estimate_tokens(trimmed, tools) > max_tokens and len(trimmed) > 2:
        trimmed.pop(1)  # Remove oldest non-system message
    return trimmed


def recover_failed_generation(exc: Any) -> Optional[Dict[str, Any]]:
    """Attempt to recover a hallucinated JSON tool call as a valid StructuredResponseModel."""
    try:
        import json
        from app.ml.chat_response_schema import StructuredResponseModel
        
        if not hasattr(exc, 'body') or not isinstance(exc.body, dict):
            return None
            
        err_details = exc.body.get('error', {})
        if err_details.get('code') != 'tool_use_failed':
            return None
            
        failed_gen_str = err_details.get('failed_generation')
        if not failed_gen_str:
            return None
            
        parsed = json.loads(failed_gen_str)
        name = parsed.get("name", "").lower()
        if name not in ("json", "advisor_response"):
            return None
            
        args = parsed.get("arguments", {})
        if isinstance(args, str):
            args = json.loads(args)
            
        validated = StructuredResponseModel(**args)
        return validated.model_dump()
    except Exception as e:
        logger.error(f"Recovery failed due to exception: {e}")
        return None


# ---------------------------------------------------------------------------
# Core fallback function
# ---------------------------------------------------------------------------

def call_llm_with_fallback(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
    *,
    tool_choice: str = "auto",
    temperature: float = 0.2,
    max_tokens: int = 600,
    response_format: Optional[Dict[str, str]] = None,
    preferred_model: Optional[str] = None,
) -> Tuple[Any, str]:
    """Call Groq chat completions with automatic multi-model fallback.

    Parameters
    ----------
    messages : list
        OpenAI-compatible message list.
    tools : list or None
        Tool/function schemas.  If provided, models that don't support
        tool-calling are skipped.
    tool_choice, temperature, max_tokens, response_format
        Standard chat completion parameters.
    preferred_model : str or None
        If given, this model is tried first (before the configured chain).

    Returns
    -------
    (response, model_id) : tuple
        The Groq ChatCompletion response object and the ID of the model
        that actually served the request.

    Raises
    ------
    LLMGatewayError
        If **all** models in the chain fail.
    """
    client = _get_groq_client()
    chain = get_fallback_chain()

    # Optionally prepend the caller's preferred model
    if preferred_model and preferred_model not in chain:
        chain = [preferred_model] + chain
    elif preferred_model and preferred_model in chain:
        # Move to front
        chain = [preferred_model] + [m for m in chain if m != preferred_model]

    tracker = get_health_tracker()
    attempts = 0
    errors: List[Dict[str, Any]] = []

    for model_id in chain:
        if attempts >= MAX_FALLBACK_ATTEMPTS:
            logger.warning(
                "Hit MAX_FALLBACK_ATTEMPTS (%d) — aborting fallback chain",
                MAX_FALLBACK_ATTEMPTS,
            )
            break

        spec = get_model_spec(model_id)

        # ── Gate 1: cooldown check ──────────────────────────────────────
        if tracker.is_cooling_down(model_id):
            logger.info("Skipping '%s' — still in cooldown", model_id)
            continue

        # ── Gate 2: cached rate-limit headers ───────────────────────────
        if tracker.is_near_limit(model_id):
            logger.info("Skipping '%s' — cached headers show near limit", model_id)
            continue

        # ── Gate 3: tool-support check ──────────────────────────────────
        if tools and not spec.get("supports_tools", False):
            logger.info(
                "Skipping '%s' — does not support tool calling", model_id
            )
            continue

        # ── Gate 4: context-window trimming ─────────────────────────────
        ctx_limit = spec.get("context_window", 8192)
        # Reserve room for output tokens
        safe_input_tokens = ctx_limit - max_tokens - 512
        current_messages = _trim_messages_for_context(
            messages, safe_input_tokens, tools
        )

        # ── Build kwargs ────────────────────────────────────────────────
        kwargs: Dict[str, Any] = {
            "model": model_id,
            "messages": current_messages,
            "temperature": temperature,
            "max_tokens": min(max_tokens, spec.get("max_output_tokens", max_tokens)),
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice
        if response_format and spec.get("supports_json_mode", False):
            kwargs["response_format"] = response_format

        # ── Attempt the call ────────────────────────────────────────────
        attempts += 1
        start = time.time()
        try:
            response = client.chat.completions.create(**kwargs)
            latency = time.time() - start

            # Record success + rate-limit headers
            tracker.mark_success(model_id)

            # Try to extract rate-limit headers from the raw HTTP response
            raw_response = getattr(response, "_raw_response", None)
            if raw_response and hasattr(raw_response, "headers"):
                tracker.record_rate_limit_headers(
                    model_id, dict(raw_response.headers)
                )

            logger.info(
                "LLM call succeeded — model='%s', latency=%.2fs",
                model_id,
                latency,
            )
            return response, model_id

        except groq.RateLimitError as exc:
            latency = time.time() - start
            cooldown = spec.get("cooldown_seconds", 60)

            # Try to read retry-after header
            if exc.response is not None:
                retry_after = exc.response.headers.get("retry-after")
                if retry_after:
                    try:
                        cooldown = max(cooldown, float(retry_after))
                    except ValueError:
                        pass

            tracker.mark_failure(model_id, cooldown)
            error_info = {
                "model": model_id,
                "error_type": "RateLimitError",
                "latency": round(latency, 2),
                "cooldown": cooldown,
            }
            errors.append(error_info)
            logger.warning(
                "Model '%s' hit rate limit (%.2fs). Falling back to next model. Error: %s",
                model_id, latency, exc,
            )

        except (groq.InternalServerError, groq.APIConnectionError) as exc:
            # Must be caught BEFORE APIStatusError since InternalServerError
            # is a subclass of APIStatusError
            latency = time.time() - start
            cooldown = spec.get("cooldown_seconds", 60)
            tracker.mark_failure(model_id, cooldown)
            error_info = {
                "model": model_id,
                "error_type": type(exc).__name__,
                "latency": round(latency, 2),
                "cooldown": cooldown,
            }
            errors.append(error_info)
            logger.warning(
                "Model '%s' unavailable (%s, %.2fs). Falling back.",
                model_id, type(exc).__name__, latency,
            )

        except groq.APIStatusError as exc:
            latency = time.time() - start
            status_code = getattr(exc, "status_code", None)
            is_rate_limit = (
                status_code == 413
                or "rate_limit_exceeded" in str(exc).lower()
                or "too large" in str(exc).lower()
            )
            is_model_missing = (
                status_code == 404
                or "model_not_found" in str(exc).lower()
            )
            is_tool_validation_error = (
                status_code == 400
                and "tool call validation failed" in str(exc).lower()
            )
            if is_model_missing:
                # Mark as permanently unavailable for this session
                tracker.mark_failure(model_id, float("inf"))
                error_info = {
                    "model": model_id,
                    "error_type": "ModelNotFound(404)",
                    "latency": round(latency, 2),
                    "cooldown": "inf",
                }
                errors.append(error_info)
                logger.error(
                    "Model '%s' returned 404 Model Not Found. It may be deprecated. "
                    "Skipping permanently for this session.",
                    model_id,
                )
            elif is_rate_limit:
                cooldown = spec.get("cooldown_seconds", 60)
                tracker.mark_failure(model_id, cooldown)
                error_info = {
                    "model": model_id,
                    "error_type": f"APIStatusError({status_code})",
                    "latency": round(latency, 2),
                    "cooldown": cooldown,
                }
                errors.append(error_info)
                logger.warning(
                    "Model '%s' returned status %s (rate-limit-like). "
                    "Falling back. Error: %s",
                    model_id, status_code, exc,
                )
            elif is_tool_validation_error:
                recovered = recover_failed_generation(exc)
                if recovered:
                    logger.warning("Recovered from hallucinated JSON tool call for model '%s'", model_id)
                    tracker.mark_success(model_id)
                    
                    from types import SimpleNamespace
                    msg = SimpleNamespace(
                        content=json.dumps(recovered),
                        tool_calls=None,
                        model_dump=lambda **kw: {"role": "assistant", "content": json.dumps(recovered)}
                    )
                    mock_resp = SimpleNamespace(
                        choices=[SimpleNamespace(message=msg)],
                        model=model_id
                    )
                    return mock_resp, model_id
                
                cooldown = spec.get("cooldown_seconds", 60)
                tracker.mark_tool_failure(model_id, cooldown)
                error_info = {
                    "model": model_id,
                    "error_type": f"ToolValidationError({status_code})",
                    "latency": round(latency, 2),
                    "cooldown": cooldown,
                }
                errors.append(error_info)
                logger.warning(
                    "Model '%s' failed tool validation (hallucinated tool call) and recovery failed. "
                    "Falling back. Error: %s",
                    model_id, exc,
                )
            else:
                # Non-rate-limit API error — might be a bad request, don't
                # bother trying other models with the same payload.
                error_info = {
                    "model": model_id,
                    "error_type": f"APIStatusError({status_code})",
                    "latency": round(latency, 2),
                }
                errors.append(error_info)
                logger.error(
                    "Model '%s' returned non-recoverable APIStatusError(%s): %s",
                    model_id, status_code, exc,
                )
                # Re-raise so the caller can handle (e.g. BadRequestError rescue)
                raise

        except Exception as exc:
            latency = time.time() - start
            error_info = {
                "model": model_id,
                "error_type": type(exc).__name__,
                "latency": round(latency, 2),
            }
            errors.append(error_info)
            logger.error(
                "Unexpected error from model '%s': %s", model_id, exc
            )
            # Re-raise unexpected errors so the caller can handle them
            raise

    # All models exhausted
    logger.error(
        "ALL models in fallback chain failed. Errors: %s",
        json.dumps(errors, default=str),
    )
    raise LLMGatewayError(
        "All LLM models in the fallback chain are currently unavailable.",
        errors=errors,
    )


# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------

class LLMGatewayError(Exception):
    """Raised when every model in the fallback chain fails."""

    def __init__(self, message: str, errors: Optional[List[Dict[str, Any]]] = None):
        super().__init__(message)
        self.errors = errors or []

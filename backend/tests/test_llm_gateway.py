"""
Tests for the multi-model LLM fallback gateway.

Covers:
  • Primary model success (no fallback needed)
  • Primary 429 → secondary succeeds
  • Primary 413 (rate-limit-like) → secondary succeeds
  • Cooldown logic: failed model is skipped within cooldown window
  • Cooldown expiry: model is retried after window passes
  • All models fail → LLMGatewayError raised
  • Tool-support gating: model without tool support is skipped
  • Context trimming for smaller context windows
  • Rate-limit header caching and near-limit skipping
  • MAX_FALLBACK_ATTEMPTS cap
  • Model fallback chain configuration (env override)
"""

import json
import os
import time
import types
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

# We need to set the API key before importing the gateway
os.environ.setdefault("GROQ_API_KEY", "test-key-for-unit-tests")

from app.config.model_fallback import (
    MODEL_SPECS,
    MAX_FALLBACK_ATTEMPTS,
    get_fallback_chain,
    get_model_spec,
)
from app.services.llm_gateway import (
    LLMGatewayError,
    ModelHealthTracker,
    call_llm_with_fallback,
    get_health_tracker,
    reset_client,
    _estimate_tokens,
    _trim_messages_for_context,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_fake_response(content="Hello!", model="test-model"):
    """Create a minimal mock that quacks like a Groq ChatCompletion."""
    msg = MagicMock()
    msg.content = content
    msg.tool_calls = None
    msg.model_dump.return_value = {"role": "assistant", "content": content}

    choice = MagicMock()
    choice.message = msg

    resp = MagicMock()
    resp.choices = [choice]
    resp.model = model
    # No raw response by default
    resp._raw_response = None
    return resp


def _make_rate_limit_error(status_code=429, retry_after=None):
    """Create a mock groq.RateLimitError."""
    import groq

    response = MagicMock()
    response.status_code = status_code
    response.headers = {}
    if retry_after:
        response.headers["retry-after"] = str(retry_after)

    body = {"error": {"message": "Rate limit exceeded", "type": "tokens", "code": "rate_limit_exceeded"}}

    err = groq.RateLimitError(
        message="Rate limit exceeded",
        response=response,
        body=body,
    )
    return err


def _make_api_status_error(status_code=413):
    """Create a mock groq.APIStatusError with a given status code."""
    import groq

    response = MagicMock()
    response.status_code = status_code
    response.headers = {}

    body = {"error": {"message": "Request too large", "type": "invalid_request_error"}}

    err = groq.APIStatusError(
        message="Request too large",
        response=response,
        body=body,
    )
    err.status_code = status_code
    return err


def _make_tool_validation_error(failed_generation=None):
    """Create a mock groq.APIStatusError representing a tool validation failure."""
    import groq

    response = MagicMock()
    response.status_code = 400
    response.headers = {}

    err_dict = {
        "message": "Tool call validation failed: attempted to call tool 'JSON' which was not in request.tools",
        "type": "invalid_request_error",
        "code": "tool_use_failed"
    }
    if failed_generation:
        err_dict["failed_generation"] = failed_generation

    body = {"error": err_dict}

    err = groq.APIStatusError(
        message="Tool call validation failed",
        response=response,
        body=body,
    )
    err.status_code = 400
    return err


def _make_internal_server_error():
    """Create a mock groq.InternalServerError."""
    import groq

    response = MagicMock()
    response.status_code = 503

    err = groq.InternalServerError(
        message="Service unavailable",
        response=response,
        body=None,
    )
    return err


SIMPLE_MESSAGES = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello"},
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_health_tracker():
    """Reset the global health tracker before each test."""
    tracker = get_health_tracker()
    tracker._cooldown_until.clear()
    tracker._rate_limit_headers.clear()
    tracker._last_success.clear()
    reset_client()
    yield


@pytest.fixture
def mock_groq_client():
    """Patch the Groq client so no real API calls are made."""
    mock_client = MagicMock()
    with patch("app.services.llm_gateway._get_groq_client", return_value=mock_client):
        yield mock_client


# ---------------------------------------------------------------------------
# Test: Model Fallback Config
# ---------------------------------------------------------------------------

class TestModelFallbackConfig:
    def test_default_chain_has_expected_models(self):
        chain = get_fallback_chain()
        assert len(chain) >= 2
        assert "openai/gpt-oss-120b" in chain
        assert "openai/gpt-oss-20b" in chain

    def test_all_chain_models_have_specs(self):
        chain = get_fallback_chain()
        for model_id in chain:
            spec = get_model_spec(model_id)
            assert "context_window" in spec
            assert "supports_tools" in spec

    def test_env_override_chain(self):
        custom = '["openai/gpt-oss-20b", "openai/gpt-oss-120b"]'
        with patch.dict(os.environ, {"MODEL_FALLBACK_CHAIN": custom}):
            chain = get_fallback_chain()
            assert chain == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]

    def test_env_override_invalid_json(self):
        with patch.dict(os.environ, {"MODEL_FALLBACK_CHAIN": "not-json"}):
            chain = get_fallback_chain()
            # Should fall back to defaults
            assert len(chain) >= 2

    def test_env_override_unknown_models_skipped(self):
        custom = '["openai/gpt-oss-120b", "nonexistent-model"]'
        with patch.dict(os.environ, {"MODEL_FALLBACK_CHAIN": custom}):
            chain = get_fallback_chain()
            assert "nonexistent-model" not in chain
            assert "openai/gpt-oss-120b" in chain

    def test_unknown_model_gets_conservative_spec(self):
        spec = get_model_spec("totally-unknown-model")
        assert spec["context_window"] == 8192
        assert spec["supports_tools"] is False


# ---------------------------------------------------------------------------
# Test: ModelHealthTracker
# ---------------------------------------------------------------------------

class TestModelHealthTracker:
    def test_cooldown_marks_and_checks(self):
        tracker = ModelHealthTracker()
        tracker.mark_failure("model-a", cooldown_seconds=60)
        assert tracker.is_cooling_down("model-a")

    def test_cooldown_expires(self):
        tracker = ModelHealthTracker()
        tracker.mark_failure("model-a", cooldown_seconds=0.01)
        time.sleep(0.02)
        assert not tracker.is_cooling_down("model-a")

    def test_mark_success_clears_cooldown(self):
        tracker = ModelHealthTracker()
        tracker.mark_failure("model-a", cooldown_seconds=300)
        assert tracker.is_cooling_down("model-a")
        tracker.mark_success("model-a")
        assert not tracker.is_cooling_down("model-a")

    def test_rate_limit_header_caching(self):
        tracker = ModelHealthTracker()
        tracker.record_rate_limit_headers("model-a", {
            "x-ratelimit-remaining-requests": "1",
            "x-ratelimit-remaining-tokens": "100",
        })
        assert tracker.is_near_limit("model-a")

    def test_stale_headers_ignored(self):
        tracker = ModelHealthTracker()
        tracker.record_rate_limit_headers("model-a", {
            "x-ratelimit-remaining-requests": "0",
            "x-ratelimit-remaining-tokens": "0",
        })
        # Manually age the record
        tracker._rate_limit_headers["model-a"]["recorded_at"] = time.time() - 200
        assert not tracker.is_near_limit("model-a")

    def test_no_header_data_not_near_limit(self):
        tracker = ModelHealthTracker()
        assert not tracker.is_near_limit("model-never-seen")

    def test_get_status_returns_all_models(self):
        tracker = ModelHealthTracker()
        status = tracker.get_status()
        chain = get_fallback_chain()
        for model_id in chain:
            assert model_id in status


# ---------------------------------------------------------------------------
# Test: Token estimation and trimming
# ---------------------------------------------------------------------------

class TestTokenEstimation:
    def test_estimate_tokens_non_zero(self):
        tokens = _estimate_tokens(SIMPLE_MESSAGES)
        assert tokens > 0

    def test_estimate_with_tools(self):
        tools = [{"type": "function", "function": {"name": "test", "parameters": {}}}]
        with_tools = _estimate_tokens(SIMPLE_MESSAGES, tools)
        without_tools = _estimate_tokens(SIMPLE_MESSAGES)
        assert with_tools > without_tools

    def test_trim_preserves_system_prompt(self):
        long_messages = [
            {"role": "system", "content": "System"},
        ] + [{"role": "user", "content": "x" * 1000} for _ in range(20)]

        trimmed = _trim_messages_for_context(long_messages, max_tokens=500)
        assert trimmed[0]["role"] == "system"
        assert len(trimmed) < len(long_messages)


# ---------------------------------------------------------------------------
# Test: Primary success (no fallback needed)
# ---------------------------------------------------------------------------

class TestPrimarySuccess:
    def test_first_model_succeeds(self, mock_groq_client):
        fake_resp = _make_fake_response("Success!")
        mock_groq_client.chat.completions.create.return_value = fake_resp

        response, model_id = call_llm_with_fallback(SIMPLE_MESSAGES)

        assert response.choices[0].message.content == "Success!"
        assert model_id in get_fallback_chain()
        mock_groq_client.chat.completions.create.assert_called_once()

    def test_preferred_model_used_first(self, mock_groq_client):
        fake_resp = _make_fake_response("OK")
        mock_groq_client.chat.completions.create.return_value = fake_resp

        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.1-8b-instant"
        )

        call_kwargs = mock_groq_client.chat.completions.create.call_args
        assert call_kwargs.kwargs["model"] == "llama-3.1-8b-instant"


# ---------------------------------------------------------------------------
# Test: Fallback on rate limit (429)
# ---------------------------------------------------------------------------

class TestFallbackOn429:
    def test_primary_429_secondary_succeeds(self, mock_groq_client):
        """Primary model returns 429 → gateway falls back → secondary succeeds."""
        rate_limit_err = _make_rate_limit_error()
        success_resp = _make_fake_response("Fallback worked!")

        mock_groq_client.chat.completions.create.side_effect = [
            rate_limit_err,
            success_resp,
        ]

        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        assert response.choices[0].message.content == "Fallback worked!"
        # Should have been called twice (primary failed, secondary succeeded)
        assert mock_groq_client.chat.completions.create.call_count == 2

    def test_primary_429_marks_cooldown(self, mock_groq_client):
        """After a 429, the failed model should be in cooldown."""
        rate_limit_err = _make_rate_limit_error()
        success_resp = _make_fake_response("OK")

        mock_groq_client.chat.completions.create.side_effect = [
            rate_limit_err,
            success_resp,
        ]

        call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        tracker = get_health_tracker()
        assert tracker.is_cooling_down("llama-3.3-70b-versatile")


# ---------------------------------------------------------------------------
# Test: Fallback on 413
# ---------------------------------------------------------------------------

class TestFallbackOn413:
    def test_primary_413_secondary_succeeds(self, mock_groq_client):
        """Primary model returns 413 (rate-limit-like) → falls back."""
        status_err = _make_api_status_error(413)
        success_resp = _make_fake_response("413 fallback!")

        mock_groq_client.chat.completions.create.side_effect = [
            status_err,
            success_resp,
        ]

        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        assert response.choices[0].message.content == "413 fallback!"


# ---------------------------------------------------------------------------
# Test: Fallback on InternalServerError / connection error
# ---------------------------------------------------------------------------

class TestFallbackOnServerError:
    def test_primary_503_secondary_succeeds(self, mock_groq_client):
        server_err = _make_internal_server_error()
        success_resp = _make_fake_response("Recovered!")

        mock_groq_client.chat.completions.create.side_effect = [
            server_err,
            success_resp,
        ]

        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        assert response.choices[0].message.content == "Recovered!"


# ---------------------------------------------------------------------------
# Test: Fallback on Tool Validation Error (400)
# ---------------------------------------------------------------------------

class TestFallbackOnToolValidationError:
    def test_primary_400_tool_validation_secondary_succeeds(self, mock_groq_client):
        """Primary model hallucinates tool call in JSON mode (400) without valid payload → falls back."""
        validation_err = _make_tool_validation_error(failed_generation="not json")
        success_resp = _make_fake_response("Tool Validation Fallback worked!")

        mock_groq_client.chat.completions.create.side_effect = [
            validation_err,
            success_resp,
        ]

        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        assert response.choices[0].message.content == "Tool Validation Fallback worked!"
        assert mock_groq_client.chat.completions.create.call_count == 2

    def test_primary_400_tool_validation_recovers(self, mock_groq_client):
        """Primary model hallucinates tool call in JSON mode (400) with valid payload → recovers."""
        payload = {
            "name": "JSON",
            "arguments": {
                "summary": "Recovered summary!",
                "key_figures": [],
                "suggested_actions": [],
                "follow_up_questions": [],
                "disclaimer_required": False,
                "insufficient_data_note": None
            }
        }
        validation_err = _make_tool_validation_error(failed_generation=json.dumps(payload))
        
        mock_groq_client.chat.completions.create.side_effect = [validation_err]
        
        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )
        
        content = json.loads(response.choices[0].message.content)
        assert content["summary"] == "Recovered summary!"
        assert mock_groq_client.chat.completions.create.call_count == 1


# ---------------------------------------------------------------------------
# Test: Cooldown logic
# ---------------------------------------------------------------------------

class TestCooldownLogic:
    def test_cooled_down_model_skipped(self, mock_groq_client):
        """A model in cooldown should be skipped on subsequent calls."""
        tracker = get_health_tracker()
        # Pre-mark the primary model as cooling down
        tracker.mark_failure("llama-3.3-70b-versatile", cooldown_seconds=300)

        success_resp = _make_fake_response("Skipped cooldown!")
        mock_groq_client.chat.completions.create.return_value = success_resp

        response, model_id = call_llm_with_fallback(SIMPLE_MESSAGES)

        # The primary was skipped, so the model used should be different
        assert model_id != "llama-3.3-70b-versatile"

    def test_cooldown_expiry_allows_retry(self, mock_groq_client):
        """After cooldown expires, the model should be tried again."""
        tracker = get_health_tracker()
        # Mark with tiny cooldown
        tracker.mark_failure("llama-3.3-70b-versatile", cooldown_seconds=0.01)
        time.sleep(0.02)

        success_resp = _make_fake_response("Retried!")
        mock_groq_client.chat.completions.create.return_value = success_resp

        response, model_id = call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        # Should have tried the primary again since cooldown expired
        call_kwargs = mock_groq_client.chat.completions.create.call_args
        assert call_kwargs.kwargs["model"] == "llama-3.3-70b-versatile"


# ---------------------------------------------------------------------------
# Test: All models fail
# ---------------------------------------------------------------------------

class TestAllModelsFail:
    def test_all_fail_raises_gateway_error(self, mock_groq_client):
        """When every model in the chain fails, LLMGatewayError is raised."""
        rate_limit_err = _make_rate_limit_error()
        mock_groq_client.chat.completions.create.side_effect = rate_limit_err

        with pytest.raises(LLMGatewayError) as exc_info:
            call_llm_with_fallback(SIMPLE_MESSAGES)

        assert "All LLM models" in str(exc_info.value)
        assert len(exc_info.value.errors) > 0

    def test_all_fail_errors_have_model_info(self, mock_groq_client):
        """Error list should contain details about each failed model."""
        rate_limit_err = _make_rate_limit_error()
        mock_groq_client.chat.completions.create.side_effect = rate_limit_err

        with pytest.raises(LLMGatewayError) as exc_info:
            call_llm_with_fallback(SIMPLE_MESSAGES)

        for error in exc_info.value.errors:
            assert "model" in error
            assert "error_type" in error


# ---------------------------------------------------------------------------
# Test: MAX_FALLBACK_ATTEMPTS cap
# ---------------------------------------------------------------------------

class TestFallbackCap:
    def test_max_attempts_capped(self, mock_groq_client):
        """Should not try more than MAX_FALLBACK_ATTEMPTS models."""
        rate_limit_err = _make_rate_limit_error()
        mock_groq_client.chat.completions.create.side_effect = rate_limit_err

        with pytest.raises(LLMGatewayError) as exc_info:
            call_llm_with_fallback(SIMPLE_MESSAGES)

        # Should have at most MAX_FALLBACK_ATTEMPTS errors
        assert len(exc_info.value.errors) <= MAX_FALLBACK_ATTEMPTS


# ---------------------------------------------------------------------------
# Test: Tool-support gating
# ---------------------------------------------------------------------------

class TestToolSupportGating:
    def test_model_without_tool_support_skipped(self, mock_groq_client):
        """Models that don't support tools should be skipped when tools are passed."""
        tools = [{"type": "function", "function": {"name": "test_tool", "parameters": {}}}]
        success_resp = _make_fake_response("Tool call OK")
        mock_groq_client.chat.completions.create.return_value = success_resp

        # Temporarily make the first model not support tools
        original_spec = MODEL_SPECS.get("llama-3.3-70b-versatile", {}).copy()
        with patch.dict(MODEL_SPECS, {
            "llama-3.3-70b-versatile": {**original_spec, "supports_tools": False}
        }):
            response, model_id = call_llm_with_fallback(SIMPLE_MESSAGES, tools=tools)

        # It should have skipped the first model
        assert model_id != "llama-3.3-70b-versatile"


# ---------------------------------------------------------------------------
# Test: Rate-limit header near-limit skipping
# ---------------------------------------------------------------------------

class TestNearLimitSkipping:
    def test_near_limit_model_skipped(self, mock_groq_client):
        """Model with cached near-limit headers should be skipped."""
        tracker = get_health_tracker()
        tracker.record_rate_limit_headers("llama-3.3-70b-versatile", {
            "x-ratelimit-remaining-requests": "0",
            "x-ratelimit-remaining-tokens": "100",
        })

        success_resp = _make_fake_response("Alternative model!")
        mock_groq_client.chat.completions.create.return_value = success_resp

        response, model_id = call_llm_with_fallback(SIMPLE_MESSAGES)

        assert model_id != "llama-3.3-70b-versatile"


# ---------------------------------------------------------------------------
# Test: Success resets cooldown
# ---------------------------------------------------------------------------

class TestSuccessResetsState:
    def test_success_clears_cooldown(self, mock_groq_client):
        tracker = get_health_tracker()
        tracker.mark_failure("llama-3.3-70b-versatile", cooldown_seconds=0.01)
        time.sleep(0.02)  # let cooldown expire so it's actually tried

        success_resp = _make_fake_response("Back up!")
        mock_groq_client.chat.completions.create.return_value = success_resp

        call_llm_with_fallback(
            SIMPLE_MESSAGES, preferred_model="llama-3.3-70b-versatile"
        )

        assert not tracker.is_cooling_down("llama-3.3-70b-versatile")
        assert tracker._last_success.get("llama-3.3-70b-versatile") is not None

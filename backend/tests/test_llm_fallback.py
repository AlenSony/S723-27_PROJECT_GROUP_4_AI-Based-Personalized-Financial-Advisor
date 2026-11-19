import pytest
from unittest.mock import Mock, patch, call
from app.ml.llm_fallback import (
    GroqFallbackProvider,
    RateLimiter,
    get_known_categories,
    build_temporal_pattern_block,
    VALID_EXPENSE_PATTERNS,
    _build_messages,
    _validate_response,
    _INSUFFICIENT_DATA_STRING,
)
from app.ml.rules import RULES
import groq
import json
import os


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test_key")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_DAILY_LIMIT", "10")
    
@pytest.fixture
def provider():
    # Make rate limits high enough so they don't trip in normal tests
    p = GroqFallbackProvider()
    p.rate_limiter = RateLimiter(100, 100)
    return p

@pytest.fixture
def known_categories():
    return get_known_categories()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def create_mock_response(
    category="Food & Delivery",
    reasoning="test",
    confidence=0.9,
    expense_pattern="daily_routine",
):
    mock_choice = Mock()
    mock_choice.message.content = json.dumps({
        "category": category,
        "reasoning": reasoning,
        "confidence": confidence,
        "expense_pattern": expense_pattern,
    })
    mock_resp = Mock()
    mock_resp.choices = [mock_choice]
    return mock_resp


def create_raw_mock_response(content_str: str):
    """Create a mock response with an arbitrary raw content string."""
    mock_choice = Mock()
    mock_choice.message.content = content_str
    mock_resp = Mock()
    mock_resp.choices = [mock_choice]
    return mock_resp


@pytest.mark.parametrize(("evidence", "confidence", "expected"), [
    ("lunch contribution", 0.95, "Food & Delivery"),
    ("recurs at lunchtime", 0.95, "Transfer"),
    ("lunch contribution", 0.5, "Transfer"),
])
def test_upi_fallback_requires_memo_evidence(provider, known_categories, evidence, confidence, expected):
    payload = json.dumps({"category": "Food & Delivery", "confidence": confidence, "evidence": evidence})
    gateway_response = create_raw_mock_response(payload)
    with patch("app.services.llm_gateway.call_llm_with_fallback",
               return_value=(gateway_response, "test-model")) as gateway:
        result = provider.categorize(
            description="private-payee@bank",
            memo="lunch contribution",
            few_shot_examples=[],
            known_categories=known_categories,
            pattern_summary="private payee history",
            upi_debit=True,
        )
    assert result["category"] == expected
    assert json.loads(gateway.call_args.kwargs["messages"][-1]["content"]) == {"memo": "lunch contribution"}
    assert "private" not in str(gateway.call_args.kwargs["messages"])


# ---------------------------------------------------------------------------
# Test: get_known_categories — single source of truth
# ---------------------------------------------------------------------------

class TestGetKnownCategories:
    def test_categories_include_all_rule_categories(self):
        """Every category from rules.py RULES must appear in get_known_categories()."""
        rule_cats = {cat for _, cat, *_ in RULES}
        known = set(get_known_categories())
        assert rule_cats.issubset(known), (
            f"Categories in RULES but missing from get_known_categories(): "
            f"{rule_cats - known}"
        )

    def test_categories_include_required_extras(self):
        known = get_known_categories()
        for extra in ("Salary/Income", "Transfer", "Uncategorized"):
            assert extra in known, f"Required extra category '{extra}' missing"

    def test_categories_not_hardcoded_divergence(self):
        """If a new rule category is added to RULES, get_known_categories()
        must automatically pick it up without editing llm_fallback.py."""
        rule_cats = {cat for _, cat, *_ in RULES}
        known = set(get_known_categories())
        # known may have extras, but rule_cats must be a strict subset
        assert rule_cats <= known

    def test_categories_sorted(self):
        cats = get_known_categories()
        assert cats == sorted(cats)


# ---------------------------------------------------------------------------
# Test: build_temporal_pattern_block
# ---------------------------------------------------------------------------

class TestBuildTemporalPatternBlock:
    def test_with_pattern_summary(self):
        summary = (
            "Payee payment history: 23 payments over 12 weeks "
            "(from 2026-01-15 to 2026-04-10)."
        )
        block = build_temporal_pattern_block(summary)
        assert block.startswith("## Payee history\n")
        assert summary in block

    def test_without_pattern_summary_none(self):
        block = build_temporal_pattern_block(None)
        assert "## Payee history" in block
        assert _INSUFFICIENT_DATA_STRING in block

    def test_without_pattern_summary_empty(self):
        block = build_temporal_pattern_block("")
        assert _INSUFFICIENT_DATA_STRING in block

    def test_insufficient_data_exact_string(self):
        block = build_temporal_pattern_block(None)
        assert "fewer than 5 prior occurrences" in block
        assert "pattern-based inference not available" in block


# ---------------------------------------------------------------------------
# Test: _build_messages — prompt structure
# ---------------------------------------------------------------------------

class TestBuildMessages:
    def test_system_message_contains_categories(self, known_categories):
        msgs = _build_messages("test", None, [], known_categories, None)
        system = msgs[0]["content"]
        for cat in known_categories:
            assert cat in system

    def test_few_shot_examples_section(self, known_categories):
        examples = [
            {"description": "Swiggy order", "category": "Food & Delivery"},
            {"description": "Amazon purchase", "category": "Shopping"},
        ]
        msgs = _build_messages("test", None, examples, known_categories, None)
        user_msg = msgs[1]["content"]
        assert "## Examples" in user_msg
        assert "Swiggy order" in user_msg
        assert "Amazon purchase" in user_msg

    def test_few_shot_capped_at_five(self, known_categories):
        examples = [
            {"description": f"desc_{i}", "category": "Shopping"}
            for i in range(10)
        ]
        msgs = _build_messages("test", None, examples, known_categories, None)
        user_msg = msgs[1]["content"]
        assert "desc_4" in user_msg
        assert "desc_5" not in user_msg

    def test_payee_history_section_with_pattern(self, known_categories):
        pattern = "23 payments over 12 weeks"
        msgs = _build_messages("test", None, [], known_categories, pattern)
        user_msg = msgs[1]["content"]
        assert "## Payee history" in user_msg
        assert "23 payments over 12 weeks" in user_msg

    def test_payee_history_section_without_pattern(self, known_categories):
        msgs = _build_messages("test", None, [], known_categories, None)
        user_msg = msgs[1]["content"]
        assert "## Payee history" in user_msg
        assert _INSUFFICIENT_DATA_STRING in user_msg

    def test_transaction_section(self, known_categories):
        msgs = _build_messages("UPI/ravi@okaxis", "rent payment", [], known_categories, None)
        user_msg = msgs[1]["content"]
        assert "## Transaction to classify" in user_msg
        assert "UPI/ravi@okaxis" in user_msg
        assert "Memo/Note: rent payment" in user_msg

    def test_classification_priority_no_memo(self, known_categories):
        msgs = _build_messages("test", None, [], known_categories, None)
        user_msg = msgs[1]["content"]
        assert "## Classification priority" in user_msg
        assert "PRIMARY evidence" in user_msg

    def test_classification_priority_with_memo(self, known_categories):
        msgs = _build_messages("test", "rent payment", [], known_categories, None)
        user_msg = msgs[1]["content"]
        assert "## Classification priority" in user_msg
        assert "sanity-check" in user_msg


# ---------------------------------------------------------------------------
# Test: _validate_response
# ---------------------------------------------------------------------------

class TestValidateResponse:
    def test_valid_response(self, known_categories):
        parsed = {
            "category": "Food & Delivery",
            "reasoning": "Frequent meal-time payments",
            "confidence": 0.85,
            "expense_pattern": "daily_routine",
        }
        result = _validate_response(parsed, known_categories)
        assert result["category"] == "Food & Delivery"
        assert result["confidence"] == 0.85
        assert result["expense_pattern"] == "daily_routine"
        assert result["reasoning"] == "Frequent meal-time payments"

    def test_invalid_category(self, known_categories):
        parsed = {"category": "AlienCategory", "confidence": 0.5}
        result = _validate_response(parsed, known_categories)
        assert result["category"] == "Uncategorized"

    def test_invalid_expense_pattern_defaults_to_insufficient_data(self, known_categories):
        parsed = {
            "category": "Transfer",
            "expense_pattern": "bogus_pattern",
            "confidence": 0.5,
        }
        result = _validate_response(parsed, known_categories)
        assert result["expense_pattern"] == "insufficient_data"

    def test_missing_expense_pattern_defaults_to_insufficient_data(self, known_categories):
        parsed = {"category": "Transfer", "confidence": 0.5}
        result = _validate_response(parsed, known_categories)
        assert result["expense_pattern"] == "insufficient_data"

    def test_confidence_clamped_above_one(self, known_categories):
        parsed = {"category": "Transfer", "confidence": 1.5}
        result = _validate_response(parsed, known_categories)
        assert result["confidence"] == 1.0

    def test_confidence_clamped_below_zero(self, known_categories):
        parsed = {"category": "Transfer", "confidence": -0.3}
        result = _validate_response(parsed, known_categories)
        assert result["confidence"] == 0.0

    def test_confidence_non_numeric_defaults_to_zero(self, known_categories):
        parsed = {"category": "Transfer", "confidence": "not_a_number"}
        result = _validate_response(parsed, known_categories)
        assert result["confidence"] == 0.0

    def test_reasoning_truncated_to_300_chars(self, known_categories):
        long_reasoning = "A" * 500
        parsed = {
            "category": "Transfer",
            "reasoning": long_reasoning,
            "confidence": 0.5,
            "expense_pattern": "one_off",
        }
        result = _validate_response(parsed, known_categories)
        assert len(result["reasoning"]) == 300

    def test_reasoning_under_limit_kept(self, known_categories):
        short = "Short reasoning."
        parsed = {"category": "Transfer", "reasoning": short}
        result = _validate_response(parsed, known_categories)
        assert result["reasoning"] == short


# ---------------------------------------------------------------------------
# Test: GroqFallbackProvider.categorize — integration with mocked API
# ---------------------------------------------------------------------------

class TestGroqFallbackCategorize:
    """Tests for GroqFallbackProvider.categorize with mocked LLM gateway."""

    def test_successful_categorization(self, provider, known_categories):
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(), "openai/gpt-oss-120b"),
        ) as mock_call:
            res = provider.categorize(
                description="Swiggy Order",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            assert res["category"] == "Food & Delivery"
            assert res["confidence"] == 0.9
            assert res["reasoning"] == "test"
            assert res["expense_pattern"] == "daily_routine"
            mock_call.assert_called_once()

    def test_invalid_category_fallback(self, provider, known_categories):
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(category="AlienCategory"), "test-model"),
        ):
            res = provider.categorize(
                description="Swiggy Order",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            assert res["category"] == "Uncategorized"

    def test_prompt_includes_temporal_pattern_block(self, provider, known_categories):
        """When a pattern_summary is supplied, the user message must contain it."""
        pattern = (
            "Payee payment history: 23 payments over 12 weeks "
            "(from 2026-01-15 to 2026-04-10).\n"
            "Time-of-day distribution: evening accounts for 65% of payments.\n"
            "Amount consistency: low variance, average amount 250.00 INR."
        )
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(), "test-model"),
        ) as mock_call:
            provider.categorize(
                description="UPI/ravi@okaxis",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
                pattern_summary=pattern,
            )
            sent_messages = mock_call.call_args[1].get("messages") or mock_call.call_args[0][0]
            # The user message is the last message
            user_msg = sent_messages[-1]["content"]
            assert "## Payee history" in user_msg
            assert "23 payments over 12 weeks" in user_msg

    def test_prompt_includes_insufficient_data_when_no_profile(self, provider, known_categories):
        """When pattern_summary is None, the exact insufficient data string must appear."""
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(), "test-model"),
        ) as mock_call:
            provider.categorize(
                description="UPI/ravi@okaxis",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
                pattern_summary=None,
            )
            sent_messages = mock_call.call_args[1].get("messages") or mock_call.call_args[0][0]
            user_msg = sent_messages[-1]["content"]
            assert _INSUFFICIENT_DATA_STRING in user_msg

    def test_malformed_json_triggers_one_retry_then_fallback(self, provider, known_categories):
        """Malformed JSON -> exactly one retry -> if retry also fails, fallback."""
        bad_resp_1 = create_raw_mock_response("{ malformed json")
        bad_resp_2 = create_raw_mock_response("still not json {{{")

        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            side_effect=[
                (bad_resp_1, "test-model"),
                (bad_resp_2, "test-model"),
            ],
        ) as mock_call:
            res = provider.categorize(
                description="Swiggy Order",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            # Exactly 2 API calls: original + 1 JSON retry
            assert mock_call.call_count == 2
            assert res["category"] == "Uncategorized"
            assert res["reasoning"] == "llm_parse_error"
            assert res["expense_pattern"] == "insufficient_data"
            assert res["confidence"] == 0.0

    def test_malformed_json_retry_succeeds(self, provider, known_categories):
        """First response is bad JSON, second is valid -> success."""
        bad_resp = create_raw_mock_response("not json")
        good_resp = create_mock_response(
            category="Food & Delivery",
            reasoning="retry success",
            confidence=0.8,
            expense_pattern="daily_routine",
        )

        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            side_effect=[
                (bad_resp, "test-model"),
                (good_resp, "test-model"),
            ],
        ) as mock_call:
            res = provider.categorize(
                description="Swiggy Order",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            assert mock_call.call_count == 2
            assert res["category"] == "Food & Delivery"
            assert res["reasoning"] == "retry success"

    def test_invalid_expense_pattern_defaults(self, provider, known_categories):
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(expense_pattern="bogus"), "test-model"),
        ):
            res = provider.categorize(
                description="Test",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            assert res["expense_pattern"] == "insufficient_data"

    def test_all_valid_expense_patterns_accepted(self, provider, known_categories):
        for pattern in VALID_EXPENSE_PATTERNS:
            with patch(
                "app.services.llm_gateway.call_llm_with_fallback",
                return_value=(create_mock_response(expense_pattern=pattern), "test-model"),
            ):
                res = provider.categorize(
                    description="Test",
                    memo=None,
                    few_shot_examples=[],
                    known_categories=known_categories,
                )
                assert res["expense_pattern"] == pattern

    def test_reasoning_truncated_in_full_flow(self, provider, known_categories):
        long_reason = "X" * 500
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(reasoning=long_reason), "test-model"),
        ):
            res = provider.categorize(
                description="Test",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            assert len(res["reasoning"]) == 300

    def test_confidence_clamped_in_full_flow(self, provider, known_categories):
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(confidence=2.5), "test-model"),
        ):
            res = provider.categorize(
                description="Test",
                memo=None,
                few_shot_examples=[],
                known_categories=known_categories,
            )
            assert res["confidence"] == 1.0

    def test_network_timeout_error(self, provider, known_categories):
        """Gateway exceptions are caught and return graceful fallback."""
        from app.services.llm_gateway import LLMGatewayError
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            side_effect=LLMGatewayError("All models failed"),
        ):
            res = provider.categorize("Test", None, [], known_categories)
            assert res["category"] == "Uncategorized"
            assert res["reasoning"] == "llm_error"

    def test_rate_limit_handled_by_gateway(self, provider, known_categories):
        """Rate limits are now handled by the gateway transparently.
        If the gateway succeeds via fallback, the categorizer gets the result."""
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
            return_value=(create_mock_response(), "openai/gpt-oss-20b"),
        ):
            res = provider.categorize("Test", None, [], known_categories)
            assert res["category"] == "Food & Delivery"

    def test_daily_quota_limit(self, provider, known_categories):
        provider.rate_limiter = RateLimiter(rpm_limit=100, rpd_limit=0)  # Exhausted
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
        ) as mock_call:
            res = provider.categorize("Test", None, [], known_categories)
            assert res["category"] == "Uncategorized"
            assert res["reasoning"] == "rate_limit_reached"
            mock_call.assert_not_called()

    def test_rpm_limit(self, provider, known_categories):
        provider.rate_limiter = RateLimiter(rpm_limit=0, rpd_limit=100)  # Exhausted
        with patch(
            "app.services.llm_gateway.call_llm_with_fallback",
        ) as mock_call:
            res = provider.categorize("Test", None, [], known_categories)
            assert res["category"] == "Uncategorized"
            assert res["reasoning"] == "rate_limit_reached"
            mock_call.assert_not_called()


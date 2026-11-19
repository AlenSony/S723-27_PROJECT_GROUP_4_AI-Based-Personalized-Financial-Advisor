"""Investment narration uses the compatible shared gateway and recovers from outages."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.services import recommendation_engine as engine


@pytest.fixture
def result(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    engine._NARRATIVE_CACHE.clear()
    yield {
        "surplus": {"monthly_surplus": 10000, "sufficient_data": True, "emergency_fund_status": "adequate"},
        "regime": {"regime": "Bull"},
        "allocation": {"risk_category_used": "Moderate", "constraints": ["Goal risk limit: Moderate."],
                       "allocations": [{"asset_class": "Large-Cap Equity", "weight_pct": 40, "monthly_amount": 4000}]},
        "recommendations": [{"symbol": "TCS.NS", "name": "TCS", "personalized_score": 80,
                             "suitability_status": "caution", "suitability_notes": ["Volatility requires caution."]}],
    }
    engine._NARRATIVE_CACHE.clear()


def response(content):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))]), "configured-model"


def test_shared_gateway_generates_and_caches_narrative(result, monkeypatch):
    gateway = MagicMock(return_value=response('{"narrative":"A verified synthetic narrative."}'))
    monkeypatch.setattr(engine, "call_llm_with_fallback", gateway)
    assert engine._generate_narrative(result) == "A verified synthetic narrative."
    assert engine._generate_narrative(result) == "A verified synthetic narrative."
    gateway.assert_called_once()
    kwargs = gateway.call_args.kwargs
    assert "model" not in kwargs and "preferred_model" not in kwargs
    assert kwargs["response_format"] == {"type": "json_object"}
    assert kwargs["max_tokens"] >= 1000
    prompt = kwargs["messages"][1]["content"]
    assert '"monthly_amount": 4000' in prompt
    assert '"suitability_status": "caution"' in prompt


def test_gateway_failure_does_not_cache_fallback_and_can_recover(result, monkeypatch):
    gateway = MagicMock(side_effect=[RuntimeError("Temporary provider outage"), response('{"narrative":"Recovered model narration."}')])
    monkeypatch.setattr(engine, "call_llm_with_fallback", gateway)
    assert engine._generate_narrative(result) == engine._generate_narrative_fallback(result)
    assert engine._compute_narrative_hash(result) not in engine._NARRATIVE_CACHE
    assert engine._generate_narrative(result) == "Recovered model narration."
    assert gateway.call_count == 2


@pytest.mark.parametrize("content", [None, "", "not JSON", "[]", "{}", '{"narrative":" "}', '{"narrative":123}'])
def test_invalid_model_narrative_uses_uncached_safe_fallback(result, monkeypatch, content):
    monkeypatch.setattr(engine, "call_llm_with_fallback", MagicMock(return_value=response(content)))
    assert engine._generate_narrative(result) == engine._generate_narrative_fallback(result)
    assert not engine._NARRATIVE_CACHE


def test_missing_key_does_not_call_gateway_or_cache_template(result, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    gateway = MagicMock()
    monkeypatch.setattr(engine, "call_llm_with_fallback", gateway)
    assert engine._generate_narrative(result) == engine._generate_narrative_fallback(result)
    gateway.assert_not_called()
    assert not engine._NARRATIVE_CACHE

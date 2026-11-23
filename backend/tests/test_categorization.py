# Unit tests for categorization logic and models.
import pytest

from app.ml.categorizer import ExpenseCategorizer


def test_missing_default_model_keeps_rules_and_requests_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "app.ml.categorizer.DEFAULT_MODEL_PATH",
        str(tmp_path / "missing-model.joblib"),
    )
    categorizer = ExpenseCategorizer()

    rule_result = categorizer.categorize("Swiggy")
    assert rule_result["category"] == "Food & Delivery"
    assert rule_result["source"] == "rule"

    fallback_result = categorizer.categorize("Unknown merchant")
    assert fallback_result == {
        "category": None,
        "spend_type": None,
        "source": "needs_llm_fallback",
        "confidence": 0.0,
        "normalized_text": "unknown merchant",
    }


def test_explicit_missing_model_path_still_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ExpenseCategorizer(str(tmp_path / "missing-model.joblib"))

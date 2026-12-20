"""
Main expense categorization pipeline.

Order of operations:
  1. Normalize the raw transaction text
  2. Try rule-based matching (fast, deterministic, high precision)
  3. If available, use the ML classifier when no rule matches
  4. If the ML classifier's confidence is below threshold, flag for LLM fallback
     (the LLM call itself is wired in at the LangGraph agent level, not here -
     this module stays a pure, fast, deterministic building block)
"""
import logging
import os

import joblib

from .normalize import normalize_merchant
from .financial_events import financial_event
from .rules import match_rule

logger = logging.getLogger(__name__)

_ML_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL_PATH = os.path.join(_ML_DIR, "artifacts", "categorizer_model.joblib")
CONFIDENCE_THRESHOLD = 0.55


class ExpenseCategorizer:
    def __init__(self, model_path: str | None = None):
        if model_path is None:
            model_path = DEFAULT_MODEL_PATH
            if not os.path.isfile(model_path):
                logger.warning(
                    "Categorization model not found at %s; unmatched transactions "
                    "will use the fallback pipeline.",
                    model_path,
                )
                self._pipeline = None
                return

        self._pipeline = joblib.load(model_path)

    def categorize(self, raw_description: str) -> dict:
        """
        Returns a dict describing the categorization result and which layer
        produced it - useful for logging, debugging, and deciding whether to
        escalate to the LLM fallback agent.
        """
        normalized = normalize_merchant(raw_description)

        rule_category = financial_event(raw_description or "") or match_rule(normalized)
        if rule_category:
            from .rules import get_spend_type
            return {
                "category": rule_category,
                "spend_type": get_spend_type(rule_category),
                "source": "rule",
                "confidence": 1.0,
                "normalized_text": normalized,
            }

        if self._pipeline is None:
            return {
                "category": None,
                "spend_type": None,
                "source": "needs_llm_fallback",
                "confidence": 0.0,
                "normalized_text": normalized,
            }

        probs = self._pipeline.predict_proba([normalized])[0]
        classes = self._pipeline.classes_
        best_idx = probs.argmax()
        confidence = float(probs[best_idx])
        predicted_category = classes[best_idx]
        
        from .rules import get_spend_type
        spend_type = get_spend_type(predicted_category)

        if confidence < CONFIDENCE_THRESHOLD:
            return {
                "category": None,
                "spend_type": None,
                "source": "needs_llm_fallback",
                "confidence": confidence,
                "normalized_text": normalized,
                "ml_best_guess": predicted_category,
            }

        return {
            "category": predicted_category,
            "spend_type": spend_type,
            "source": "ml",
            "confidence": confidence,
            "normalized_text": normalized,
        }

    def categorize_batch(self, raw_descriptions: list[str]) -> list[dict]:
        return [self.categorize(desc) for desc in raw_descriptions]

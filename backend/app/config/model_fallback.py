"""
Model fallback chain configuration for the multi-model LLM gateway.

Defines candidate Groq models in priority order with per-model metadata
(context window, tool-calling support, rate-limit characteristics).

The chain can be overridden via the MODEL_FALLBACK_CHAIN environment variable
(JSON array of model ID strings) without touching code.
"""

import os
import json
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Per-model specification — context window, tool support, rate-limit profile
# ---------------------------------------------------------------------------

MODEL_SPECS: Dict[str, Dict[str, Any]] = {
    "openai/gpt-oss-120b": {
        "context_window": 131_072,
        "max_output_tokens": 16_384,
        "supports_tools": True,
        "supports_json_mode": True,
        "rate_limit_tier": "standard",
        "cooldown_seconds": 60,
        "description": "Primary — large OSS model via Groq",
    },
    "qwen/qwen3.6-27b": {
        "context_window": 32_768,
        "max_output_tokens": 8_192,
        "supports_tools": True,
        "supports_json_mode": True,
        "rate_limit_tier": "low",
        "cooldown_seconds": 90,
        "description": "Secondary — smaller context, fallback",
    },
    "openai/gpt-oss-20b": {
        "context_window": 32_768,
        "max_output_tokens": 8_192,
        "supports_tools": True,
        "supports_json_mode": True,
        "rate_limit_tier": "high",
        "cooldown_seconds": 30,
        "description": "Last resort — fast fallback",
    },
}

# ---------------------------------------------------------------------------
# Default fallback order (can be overridden via environment variable)
# ---------------------------------------------------------------------------

_DEFAULT_CHAIN = [
    "openai/gpt-oss-120b",
    "qwen/qwen3.6-27b",
    "openai/gpt-oss-20b",
]

# Maximum number of model switches allowed per single user request
MAX_FALLBACK_ATTEMPTS = 3


def get_fallback_chain() -> List[str]:
    """Return the ordered list of model IDs to try.

    Reads from the ``MODEL_FALLBACK_CHAIN`` environment variable (JSON array)
    if set, otherwise falls back to ``_DEFAULT_CHAIN``.  Unknown model IDs are
    silently dropped with a warning.
    """
    env_chain = os.environ.get("MODEL_FALLBACK_CHAIN")
    if env_chain:
        try:
            chain = json.loads(env_chain)
            if isinstance(chain, list) and all(isinstance(m, str) for m in chain):
                # Validate that all models have specs
                valid = []
                for model_id in chain:
                    if model_id in MODEL_SPECS:
                        valid.append(model_id)
                    else:
                        logger.warning(
                            "MODEL_FALLBACK_CHAIN contains unknown model '%s' — skipping",
                            model_id,
                        )
                if valid:
                    return valid
                logger.warning(
                    "MODEL_FALLBACK_CHAIN had no valid models — using defaults"
                )
        except (json.JSONDecodeError, TypeError):
            logger.warning(
                "MODEL_FALLBACK_CHAIN is not valid JSON — using defaults"
            )

    return list(_DEFAULT_CHAIN)


def get_model_spec(model_id: str) -> Dict[str, Any]:
    """Return the spec dict for a model, or a conservative default."""
    return MODEL_SPECS.get(model_id, {
        "context_window": 8_192,
        "max_output_tokens": 2_048,
        "supports_tools": False,
        "supports_json_mode": False,
        "rate_limit_tier": "unknown",
        "cooldown_seconds": 120,
        "description": "Unknown model",
    })

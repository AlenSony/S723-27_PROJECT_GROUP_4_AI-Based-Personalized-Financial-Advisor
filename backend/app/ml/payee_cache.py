from typing import Optional, Dict, Any

class PayeeLLMCache:
    """
    A pure in-memory cache to prevent redundant LLM calls for repeated payees.
    Keys on payee_id when present and non-empty (case-insensitive),
    falling back to the normalized transaction description otherwise.
    """
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._hits = 0
        self._misses = 0

    @staticmethod
    def key_for(payee_id: Optional[str], normalized_text: str) -> str:
        if payee_id and str(payee_id).strip():
            return f"payee:{str(payee_id).strip().lower()}"
        return f"text:{normalized_text}"

    def get(self, payee_id: Optional[str], normalized_text: str) -> Optional[Dict[str, Any]]:
        key = self.key_for(payee_id, normalized_text)
        result = self._cache.get(key)
        if result is not None:
            self._hits += 1
        else:
            self._misses += 1
        return result

    def set(self, payee_id: Optional[str], normalized_text: str, result: Dict[str, Any]) -> None:
        key = self.key_for(payee_id, normalized_text)
        self._cache[key] = result

    def stats(self) -> Dict[str, Any]:
        return {
            "cached_entries": len(self._cache),
            "hits": self._hits,
            "misses": self._misses
        }

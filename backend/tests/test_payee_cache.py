from app.ml.payee_cache import PayeeLLMCache

def test_cache_hit_with_payee_id():
    cache = PayeeLLMCache()
    result = {"category": "Food & Delivery", "confidence": 0.9}
    
    # Initially None
    assert cache.get("PAYEE_123", "some text") is None
    
    # Set and get
    cache.set("PAYEE_123", "some text", result)
    assert cache.get("payee_123", "different text") == result # Should be case-insensitive and ignore text
    assert cache.get(" payee_123 ", "different text") == result # Should ignore whitespace
    
    stats = cache.stats()
    assert stats["hits"] == 2
    assert stats["misses"] == 1
    assert stats["cached_entries"] == 1

def test_cache_fallback_to_text():
    cache = PayeeLLMCache()
    result = {"category": "Transfer", "confidence": 0.8}
    
    # Missing payee_id
    assert cache.get(None, "normalized string") is None
    cache.set(None, "normalized string", result)
    assert cache.get(None, "normalized string") == result
    
    # Empty payee_id
    assert cache.get("   ", "another string") is None
    cache.set("", "another string", result)
    assert cache.get("", "another string") == result
    
    stats = cache.stats()
    assert stats["cached_entries"] == 2

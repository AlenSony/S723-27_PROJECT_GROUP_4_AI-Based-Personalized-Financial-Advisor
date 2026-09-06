import pytest
from app.ml.transaction_id import compute_transaction_id

def test_compute_transaction_id_determinism():
    id1 = compute_transaction_id("2026-05-15", 100.0, "payee_123", "some text")
    id2 = compute_transaction_id("2026-05-15", 100.0, "payee_123", "some text")
    assert id1 == id2

def test_compute_transaction_id_collision():
    id1 = compute_transaction_id("2026-05-15", 100.0, "payee_123", "some text")
    id2 = compute_transaction_id("2026-05-16", 100.0, "payee_123", "some text")
    id3 = compute_transaction_id("2026-05-15", 101.0, "payee_123", "some text")
    id4 = compute_transaction_id("2026-05-15", 100.0, "payee_456", "some text")
    assert len({id1, id2, id3, id4}) == 4

def test_compute_transaction_id_fallback_to_normalized_text():
    # payee_id is None or empty string -> falls back to normalized_text
    id_with_none = compute_transaction_id("2026-05-15", 100.0, None, "normalized text")
    id_with_empty = compute_transaction_id("2026-05-15", 100.0, "", "normalized text")
    assert id_with_none == id_with_empty

def test_compute_transaction_id_amount_formatting():
    # 100.0 and 100.00 should produce the SAME hash
    id1 = compute_transaction_id("2026-05-15", 100.0, "payee_123", "text")
    id2 = compute_transaction_id("2026-05-15", 100.00, "payee_123", "text")
    assert id1 == id2

import pytest
from app.ml.transaction_id import compute_transaction_id as _compute_transaction_id, assign_transaction_ids


def compute_transaction_id(date, amount, payee_id, normalized_text, **scope):
    return _compute_transaction_id(
        date, amount, payee_id, normalized_text,
        **{"user_id": "user-a", "is_expense": True, **scope},
    )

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


@pytest.mark.parametrize("scope", [
    {"user_id": "user-b"}, {"is_expense": False},
    {"account_id": "another-account"}, {"occurrence_index": 1},
])
def test_identity_separates_owner_direction_account_and_occurrence(scope):
    fields = ("2026-05-15", 100, "payee", "payment ref123")
    assert compute_transaction_id(*fields) != compute_transaction_id(*fields, **scope)


def test_distinct_references_to_same_payee_do_not_collapse():
    assert compute_transaction_id("2026-05-15", 100, "payee", "ref123") != compute_transaction_id(
        "2026-05-15", 100, "payee", "ref456",
    )


def test_delimiter_characters_cannot_shift_field_boundaries():
    assert compute_transaction_id("2026-05-15", 100, "a|b", "c") != compute_transaction_id(
        "2026-05-15", 100, "a", "b|c",
    )


def test_identical_rows_keep_occurrences_and_reupload_stability():
    row = {"date": "2026-05-15", "amount": 100, "payee_id": "payee", "is_expense": True}
    first = assign_transaction_ids([dict(row), dict(row)], "user-a")
    repeated = assign_transaction_ids([dict(row), dict(row)], "user-a")
    assert len({t["transaction_id"] for t in first}) == 2
    assert [t["transaction_id"] for t in first] == [t["transaction_id"] for t in repeated]
    assert [t["occurrence_index"] for t in first] == [0, 1]


def test_owner_required():
    with pytest.raises(TypeError):
        _compute_transaction_id("2026-05-15", 100, "payee", "text", is_expense=True)
    with pytest.raises(ValueError, match="user_id"):
        compute_transaction_id("2026-05-15", 100, "payee", "text", user_id="")

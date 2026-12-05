from threading import Barrier
from unittest.mock import Mock

import pandas as pd

from app.api.routes import statements


def unresolved(description):
    return {
        "category": None, "source": "needs_llm_fallback",
        "confidence": 0.1, "normalized_text": description,
    }


def statement(payees):
    return pd.DataFrame([
        {
            "description": f"Unknown merchant {payee}",
            "payee_id": payee, "transaction_date": "2026-06-01",
            "debit_amount": 100, "credit_amount": 0,
        }
        for payee in payees
    ], index=[10 + i * 2 for i in range(len(payees))])


def test_independent_payees_overlap_and_repeated_payees_use_cache(monkeypatch):
    # A serial implementation cannot pass the barrier. No network calls.
    barrier = Barrier(4, timeout=5)
    provider = Mock()

    def classify(**kwargs):
        barrier.wait()
        return {"category": "Shopping", "confidence": 0.9, "expense_pattern": "one_off"}

    provider.categorize.side_effect = classify
    categorizer = Mock()
    categorizer.categorize.side_effect = unresolved
    profile = Mock(return_value=None)
    monkeypatch.setattr(statements, "ExpenseCategorizer", lambda: categorizer)
    monkeypatch.setattr(statements, "get_llm_fallback_provider", lambda: provider)
    monkeypatch.setattr(statements, "build_payee_profile", profile)
    df = statement(["a", "b", "c", "d"] * 2)

    result = statements._categorize(df, "parallel-test")

    assert result.index.tolist() == df.index.tolist()
    assert result["category"].tolist() == ["Shopping"] * 8
    assert result["source"].tolist() == ["llm_fallback"] * 4 + ["llm_cache"] * 4
    assert provider.categorize.call_count == 4
    assert categorizer.categorize.call_count == 4
    assert profile.call_count == 4
    assert all(len(call.args[0]) == 2 for call in profile.call_args_list)


def test_one_failed_payee_does_not_discard_other_results(monkeypatch):
    provider = Mock()

    def classify(**kwargs):
        if kwargs["description"].endswith("failed"):
            raise RuntimeError("provider unavailable")
        return {"category": "Shopping"}

    provider.categorize.side_effect = classify
    categorizer = Mock()
    categorizer.categorize.side_effect = unresolved
    monkeypatch.setattr(statements, "ExpenseCategorizer", lambda: categorizer)
    monkeypatch.setattr(statements, "get_llm_fallback_provider", lambda: provider)

    result = statements._categorize(statement(["failed", "ok"]), "failure-test")

    assert result["category"].tolist() == ["Uncategorized", "Shopping"]


def test_recurring_resolution_works_with_nonconsecutive_dataframe_index(monkeypatch):
    categorizer = Mock()
    categorizer.categorize.side_effect = unresolved
    monkeypatch.setattr(statements, "ExpenseCategorizer", lambda: categorizer)
    monkeypatch.setattr(statements, "get_llm_fallback_provider", lambda: None)

    result = statements._categorize(statement(["repeat"] * 5), "recurring-test")

    assert result["source"].tolist() == ["recurring_pattern"] * 5
    assert result.index.tolist() == [10, 12, 14, 16, 18]

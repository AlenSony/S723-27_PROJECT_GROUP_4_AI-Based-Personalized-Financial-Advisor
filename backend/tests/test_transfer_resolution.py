import pytest
import pandas as pd
from app.ml.transfer_resolution import is_generic_transfer_code, resolve_unmatched_transactions

def test_is_generic_transfer_code():
    assert is_generic_transfer_code("wdl tfr")
    assert is_generic_transfer_code("dep tfr")
    assert is_generic_transfer_code("  wdl  tfr  ")
    assert is_generic_transfer_code("wdl tfr 12345")
    assert not is_generic_transfer_code("swiggy instamart")
    assert not is_generic_transfer_code("")
    assert not is_generic_transfer_code("atm wdl")

def test_resolve_unmatched_transactions():
    txns = [
        # Peer transfer with recurring pattern (same payee, 3 occurrences, similar amounts)
        {"payee_id": "friend1@upi", "amount": 1000.0, "normalized_text": "transfer to friend1", "category": None},
        {"payee_id": "friend1@upi", "amount": 1000.0, "normalized_text": "transfer to friend1", "category": None},
        {"payee_id": "friend1@upi", "amount": 1050.0, "normalized_text": "transfer to friend1", "category": None},
        
        # Generic transfer code with no pattern
        {"payee_id": "", "amount": 5000.0, "normalized_text": "wdl tfr 9876", "category": None},
        
        # Genuinely ambiguous narration
        {"payee_id": "unknown@upi", "amount": 250.0, "normalized_text": "random stuff", "category": None},
        
        # Already resolved transaction (should be ignored)
        {"payee_id": "friend1@upi", "amount": 1000.0, "normalized_text": "already resolved", "category": "Food & Delivery"},
    ]
    
    resolved = resolve_unmatched_transactions(txns, min_occurrences=3, amount_tolerance=0.15)
    
    # Friend 1 should be recurring pattern
    assert resolved[0]["category"] == "Recurring transfer"
    assert resolved[0]["source"] == "recurring_pattern"
    assert resolved[0]["confidence"] == 0.7
    
    assert resolved[1]["category"] == "Recurring transfer"
    
    # Generic code
    assert resolved[3]["category"] == "Transfer"
    assert resolved[3]["source"] == "transfer_code_default"
    assert resolved[3]["confidence"] == 0.5
    
    # Ambiguous
    assert resolved[4]["category"] is None
    assert resolved[4]["source"] == "needs_llm_fallback"
    assert resolved[4]["confidence"] == 0.0
    
    # Already resolved
    assert resolved[5]["category"] == "Food & Delivery"
    assert "source" not in resolved[5]

def test_integration_categorization_pipeline(monkeypatch):
    from scripts.run_categorization import categorize_dataframe
    
    class MockProvider:
        def categorize(self, *args, **kwargs):
            return {"category": "Entertainment", "confidence": 0.8, "expense_pattern": "one_off"}
    
    mock_provider = MockProvider()
    
    def mock_get_provider():
        return mock_provider
        
    monkeypatch.setattr("scripts.run_categorization.get_llm_fallback_provider", mock_get_provider)
    
    class MockCache:
        def get(self, *args, **kwargs):
            return None
        def set(self, *args, **kwargs):
            pass
            
    monkeypatch.setattr("scripts.run_categorization.PayeeLLMCache", lambda: MockCache())
    
    df = pd.DataFrame([
        # 1. Clean merchant -> Rules
        {"transaction_date": "2026-01-01", "description": "swiggy instamart", "debit_amount": 500.0, "credit_amount": 0.0, "payee_id": "swiggy@upi"},
        # 2-4. Recurring peer -> Recurring Pattern (no merchant words)
        {"transaction_date": "2026-01-02", "description": "send to buddy", "debit_amount": 15000.0, "credit_amount": 0.0, "payee_id": "buddy@upi"},
        {"transaction_date": "2026-02-02", "description": "send to buddy", "debit_amount": 15000.0, "credit_amount": 0.0, "payee_id": "buddy@upi"},
        {"transaction_date": "2026-03-02", "description": "send to buddy", "debit_amount": 15000.0, "credit_amount": 0.0, "payee_id": "buddy@upi"},
        # 5. One-off generic -> Generic Transfer Code Default
        {"transaction_date": "2026-01-03", "description": "DEP TFR 9999", "debit_amount": 1000.0, "credit_amount": 0.0, "payee_id": ""},
        # 6. Ambiguous -> LLM Fallback
        {"transaction_date": "2026-01-04", "description": "ambiguous narration xyz", "debit_amount": 250.0, "credit_amount": 0.0, "payee_id": "unknown@upi"}
    ])
    
    result_df = categorize_dataframe(df, use_llm=True)
    
    # 1. Rules
    assert result_df.iloc[0]["category"] == "Groceries"
    assert result_df.iloc[0]["categorization_source"] == "rule"
    
    # 2-4. Recurring (might be resolved by temporal pattern in Pass 3 or by recurring_pattern in Pass 2)
    # Actually scripts.run_categorization runs resolve_unmatched_transactions in Pass 2,
    # so it gets "recurring_pattern" source. Let's check:
    assert result_df.iloc[1]["categorization_source"] == "recurring_pattern"
    
    # 5. Generic Code
    assert result_df.iloc[4]["category"] == "Transfer"
    assert result_df.iloc[4]["categorization_source"] == "transfer_code_default"
    
    # 6. LLM Fallback
    assert result_df.iloc[5]["category"] == "Entertainment"
    assert result_df.iloc[5]["categorization_source"] == "llm_fallback"

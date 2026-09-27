import pytest
from datetime import datetime, timezone, timedelta
from app.rag.chunking import create_chunks
from app.ml.loan_matching import match_banks_rag

def test_chunking_metadata_and_splitting():
    snapshot = {
        "bank_id": "SBI",
        "bank_name": "State Bank of India",
        "loan_type": "Personal Loan",
        "url": "https://sbi.co.in/loans",
        "fetched_at": "2023-10-01T12:00:00Z",
        "raw_text": "This is paragraph one.\n\nThis is paragraph two. It has two sentences.",
        "parsed_fields": {"min_loan_amount": 50000}
    }
    
    chunks = create_chunks(snapshot, max_tokens=10)
    assert len(chunks) > 0
    
    # Verify metadata
    first_chunk = chunks[0]
    assert first_chunk["bank_id"] == "SBI"
    assert first_chunk["loan_type"] == "Personal Loan"
    assert first_chunk["parsed_fields"]["min_loan_amount"] == 50000
    assert "chunk_id" in first_chunk

def test_staleness_flag(monkeypatch):
    # Mock the retriever to avoid network/FAISS calls
    class MockRetriever:
        def retrieve_bank_context(self, loan_type, req_amount, tenure, top_k):
            # One stale (10 days old), one fresh (1 day old)
            now = datetime.now(timezone.utc)
            stale_date = (now - timedelta(days=10)).isoformat()
            fresh_date = (now - timedelta(days=1)).isoformat()
            
            return [
                {
                    "bank_name": "Stale Bank",
                    "stale": True,  # Our retriever logic sets this, but since we mock it, we just pass what the retriever would return
                    "fetched_at": stale_date,
                    "parsed_fields": {"min_income_monthly": 10000},
                    "chunk_id": "chunk_1"
                },
                {
                    "bank_name": "Fresh Bank",
                    "stale": False,
                    "fetched_at": fresh_date,
                    "parsed_fields": {"min_income_monthly": 10000},
                    "chunk_id": "chunk_2"
                }
            ]
            
    # Mock get_retriever in loan_matching
    import app.ml.loan_matching as lm
    monkeypatch.setattr(lm, "get_retriever", lambda: MockRetriever())
    
    affordability = {"monthly_reliable_income": 50000, "foir": 0.3, "verdict": "recommended"}
    result = match_banks_rag("Personal Loan", 100000, 12, affordability)
    
    assert result["stale_data_warning"] is True
    assert len(result["matched_banks"]) == 2

def test_match_banks_rag_eligibility_filtering(monkeypatch):
    # Mock the retriever to return chunks that will fail/pass eligibility
    class MockRetriever:
        def retrieve_bank_context(self, loan_type, req_amount, tenure, top_k):
            return [
                {
                    "bank_name": "High Income Bank",
                    "stale": False,
                    "parsed_fields": {"min_income_monthly": 100000, "max_foir_allowed": 0.5},
                    "chunk_id": "chunk_a"
                },
                {
                    "bank_name": "Low FOIR Bank",
                    "stale": False,
                    "parsed_fields": {"min_income_monthly": 20000, "max_foir_allowed": 0.2},
                    "chunk_id": "chunk_b"
                },
                {
                    "bank_name": "Perfect Bank",
                    "stale": False,
                    "parsed_fields": {"min_income_monthly": 20000, "max_foir_allowed": 0.5, "interest_rate_min": 10.5},
                    "chunk_id": "chunk_c"
                }
            ]
            
    import app.ml.loan_matching as lm
    monkeypatch.setattr(lm, "get_retriever", lambda: MockRetriever())
    
    # User has 50k income and 0.3 FOIR
    affordability = {"monthly_reliable_income": 50000, "foir": 0.3, "verdict": "recommended"}
    
    result = match_banks_rag("Personal Loan", 100000, 12, affordability)
    
    assert result["excluded_count"] == 2
    assert len(result["matched_banks"]) == 1
    assert result["matched_banks"][0]["bank_name"] == "Perfect Bank"
    assert result["affordability_flag"] == "recommended"

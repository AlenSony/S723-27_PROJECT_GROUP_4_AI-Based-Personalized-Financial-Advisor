import pytest
from app.ml.loan_narration import LoanNarrationProvider, DISCLAIMER_TEXT

def test_narration_with_matched_banks():
    provider = LoanNarrationProvider()
    
    mock_rag_output = {
        "loan_type": "personal",
        "requested_amount": 500000.0,
        "matched_banks": [
            {
                "bank_name": "SBI",
                "rate_range": "10.5% - 13%",
                "eligibility_summary": "Requires min 30k income",
                "source_url": "http://sbi.co.in",
                "data_as_of": "2026-09-01"
            },
            {
                "bank_name": "HDFC",
                "rate_range": "11% - 14%",
                "eligibility_summary": "Subject to profile",
                "source_url": "http://hdfc.com",
                "data_as_of": "2026-09-02"
            },
            {
                "bank_name": "ICICI",
                "rate_range": "10.75% - 14.5%",
                "eligibility_summary": "Pre-approved available",
                "source_url": "http://icici.com",
                "data_as_of": "2026-09-03"
            }
        ],
        "excluded_count": 1,
        "stale_data_warning": True,
        "affordability_flag": "affordable_with_caution",
        "affordability_evidence": {
            "foir": 0.45
        }
    }
    
    result = provider.narrate(mock_rag_output)
    summary = result["summary"]
    
    # Assert Exact Template Structure
    assert "Based on a ₹500,000 personal loan, here are the schemes you'd likely qualify for, given your current income and FOIR:" in summary
    assert "1. SBI — 10.5% - 13% interest, Requires min 30k income.\n   (as of 2026-09-01, http://sbi.co.in)" in summary
    assert "2. HDFC — 11% - 14% interest, Subject to profile.\n   (as of 2026-09-02, http://hdfc.com)" in summary
    assert "3. ICICI — 10.75% - 14.5% interest, Pre-approved available.\n   (as of 2026-09-03, http://icici.com)" in summary
    
    assert "Your current FOIR (45.0%) suggests this loan is affordable with caution." in summary
    assert "Note: 1 other lender(s) were excluded based on your income/FOIR eligibility." in summary
    assert "Warning: Some banks have data older than the staleness threshold." in summary
    
    assert DISCLAIMER_TEXT in summary
    assert result["disclaimer_required"] is True

def test_narration_with_empty_matched_banks():
    provider = LoanNarrationProvider()
    
    mock_rag_output = {
        "loan_type": "home",
        "requested_amount": 2000000.0,
        "matched_banks": [],
        "excluded_count": 5,
        "stale_data_warning": False,
        "affordability_flag": "not_recommended",
        "affordability_evidence": {
            "foir": 0.65,
            "reason": "your FOIR of 65% exceeds the maximum allowed 50%",
            "suggested_actions": [
                "Reduce requested amount",
                "Clear existing debt"
            ]
        }
    }
    
    result = provider.narrate(mock_rag_output)
    summary = result["summary"]
    
    # Assert Not Eligible Template Structure
    assert "Based on a ₹2,00,000 home loan" not in summary  # format should be 2,000,000
    assert "Based on a ₹2,000,000 home loan, you don't currently qualify for any of the lenders in our data set." in summary
    assert "This is because your FOIR of 65% exceeds the maximum allowed 50%." in summary
    assert "Consider: Reduce requested amount, Clear existing debt." in summary
    
    assert DISCLAIMER_TEXT in summary
    assert result["disclaimer_required"] is True

def test_disclaimer_always_present():
    provider = LoanNarrationProvider()
    
    # Empty basic output
    res1 = provider.narrate({})
    assert DISCLAIMER_TEXT in res1["summary"]
    assert res1["disclaimer_required"] is True

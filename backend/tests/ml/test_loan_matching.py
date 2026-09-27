import pytest
from app.ml.loan_matching import match_banks

def test_match_banks_eligibility_and_ranking():
    # Synthetic user affordability evidence
    affordability_evidence = {
        "monthly_reliable_income": 30000.0,
        "foir": 0.45,
        "verdict": "recommended"
    }

    # Match personal loan
    results = match_banks(
        loan_type="personal",
        requested_amount=100000,
        tenure_months=24,
        affordability_evidence=affordability_evidence,
        top_n=3
    )
    
    assert isinstance(results, list)
    assert len(results) > 0
    assert len(results) <= 3
    
    # Check that all matched banks offer personal loans
    for r in results:
        assert "personal" in [t.lower() for t in r["loan_types"]]
        # Check income eligibility
        assert 30000.0 >= r["min_income_monthly"]
        # Check foir eligibility
        if r.get("max_foir_allowed"):
            assert 0.45 <= r["max_foir_allowed"]
            
    # Check sorting (descending by match_score)
    if len(results) >= 2:
        assert results[0]["match_score"] >= results[1]["match_score"]


def test_match_banks_empty_result():
    # Synthetic user with very low income (no banks should match)
    affordability_evidence = {
        "monthly_reliable_income": 1000.0,
        "foir": 0.20,
        "verdict": "recommended"
    }

    results = match_banks(
        loan_type="personal",
        requested_amount=100000,
        tenure_months=24,
        affordability_evidence=affordability_evidence
    )
    
    assert isinstance(results, list)
    assert len(results) == 0


def test_match_banks_not_recommended_flag():
    # User can afford it by numbers but verdict says not recommended
    affordability_evidence = {
        "monthly_reliable_income": 50000.0,
        "foir": 0.30,
        "verdict": "not_recommended"
    }

    results = match_banks(
        loan_type="home",
        requested_amount=2000000,
        tenure_months=120,
        affordability_evidence=affordability_evidence
    )
    
    assert isinstance(results, list)
    assert len(results) > 0
    # Flag should be present
    assert results[0]["affordability_flag"] == "not_recommended"

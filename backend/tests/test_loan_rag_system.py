"""
Unit tests for RAG Loan Recommendation & Chatbot System.
"""

import pytest
from app.rag.loan_ingestor import ingest_loans
from app.rag.loan_retriever import retrieve_loans
from app.services.loan_recommendation_engine import LoanRecommendationEngine
from app.services.loan_product_matcher import LoanProductMatcher, extract_min_interest_rate, calculate_interest_competitiveness


def test_interest_rate_extraction():
    assert extract_min_interest_rate("8.50% - 9.65% p.a.") == 8.50
    assert extract_min_interest_rate("10.50% p.a.") == 10.50
    assert extract_min_interest_rate("N/A") == 10.0


def test_interest_competitiveness():
    score_low = calculate_interest_competitiveness("8.50% p.a.")
    score_high = calculate_interest_competitiveness("18.00% p.a.")
    assert score_low > score_high


def test_ingestion_and_retrieval():
    ingested_count = ingest_loans(overwrite=True)
    assert ingested_count > 0

    results = retrieve_loans("personal loan interest rate", n_results=3)
    assert len(results) > 0
    assert "loan_id" in results[0]
    assert "bank_name" in results[0]


def test_recommendation_engine_calculation():
    sample_summaries = [
        {
            "total_income": 65000.0,
            "total_essential": 25000.0,
            "total_discretionary": 10000.0,
            "total_recurring_obligation": 5000.0,
        }
        for _ in range(6)
    ]

    metrics = LoanRecommendationEngine.calculate_metrics(sample_summaries, [])
    assert metrics["monthly_income"] == 65000.0
    assert metrics["affordability_score"] > 0
    assert metrics["loan_eligibility_score"] > 0.60

    recs = LoanRecommendationEngine.generate_recommendations(sample_summaries, [])
    assert len(recs) > 0
    
    # Verify product matching
    first_rec = recs[0]
    matched_products = LoanProductMatcher.match_products(first_rec, top_k=3)
    assert len(matched_products) > 0
    assert "match_score" in matched_products[0]
    assert "ranking_breakdown" in matched_products[0]

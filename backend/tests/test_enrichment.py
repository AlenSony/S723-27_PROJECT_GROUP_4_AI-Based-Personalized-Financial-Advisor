import pytest
from app.ml.enrichment import enrich_categorized_transactions
from app.ml.rules import TRUST_TIER_FULL_WEIGHT, TRUST_TIER_FLAG_IF_DRIVING

def test_enrich_categorized_transactions():
    transactions = [
        {
            "date": "2026-05-15",
            "amount": 100.0,
            "payee_id": "swiggy_1",
            "normalized_text": "swiggy order",
            "category": "Food & Delivery",
            "source": "rule",
            "confidence": 1.0,
        },
        {
            "date": "2026-05-16",
            "amount": 5000.0,
            "is_expense": False,
            "payee_id": "employer_1",
            "normalized_text": "salary",
            "category": "Transfer",
            "source": "ml",
            "confidence": 0.8,
        },
        {
            "date": "2026-05-17",
            "amount": 5000.0,
            "is_expense": False,
            "payee_id": "employer_1",
            "normalized_text": "salary",
            "category": "Transfer",
            "source": "ml",
            "confidence": 0.8,
        },
        {
            "date": "2026-05-18",
            "amount": 5000.0,
            "is_expense": False,
            "payee_id": "employer_1",
            "normalized_text": "salary",
            "category": "Transfer",
            "source": "ml",
            "confidence": 0.8,
        },
        {
            "date": "2026-05-19",
            "amount": 200.0,
            "payee_id": "random_dude",
            "normalized_text": "upi transfer",
            "category": "Transfer",
            "source": "llm_fallback",
            "confidence": 0.9,
        }
    ]

    enriched = enrich_categorized_transactions(transactions, user_id="user-a")

    assert len(enriched) == 5

    # 1. Rule-matched merchant
    t1 = enriched[0]
    assert "transaction_id" in t1
    assert t1["financial_role"] == "Discretionary"
    assert t1["trust_tier"] == TRUST_TIER_FULL_WEIGHT

    # 2. Transfer category resolved as Recurring Income
    t2 = enriched[1]
    assert "transaction_id" in t2
    assert t2["financial_role"] == "Recurring Income (Transfer)"
    assert t2["trust_tier"] == TRUST_TIER_FULL_WEIGHT

    # 3. Transfer category resolved as Social/Discretionary (only 1 occurrence)
    t5 = enriched[4]
    assert "transaction_id" in t5
    assert t5["financial_role"] == "Social/Discretionary (Transfer)"
    assert t5["trust_tier"] == TRUST_TIER_FLAG_IF_DRIVING

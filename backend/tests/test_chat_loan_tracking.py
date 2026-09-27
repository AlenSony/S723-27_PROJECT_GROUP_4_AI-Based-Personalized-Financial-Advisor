import pytest
import pytest_asyncio
from unittest.mock import patch, AsyncMock, MagicMock
import json
from datetime import datetime, timezone
import uuid

from app.ml.chat_tools import (
    register_loan,
    get_loan_status,
    get_user_loans,
    get_upcoming_emi_dues
)
from app.db.chat_repository import get_conversation, set_pending_action, clear_pending_action, create_conversation
from app.db.mongo import get_database

@pytest_asyncio.fixture(autouse=True)
async def cleanup_db():
    db = get_database()
    yield
    await db.chat_conversations.delete_many({})
    await db.user_loans.delete_many({})
    await db.loan_payments.delete_many({})

@pytest.mark.asyncio
async def test_register_loan_missing_fields():
    # Test when fields are missing
    result = await register_loan(
        user_id="aaaaaaaaaaaaaaaaaaaaaaaa",
        bank_name="HDFC",
        # missing amount, rate, tenure, start_date
    )
    assert result["status"] == "missing_fields"
    assert "principal_amount" in result["missing"]
    assert "interest_rate" in result["missing"]

@pytest.mark.asyncio
async def test_register_loan_pending_confirmation_and_write():
    user_id = "aaaaaaaaaaaaaaaaaaaaaaaa"
    conv_id = await create_conversation(user_id, [])
    
    # 1. First call creates pending confirmation
    res1 = await register_loan(
        user_id=user_id,
        bank_name="HDFC",
        loan_type="personal",
        principal_amount=500000.0,
        interest_rate=10.5,
        tenure_months=36,
        start_date="2026-08-01T00:00:00Z",
        conversation_id=conv_id
    )
    
    assert res1["status"] == "pending_confirmation"
    
    # Check DB state
    conv = await get_conversation(conv_id, user_id, include_internal_messages=True)
    assert conv["pending_action"]["tool"] == "register_loan"
    assert conv["pending_action"]["params"]["bank_name"] == "HDFC"
    
    # 2. Second call with exact same parameters executes write
    res2 = await register_loan(
        user_id=user_id,
        bank_name="HDFC",
        loan_type="personal",
        principal_amount=500000.0,
        interest_rate=10.5,
        tenure_months=36,
        start_date="2026-08-01T00:00:00Z",
        conversation_id=conv_id
    )
    
    assert res2["status"] == "success"
    assert "loan_id" in res2
    
    # Verify DB was written
    db = get_database()
    loan = await db.user_loans.find_one({"loan_id": res2["loan_id"]})
    assert loan is not None
    assert loan["bank_name"] == "HDFC"
    
    # Verify pending action cleared
    conv_after = await get_conversation(conv_id, user_id, include_internal_messages=True)
    assert "pending_action" not in conv_after

@pytest.mark.asyncio
async def test_get_loan_status_disambiguation():
    user_id = "bbbbbbbbbbbbbbbbbbbbbbbb"
    db = get_database()
    
    # Insert two HDFC loans
    await db.user_loans.insert_many([
        {"user_id": user_id, "loan_id": "L1", "bank_name": "HDFC", "loan_type": "personal", "principal_amount": 1000},
        {"user_id": user_id, "loan_id": "L2", "bank_name": "HDFC", "loan_type": "home", "principal_amount": 5000000}
    ])
    
    res = await get_loan_status(user_id=user_id, loan_identifier="HDFC")
    assert res.get("status") == "disambiguation_required"
    assert len(res["matches"]) == 2

@pytest.mark.asyncio
async def test_security_tenant_isolation():
    user_id = "cccccccccccccccccccccccc"
    other_user_id = "dddddddddddddddddddddddd"
    db = get_database()
    
    await db.user_loans.insert_one({
        "user_id": user_id, "loan_id": "L1", "bank_name": "SBI", "loan_type": "personal"
    })
    
    # Attacker tries to query SBI
    res = await get_loan_status(user_id=other_user_id, loan_identifier="SBI")
    
    # Should say insufficient data (not found), because tool logic strictly passes 'user_id' injected by backend
    assert res.get("insufficient_data") is True

"""
API integration tests for the loan recommendation endpoints.

  POST /loan-recommendation/assess
  GET  /loan-recommendation/capacity

Tests auth enforcement, insufficient-data graceful handling, and
correct response structure for a synthetic user with financial data.
"""

import pytest
from datetime import datetime, timezone


# ── Auth enforcement ─────────────────────────────────────────────────────────

class TestAuthRequired:
    """Both endpoints must return 401 without a valid token."""

    def test_assess_requires_auth(self, client):
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 500_000, "annual_interest_rate": 10.0, "tenure_months": 60},
        )
        assert resp.status_code == 401

    def test_capacity_requires_auth(self, client):
        resp = client.get("/loan-recommendation/capacity")
        assert resp.status_code == 401


# ── Insufficient data ────────────────────────────────────────────────────────

class TestInsufficientData:
    """Endpoints return insufficient_data gracefully (not a 500) when
    the user has fewer than MIN_COMPLETE_MONTHS complete months.
    """

    def test_assess_insufficient_data_no_statements(self, client, auth_headers):
        """User with zero statements → insufficient_data."""
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 500_000, "annual_interest_rate": 10.0, "tenure_months": 60},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["verdict"] == "insufficient_data"
        assert "disclaimer" in data

    def test_capacity_insufficient_data_no_statements(self, client, auth_headers):
        """User with zero statements → insufficient_data."""
        resp = client.get(
            "/loan-recommendation/capacity",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("verdict") == "insufficient_data" or data.get("insufficient_data") is True


# ── With synthetic financial data ────────────────────────────────────────────

@pytest.fixture
def user_with_data(client, auth_headers, mongo_db, recent_complete_months):
    """Insert synthetic monthly summaries so the user has enough data."""
    import asyncio
    from bson import ObjectId

    # Get user_id from the auth token
    resp = client.get("/auth/me", headers=auth_headers)
    user_id = ObjectId(resp.json()["id"])

    now = datetime.now(tz=timezone.utc)

    # Insert 4 complete months of data
    summaries = []
    for i, month in enumerate(recent_complete_months):
        summaries.append({
            "user_id": user_id,
            "month": month,
            "is_partial_month": False,
            "total_income": 75_000.0,
            "loan_reliable_income": 65_000.0,
            "loan_fixed_obligations": 8_000.0,
            "loan_essential_expense": 20_000.0,
            "salary_income": 65_000.0,
            "other_income": 10_000.0,
            "total_essential": 20_000.0,
            "total_discretionary": 15_000.0,
            "total_savings": 5_000.0,
            "total_recurring_obligation": 8_000.0,
            "total_social_transfer": 5_000.0,
            "total_unclassified_cash": 0.0,
            "total_unclassified": 0.0,
            "net": 55_000.0,
            "savings_rate": 6.7,
            "recomputed_at": now,
        })

    async def insert():
        await mongo_db.monthly_summaries.insert_many(summaries)

    asyncio.run(insert())
    return auth_headers


class TestWithData:
    """Test endpoints with a user that has sufficient financial data."""

    def test_assess_returns_verdict(self, client, user_with_data):
        """POST /assess returns a valid verdict and evidence."""
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 300_000, "annual_interest_rate": 10.0, "tenure_months": 36},
            headers=user_with_data,
        )
        assert resp.status_code == 200
        data = resp.json()

        assert data["verdict"] in (
            "recommended", "consider_with_caution", "not_recommended"
        )
        assert "emi" in data
        assert data["emi"] > 0
        assert "foir" in data
        assert "evidence" in data
        assert "disclaimer" in data
        assert len(data["disclaimer"]) > 0

    def test_assess_evidence_complete(self, client, user_with_data):
        """Evidence dict contains all required fields."""
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 300_000, "annual_interest_rate": 10.0, "tenure_months": 36},
            headers=user_with_data,
        )
        ev = resp.json()["evidence"]
        assert "monthly_reliable_income" in ev
        assert "existing_fixed_obligations" in ev
        assert "hypothetical_emi" in ev
        assert "essential_expense" in ev
        assert "foir" in ev
        assert "disposable_income_after_loan" in ev

    def test_capacity_returns_scenarios(self, client, user_with_data):
        """GET /capacity returns illustrative scenarios."""
        resp = client.get(
            "/loan-recommendation/capacity",
            headers=user_with_data,
        )
        assert resp.status_code == 200
        data = resp.json()

        assert "scenarios" in data
        assert len(data["scenarios"]) > 0
        assert "disclaimer" in data

        # Check scenario structure
        scenario = data["scenarios"][0]
        assert "tenure_months" in scenario
        assert "annual_interest_rate" in scenario
        assert "max_safe_emi" in scenario
        assert "max_safe_principal" in scenario
        assert scenario["rate_label"] == "illustrative"

    def test_capacity_scales_with_income(self, client, user_with_data):
        """Scenarios should produce non-zero principals for a user
        with positive income and low obligations.
        """
        resp = client.get(
            "/loan-recommendation/capacity",
            headers=user_with_data,
        )
        data = resp.json()

        for scenario in data["scenarios"]:
            # User has 75k income, 8k obligations → room for EMI
            assert scenario["max_safe_emi"] > 0
            assert scenario["max_safe_principal"] > 0

    def test_assess_validation_rejects_bad_input(self, client, user_with_data):
        """Pydantic validation rejects invalid inputs."""
        # Negative loan amount
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": -100, "annual_interest_rate": 10.0, "tenure_months": 36},
            headers=user_with_data,
        )
        assert resp.status_code == 422

        # Zero tenure
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 100_000, "annual_interest_rate": 10.0, "tenure_months": 0},
            headers=user_with_data,
        )
        assert resp.status_code == 422

    def test_assess_includes_framing_field(self, client, user_with_data):
        """POST /assess response includes a correctly-populated framing field."""
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 300_000, "annual_interest_rate": 10.0, "tenure_months": 36},
            headers=user_with_data,
        )
        assert resp.status_code == 200
        data = resp.json()

        assert "framing" in data
        framing = data["framing"]
        assert "framing_hint" in framing
        assert "risk_category_used" in framing
        assert "risk_profile_available" in framing
        assert isinstance(framing["framing_hint"], str)
        assert len(framing["framing_hint"]) > 0

    def test_assess_framing_without_risk_profile(self, client, user_with_data):
        """User with no risk profile gets valid response with
        risk_profile_available=false (not an error)."""
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 300_000, "annual_interest_rate": 10.0, "tenure_months": 36},
            headers=user_with_data,
        )
        assert resp.status_code == 200
        data = resp.json()

        framing = data["framing"]
        assert framing["risk_profile_available"] is False
        assert framing["risk_category_used"] == "Moderate"  # DEFAULT fallback


# ── With risk profile ───────────────────────────────────────────────────────

@pytest.fixture
def user_with_data_and_profile(client, auth_headers, mongo_db, recent_complete_months):
    """Insert synthetic monthly summaries AND a risk profile for the user."""
    import asyncio
    from bson import ObjectId
    from datetime import datetime, timezone

    resp = client.get("/auth/me", headers=auth_headers)
    user_id = ObjectId(resp.json()["id"])

    now = datetime.now(tz=timezone.utc)

    # Insert monthly summaries (same as user_with_data)
    summaries = []
    for month in recent_complete_months:
        summaries.append({
            "user_id": user_id,
            "month": month,
            "is_partial_month": False,
            "total_income": 75_000.0,
            "loan_reliable_income": 65_000.0,
            "loan_fixed_obligations": 8_000.0,
            "loan_essential_expense": 20_000.0,
            "salary_income": 65_000.0,
            "other_income": 10_000.0,
            "total_essential": 20_000.0,
            "total_discretionary": 15_000.0,
            "total_savings": 5_000.0,
            "total_recurring_obligation": 8_000.0,
            "total_social_transfer": 5_000.0,
            "total_unclassified_cash": 0.0,
            "total_unclassified": 0.0,
            "net": 55_000.0,
            "savings_rate": 6.7,
            "recomputed_at": now,
        })

    # Insert risk profile
    risk_profile = {
        "user_id": user_id,
        "final_category": "Conservative",
        "tolerance_category": "Conservative",
        "tolerance_score": 8,
        "capacity_category": "Moderate",
        "computed_at": now,
    }

    async def insert():
        await mongo_db.monthly_summaries.insert_many(summaries)
        await mongo_db.user_risk_profiles.insert_one(risk_profile)

    asyncio.run(insert())
    return auth_headers


class TestWithRiskProfile:
    """Test framing when a user has a stored risk profile."""

    def test_assess_framing_with_profile(self, client, user_with_data_and_profile):
        """User WITH a stored risk profile gets risk_profile_available=true
        and the category-appropriate framing_hint."""
        resp = client.post(
            "/loan-recommendation/assess",
            json={"loan_amount": 300_000, "annual_interest_rate": 10.0, "tenure_months": 36},
            headers=user_with_data_and_profile,
        )
        assert resp.status_code == 200
        data = resp.json()

        framing = data["framing"]
        assert framing["risk_profile_available"] is True
        assert framing["risk_category_used"] == "Conservative"
        assert isinstance(framing["framing_hint"], str)
        assert len(framing["framing_hint"]) > 0


class TestSchemesEndpoint:
    def test_schemes_synthesis_fallback(self, client, user_with_data_and_profile, monkeypatch, mongo_db):
        import asyncio
        asyncio.run(mongo_db.loan_schemes.insert_one({"loan_type": "home", "institution": "Test Bank", "product_name": "Test Home Loan", "interest_rate_min": 8.5, "interest_rate_max": 9.5, "min_income_monthly": 10000}))

        from app.services import llm_gateway
        from groq import APIStatusError
        import httpx

        def mock_call_llm(*args, **kwargs):
            request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
            response = httpx.Response(400, request=request, content=b'{"error": {"message": "json_validate_failed", "type": "invalid_request_error"}}')
            raise APIStatusError("json_validate_failed", response=response, body=response.json())
            
        monkeypatch.setattr(llm_gateway, "call_llm_with_fallback", mock_call_llm)

        resp = client.post(
            "/loan-recommendation/schemes",
            json={"loan_type": "home", "loan_amount": 500000, "tenure_months": 120},
            headers=user_with_data_and_profile,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "synthesis" in data
        assert data["synthesis"] == "Recommendations are based on your risk profile and current financial summary."
        
        schemes = data.get("schemes", [])
        assert len(schemes) > 0
        for scheme in schemes:
            assert scheme.get("reason_for_recommendation") == "Selected based on your financial profile."

    def test_all_schemes_catalog(self, client, user_with_data_and_profile, mongo_db):
        import asyncio
        asyncio.run(mongo_db.loan_schemes.insert_one({
            "loan_type": "vehicle_four_wheeler",
            "institution": "Auto Finance Corp",
            "product_name": "DriveEasy Car Loan",
            "interest_rate_min": 7.5,
            "interest_rate_max": 8.5,
            "processing_fee_type": "waived",
            "min_income_monthly": 10000,
            "special_features": ["Zero processing fee"]
        }))

        # Test with loan_type='car' to verify car -> vehicle_four_wheeler mapping
        resp = client.get(
            "/loan-recommendation/all-schemes?loan_type=car&loan_amount=400000&tenure_months=48",
            headers=user_with_data_and_profile,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "schemes" in data
        assert len(data["schemes"]) > 0
        scheme = data["schemes"][0]
        assert scheme["institution"] == "Auto Finance Corp"
        assert scheme["product_name"] == "DriveEasy Car Loan"
        assert scheme["emi"] > 0
        assert scheme["total_cost"] > 0
        assert scheme["processing_fee_amount"] == 0
        assert scheme["processing_fee_missing"] is False
        assert scheme["total_cost"] == scheme["repayment_before_fees"]
        assert scheme["reason_for_recommendation"] is None



@pytest.mark.anyio
async def test_legacy_months_use_confirmed_income_and_count_emis_once(
    client, auth_headers, registered_user, mongo_db, recent_complete_months,
):
    from bson import ObjectId

    uid = ObjectId(registered_user[0]["id"])
    months = recent_complete_months[-3:]
    await mongo_db.monthly_summaries.insert_many([
        {"user_id": uid, "month": month, "is_partial_month": False,
         "total_income": 90_000, "total_essential": 28_000, "total_recurring_obligation": 0}
        for month in months
    ])
    activity = [
        ("salary", "Salary/Income", "rule", 50_000, False, None),
        ("recurring", "Transfer", "rule", 10_000, False, "Recurring Income"),
        ("guessed", "Salary/Income", "llm_fallback", 15_000, False, None),
        ("deposit", "Cash Deposit", "rule", 5000, False, None),
        ("reversal", "UPI Reversal", "rule", 1000, False, None),
        ("interest", "Interest & Cashback", "rule", 100, False, None),
        ("unclear", "Transfer", "rule", 10_000, False, None),
        ("emi", "Loan/EMI", "rule", 8000, True, None),
        ("groceries", "Groceries", "rule", 20_000, True, None),
    ]
    await mongo_db.transactions.insert_many([
        {"_id": f"{month}-{key}", "user_id": uid, "date": f"{month}-05",
         "category": category, "source": source, "amount": amount, "is_expense": debit,
         "manual_category": manual}
        for month in months for key, category, source, amount, debit, manual in activity
    ])
    response = client.post("/loan-recommendation/assess", headers=auth_headers, json={
        "loan_amount": 60_000, "annual_interest_rate": 0, "tenure_months": 12,
    })
    assert response.status_code == 200, response.text
    result = response.json()
    evidence = result["evidence"]
    assert evidence["monthly_reliable_income"] == 60_000
    assert evidence["existing_fixed_obligations"] == 8000
    assert evidence["essential_expense"] == 20_000
    assert result["disposable_income_after_loan"] == 27_000
    assert result["foir"] == pytest.approx(13_000 / 60_000, abs=0.0001)

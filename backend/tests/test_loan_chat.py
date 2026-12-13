from bson import ObjectId
import pytest

from app.ml.chat_response_schema import StructuredResponseModel
from app.services.loan_chat import LoanChatRequest, parse_loan_request


@pytest.mark.parametrize(("prompt", "expected"), [
    ("I want a loan of Rs.9 lakhs for buying a car", LoanChatRequest("car", 900000, None, None)),
    ("Show a car loan of INR 9,00,000 at 8.5% for 4 years.", LoanChatRequest("car", 900000, 48, 8.5)),
    ("Find a ₹8.5L auto loan for 36 months at 0%", LoanChatRequest("car", 850000, 36, 0)),
    ("I need a loan to buy a car for ₹9,00,000", LoanChatRequest("car", 900000, None, None)),
    ("I want a personal loan of 50,000 for a car", LoanChatRequest("personal", 50000, None, None)),
    ("I can put ₹9 lakh towards a car loan", None),
    ("Can I afford a car loan? I earn ₹50,000 per month.", None),
    ("What is a car loan?", None),
    ("Show a car loan of -900000", None),
    ("Car loan for 5 years", None),
    ("Car loan for 9 lakhs for 0 years", None),
])
def test_parse_loan_request(prompt, expected):
    assert parse_loan_request(prompt) == expected


def test_loan_attachment_is_server_supplied():
    assert "loan_scenario" not in StructuredResponseModel.model_json_schema()["properties"]
    assert "loan_options" not in StructuredResponseModel.model_json_schema()["properties"]


@pytest.mark.anyio
@pytest.mark.parametrize(("monthly_income", "explicit_terms"), [
    (None, False), (90000, False), (None, True), (30000, True), (90000, True),
])
async def test_car_loan_chat_shows_available_products_and_restores_chart(
    client, auth_headers, mongo_db, registered_user, monkeypatch,
    recent_complete_months, monthly_income, explicit_terms,
):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    owner = ObjectId(registered_user[0]["id"])
    if monthly_income is not None:
        await mongo_db.monthly_summaries.insert_many([
            {
                "user_id": owner, "month": month, "is_partial_month": False,
                "total_income": monthly_income, "total_essential": 25000, "total_recurring_obligation": 0,
                "loan_reliable_income": monthly_income, "loan_fixed_obligations": 0,
                "loan_essential_expense": 25000,
            }
            for month in recent_complete_months[-3:]
        ])
    car = {
        "institution": "Test Lender", "product_name": "Car Finance",
        "loan_type": "vehicle_four_wheeler", "interest_rate_min": 9.5,
        "interest_rate_max": 10, "loan_amount_max": 1_500_000, "tenure_max_months": 84,
        "processing_fee_type": "waived", "last_verified_date": "2026-09-27",
        "source_url": "https://example.org/car-finance",
    }
    await mongo_db.loan_schemes.insert_many([
        car,
        {**car, "product_name": "Premium Car Loan", "min_income_monthly": 120_000},
        {**car, "product_name": "Small Car Loan", "loan_amount_max": 800_000},
        {**car, "product_name": "Short Car Loan", "tenure_max_months": 36},
        {**car, "product_name": "Motorcycle Finance", "loan_type": "vehicle_two_wheeler"},
    ])

    prompt = "I want a loan of Rs.9 lakhs for buying a car"
    if explicit_terms:
        prompt += " for 5 years at 9.25%"
    response = client.post(
        "/chat/messages", headers=auth_headers,
        json={"message": prompt},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    if explicit_terms:
        assert body["tool_calls_used"] == ["get_loan_schemes_tool"]
        assert "9.25% annual interest" in body["reply"]
    else:
        assert body["tool_calls_used"] is None
        assert "60 months (assumed)" in body["reply"]
        assert "10% annual interest (illustrative)" in body["reply"]
    structure = body["structured_response"]
    scenario = structure["loan_scenario"]
    assert scenario["loan_amount"] == 900000
    assert scenario["annual_interest_rate"] == (9.25 if explicit_terms else 10)
    assert scenario["tenure_months"] == 60
    options = structure["loan_options"]
    assert options["loan_amount"] == (900000 if explicit_terms else None)
    assert options["tenure_months"] == (60 if explicit_terms else None)
    expected = ["Car Finance", "Premium Car Loan"]
    if not explicit_terms:
        expected.append("Short Car Loan")
    assert [scheme["product_name"] for scheme in options["available_schemes"]] == expected
    product = options["available_schemes"][0]
    assert product["interest_rate_min"] == 9.5
    assert product["emi"] == (19122.34 if explicit_terms else None)
    assert options["message"] not in body["reply"]
    if explicit_terms and monthly_income == 90000:
        assert options["verdict"] == "recommended"
        assert [scheme["product_name"] for scheme in structure["schemes"]] == ["Car Finance"]
        assert structure["schemes"][0]["emi"] == 19122.34
    else:
        assert structure["schemes"] is None
        expected_verdict = (
            "parameters_required" if not explicit_terms else
            "insufficient_data" if monthly_income is None else "not_recommended"
        )
        assert options["verdict"] == expected_verdict

    history = client.get(f"/chat/conversations/{body['conversation_id']}", headers=auth_headers)
    assert history.status_code == 200
    saved = history.json()["messages"][-1]["structured_response"]
    assert saved["loan_scenario"] == scenario
    assert saved["loan_options"] == options

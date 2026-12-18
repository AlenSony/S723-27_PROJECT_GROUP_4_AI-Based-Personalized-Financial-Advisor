"""
Tests for the Statement Upload API.

FastAPI's TestClient executes BackgroundTasks *synchronously* before returning
the response, so there is no need to poll or sleep — by the time the upload
response arrives, the background job has already completed.  Where we want to
test a mid-processing state (status == "processing") we inject a stub job
directly into the store.

Coverage:
  1.  Upload valid CSV → 202 + job_id
  2.  Upload valid CSV → job reaches "done" + result has correct shape
  3.  Invalid file extension → 400 (before a job is created)
  4.  File too large → 413 (before a job is created)
  5.  GET /result while status == "processing" → 409 Conflict
  6.  GET /status with unknown job_id → 404
  7.  GET /result with unknown job_id → 404
  8.  Malformed CSV (missing required columns) → job status "failed" with a clear error
"""

import io
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.main import app
from app.db.mongo import get_database


def test_only_upi_debit_with_purpose_memo_reaches_fallback(monkeypatch, mock_categorizer):
    import pandas as pd
    from app.api.routes import statements

    provider = MagicMock()
    provider.categorize.return_value = {"category": "Food & Delivery", "confidence": 0.95}
    monkeypatch.setattr(statements, "get_llm_fallback_provider", lambda: provider)
    mock_categorizer.categorize.return_value = {
        "category": "Transfer", "source": "rule", "confidence": 1.0,
    }
    entries = [
        ("DR", "lunch contribution order 123456", 100, 0),
        ("DR", "Paid", 100, 0),
        ("CR", "lunch contribution", 0, 100),
    ]
    df = pd.DataFrame([
        {"description": f"UPI/{direction}/123456789012/Person/BANK/private@upi/{memo}",
         "transaction_date": "2026-06-01", "payee_id": "private@upi",
         "debit_amount": debit, "credit_amount": credit}
        for direction, memo, debit, credit in entries
    ])
    result = statements._categorize(df, "upi-memo")
    assert result["category"].tolist() == ["Food & Delivery", "Transfer", "Transfer"]
    provider.categorize.assert_called_once()
    assert provider.categorize.call_args.kwargs["memo"] == "lunch contribution order"
    assert provider.categorize.call_args.kwargs["upi_debit"] is True


@pytest.mark.parametrize("category", ["Cash Deposit", "UPI Reversal"])
def test_non_income_credits_stay_visible_without_inflating_income(category):
    from app.api.routes.statements import _build_result

    transactions = [
        {"date": f"2026-0{month}-05", "description": category,
         "category": category, "amount": 1000.0, "is_expense": False, "payee_id": "test-payee"}
        for month in (4, 5, 6)
    ]
    transactions.append(
        {"date": "2026-06-05", "description": "Interest credit",
         "category": "Interest & Cashback", "amount": 25.0, "is_expense": False}
    )
    result = _build_result(transactions)
    assert len(result["transactions"]) == 4
    assert result["total_income"] == 25.0
    monthly = result["monthly_report"]
    assert sum(row["total_income"] for row in monthly["monthly"]) == 25.0
    assert monthly["recurring_income_sources"] == {}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Minimal valid CSV that matches the financial_data.csv schema the API requires.
VALID_CSV_CONTENT = (
    "transaction_date,description,debit_amount,credit_amount,balance,payee_id\n"
    "2026-04-02,UPI/SWIGGY FOOD DELIVERY,450.0,0.0,49550.0,swiggy@upi\n"
    "2026-04-05,NEFT SALARY CREDIT,0.0,75000.0,124550.0,\n"
    "2026-04-07,POS AMAZON RETAIL,2499.0,0.0,122051.0,\n"
)

# CSV that is missing required columns.
MISSING_COLS_CSV = "description,amount\nSwiggy,450\n"

# Not a real file — just raw bytes that aren't valid CSV/PDF.
MALFORMED_CSV = "this,is,not,valid\ncontent without required columns\n"


def _upload_csv(client, headers, content: str = VALID_CSV_CONTENT, filename: str = "statement.csv"):
    """Upload a CSV and return the response."""
    file_bytes = io.BytesIO(content.encode())
    response = client.post(
        "/statements/upload",
        files={"file": (filename, file_bytes, "text/csv")},
        headers=headers,
    )
    return response


async def _inject_processing_job(user_id: str) -> str:
    """Directly insert a job with status='processing' into MongoDB.
    Used for the 409-while-processing test to avoid race conditions.
    """
    db = get_database()
    doc = {
        "user_id": user_id,
        "status": "processing",
        "filename": "test.csv",
        "error": None,
        "result": None,
        "created_at": datetime.now(tz=timezone.utc),
    }
    result = await db.statements.insert_one(doc)
    return str(result.inserted_id)


# ---------------------------------------------------------------------------
# Fixture: patch ExpenseCategorizer so tests never need the trained .joblib
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def mock_categorizer():
    """Stub ExpenseCategorizer so tests don't require the trained model artifact."""
    mock = MagicMock()
    mock.categorize.return_value = {
        "category": "Food & Delivery",
        "source": "rule",
        "confidence": 1.0,
        "normalized_text": "swiggy food",
    }
    with patch("app.api.routes.statements.ExpenseCategorizer", return_value=mock):
        yield mock


@pytest.fixture(autouse=True)
def mock_llm_provider():
    """Stub the LLM provider so tests don't need GROQ_API_KEY."""
    with patch(
        "app.api.routes.statements.get_llm_fallback_provider",
        side_effect=Exception("LLM provider not configured in test"),
    ):
        yield


# ---------------------------------------------------------------------------
# Test 1: Upload valid CSV → 202 + job_id
# ---------------------------------------------------------------------------

def test_upload_valid_csv_returns_202_and_job_id(client, auth_headers):
    resp = _upload_csv(client, auth_headers)
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert "job_id" in body
    # job_id should be a valid ObjectId string
    assert ObjectId.is_valid(body["job_id"])


def test_review_suggests_categories_from_previous_upload_corrections(client, auth_headers, mock_categorizer):
    mock_categorizer.categorize.return_value = {
        "category": "Transfer", "source": "rule", "confidence": 1.0,
    }
    header = "transaction_date,description,debit_amount,credit_amount\n"
    original = "2026-04-01,UPI/DR/123456789012/Example Person/SBIN/person@upi/Paid,5000,0\n"
    later = (
        "2026-05-01,UPI/DR/223456789012/Example Person/SBIN/PERSON@UPI/Paid,5200,0\n"
        "2026-05-02,UPI/CR/323456789012/Example Person/SBIN/person@upi/Paid,0,100\n"
        "2026-05-03,UPI/DR/423456789012/Example Person/SBIN/other@upi/Paid,100,0\n"
    )
    review_path = "/transactions/review?group_upi=true"

    def correct(transaction_id, category):
        response = client.post("/transactions/categorize/correct-batch", headers=auth_headers, json={
            "changes": [{"transaction_id": transaction_id, "corrected_category": category}],
        })
        assert response.status_code == 200, response.text

    assert _upload_csv(client, auth_headers, header + original).status_code == 202
    review = client.get(review_path, headers=auth_headers).json()
    assert len(review["transactions"]) == 1
    correct(review["transactions"][0]["transaction_id"], "Rent")

    response = _upload_csv(client, auth_headers, header + later)
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    report = client.get(f"/statements/result/{job_id}", headers=auth_headers).json()
    assert {row["category"] for row in report["transactions"]} == {"Transfer"}

    review = client.get(review_path, headers=auth_headers).json()
    by_date = {row["date"]: row for row in review["transactions"]}
    matching = by_date["2026-05-01"]
    assert matching["suggested_category"] == "Rent"
    assert matching["category"] == "Transfer"
    assert matching["manual_category"] is None
    assert "suggested_category" not in by_date["2026-05-02"]
    assert "suggested_category" not in by_date["2026-05-03"]
    search = client.post("/transactions/review/search", headers=auth_headers, json={"search": "person@upi"}).json()
    assert [row["date"] for row in search["transactions"] if row.get("suggested_category")] == ["2026-05-01"]

    password = "securepassword123"
    credentials = {"email": "other-review@example.com", "password": password}
    assert client.post("/auth/register", json={**credentials, "name": "Other User"}).status_code == 201
    token = client.post("/auth/login", json=credentials).json()["access_token"]
    other_headers = {"Authorization": f"Bearer {token}"}
    assert _upload_csv(client, other_headers, header + later).status_code == 202
    other_review = client.get(review_path, headers=other_headers).json()
    assert len(other_review["transactions"]) == 3
    assert all("suggested_category" not in row for row in other_review["transactions"])

    correct(matching["transaction_id"], "Shopping")
    third = "2026-06-01,UPI/DR/523456789012/Example Person/SBIN/person@upi/Paid,5300,0\n"
    assert _upload_csv(client, auth_headers, header + third).status_code == 202
    review = client.get(review_path, headers=auth_headers).json()
    june = next(row for row in review["transactions"] if row["date"] == "2026-06-01")
    assert "suggested_category" not in june


def test_corrections_cover_history_and_new_uploads_and_conflicts_reopen_matches(client, auth_headers, mock_categorizer):
    mock_categorizer.categorize.return_value = {"category": "Transfer", "source": "rule", "confidence": 1.0}
    path = "/transactions/review"

    def upload(*days):
        csv = "transaction_date,description,debit_amount,credit_amount\n" + "".join(
            f"2026-05-{day:02},UPIOUT/1234567890{day:02}/shop@upi/Paid,125,0\n" for day in days)
        job = _upload_csv(client, auth_headers, csv).json()["job_id"]
        return client.get(f"/statements/result/{job}", headers=auth_headers).json()["transactions"]

    def review():
        return client.get(path + "?group_upi=true", headers=auth_headers).json()["transactions"]

    def correct(row, category):
        response = client.post("/transactions/categorize/correct", headers=auth_headers, json={
            "transaction_id": row["transaction_id"], "corrected_category": category})
        assert response.status_code == 200

    upload(1, 2, 3, 4)
    rows = review()
    correct(rows[0], "Rent")
    correct(rows[0], "Rent")
    assert review()[0]["confirmation_count"] == 1
    correct(rows[1], "Rent")
    assert upload(5)[0]["category"] == "Transfer"
    assert review()[0]["confirmation_count"] == 2
    correct(rows[2], "Rent")
    assert review() == []
    assert upload(5)[0]["category"] == "Rent"
    assert upload(6)[0]["category"] == "Rent"
    assert upload(6)[0]["category"] == "Rent"
    active = client.get(path + "/automation", headers=auth_headers).json()["rules"][0]
    assert (active["confirmation_count"], active["assigned_count"]) == (3, 3)
    assert len(review()) == 0
    correct(rows[2], "Groceries")
    assert upload(7)[0]["category"] == "Transfer"
    pending = review()
    assert len(pending) == 4
    assert all(row["learning_mode"] == "conflict" and "suggested_category" not in row for row in pending)


# ---------------------------------------------------------------------------
# Test 2: Upload valid CSV → result has correct shape after background task
# ---------------------------------------------------------------------------

def test_upload_csv_result_has_correct_shape(client, auth_headers):
    resp = _upload_csv(client, auth_headers)
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    # Background task has already run (TestClient is synchronous)
    status_resp = client.get(f"/statements/status/{job_id}", headers=auth_headers)
    assert status_resp.status_code == 200
    status_body = status_resp.json()
    assert status_body["status"] == "done", f"Unexpected status: {status_body}"

    result_resp = client.get(f"/statements/result/{job_id}", headers=auth_headers)
    assert result_resp.status_code == 200
    result = result_resp.json()

    # Top-level keys
    assert "transactions" in result
    assert "category_totals" in result
    assert "total_spend" in result
    assert "total_income" in result

    # Numeric totals are floats
    assert isinstance(result["total_spend"], (int, float))
    assert isinstance(result["total_income"], (int, float))

    # The sample has 2 debits (450 + 2499) and 1 credit (75000)
    assert abs(result["total_spend"] - 2949.0) < 0.01
    assert abs(result["total_income"] - 75000.0) < 0.01

    # Each transaction has the expected fields
    for txn in result["transactions"]:
        assert "date" in txn
        assert "description" in txn
        assert "amount" in txn
        assert "category" in txn
        assert "is_expense" in txn
        assert isinstance(txn["is_expense"], bool)
        assert isinstance(txn["amount"], (int, float))

    # Category totals — each has category, total, percentage
    for ct in result["category_totals"]:
        assert "category" in ct
        assert "total" in ct
        assert "percentage" in ct
        assert 0.0 <= ct["percentage"] <= 100.0


# ---------------------------------------------------------------------------
# Test 3: Invalid file extension → 400 (no job created)
# ---------------------------------------------------------------------------

def test_upload_invalid_extension_rejected(client, auth_headers):
    resp = client.post(
        "/statements/upload",
        files={"file": ("statement.txt", io.BytesIO(b"dummy"), "text/plain")},
        headers=auth_headers,
    )
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Test 4: File too large → 413 (no job created)
# ---------------------------------------------------------------------------

def test_upload_too_large_rejected(client, auth_headers):
    from app.api.routes.statements import MAX_FILE_SIZE_BYTES

    big_content = b"x" * (MAX_FILE_SIZE_BYTES + 1)
    resp = client.post(
        "/statements/upload",
        files={"file": ("big.csv", io.BytesIO(big_content), "text/csv")},
        headers=auth_headers,
    )
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Test 5: GET /result while status == "processing" → 409 Conflict
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_result_while_processing_returns_409(client, auth_headers, registered_user, mongo_db):
    user_data, _ = registered_user
    job_id = await _inject_processing_job(user_data["id"])
    resp = client.get(f"/statements/result/{job_id}", headers=auth_headers)
    assert resp.status_code == 409
    assert "not ready" in resp.json()["detail"].lower() or "still being processed" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Test 6: Unknown job_id on /status → 404
# ---------------------------------------------------------------------------

def test_status_unknown_job_returns_404(client, auth_headers):
    fake_id = str(ObjectId())
    resp = client.get(f"/statements/status/{fake_id}", headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Test 7: Unknown job_id on /result → 404
# ---------------------------------------------------------------------------

def test_result_unknown_job_returns_404(client, auth_headers):
    fake_id = str(ObjectId())
    resp = client.get(f"/statements/result/{fake_id}", headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Test 8: Malformed CSV (missing required columns) → job status "failed"
# ---------------------------------------------------------------------------

def test_upload_missing_columns_csv_sets_failed_status(client, auth_headers):
    resp = _upload_csv(client, auth_headers, content=MISSING_COLS_CSV, filename="bad_cols.csv")
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    status_resp = client.get(f"/statements/status/{job_id}", headers=auth_headers)
    assert status_resp.status_code == 200
    body = status_resp.json()

    assert body["status"] == "failed", f"Expected 'failed', got: {body}"
    assert body["error"] is not None
    # Error should mention the missing columns in a user-friendly way
    assert "missing" in body["error"].lower() or "required" in body["error"].lower()

    # Result endpoint should return 409 (not 500 / unhandled exception)
    result_resp = client.get(f"/statements/result/{job_id}", headers=auth_headers)
    assert result_resp.status_code == 409


def test_cumulative_summary_requires_auth(client):
    assert client.get("/statements/summary").status_code == 401


def test_cumulative_summary_empty(client, auth_headers):
    response = client.get("/statements/summary", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {
        "monthly": [], "recurring_income_sources": {}, "transactions_needing_review": 0,
    }


def test_cumulative_summary_deduplicates_overlapping_uploads(client, auth_headers):
    first = _upload_csv(client, auth_headers)
    overlapping = VALID_CSV_CONTENT + "2026-04-08,RENT,1200.0,0.0,120851.0,landlord\n"
    second = _upload_csv(client, auth_headers, content=overlapping, filename="overlap.csv")
    third = _upload_csv(client, auth_headers, content=overlapping, filename="reupload.csv")
    for upload in (first, second, third):
        assert upload.status_code == 202
        status = client.get(f"/statements/status/{upload.json()['job_id']}", headers=auth_headers)
        assert status.json()["status"] == "done", status.text

    response = client.get("/statements/summary", headers=auth_headers)
    assert response.status_code == 200, response.text
    month = response.json()["monthly"][0]
    assert month["month"] == "2026-04"
    assert month["total_income"] == 75000
    assert month["total_expenditure"] == 4149
    assert sum(month["expenditure_by_category"].values()) == 4149
    assert month["net"] == 70851


@pytest.mark.anyio
async def test_cumulative_summary_uses_all_history_and_only_current_user(client, auth_headers, registered_user, mongo_db):
    from app.db.transactions_repository import upsert_transactions

    owner = registered_user[0]["id"]
    for month in ("01", "02", "03"):
        await upsert_transactions(owner, f"job-{month}", [{
            "date": f"2026-{month}-02", "amount": 100, "is_expense": True,
            "category": "Shopping", "description": f"Purchase {month}",
        }])
    await upsert_transactions(ObjectId(), "other-job", [{
        "date": "2026-02-02", "amount": 999999, "is_expense": True,
        "category": "Shopping", "description": "Other user",
    }])
    # The cumulative endpoint reads unique transactions, not a page of job results.
    await mongo_db.statements.insert_many([
        {"user_id": owner, "created_at": datetime.now(timezone.utc), "status": "done"}
        for _ in range(55)
    ])
    response = client.get("/statements/summary", headers=auth_headers)
    assert response.status_code == 200, response.text
    months = response.json()["monthly"]
    assert [m["month"] for m in months] == ["2026-01", "2026-02", "2026-03"]
    assert [m["total_expenditure"] for m in months] == [100, 100, 100]
    assert [m["is_partial_month"] for m in months] == [True, False, True]


def test_cumulative_summary_counts_only_pending_reviews(client, auth_headers, monkeypatch):
    from app.api.routes import statements

    async def ledger(user_id):
        return [
            {"date": "2026-10-01", "amount": 100, "category": "Shopping",
             "is_expense": True, "needs_review": True},
            {"date": "2026-10-02", "amount": 200, "category": "Own Account Transfer",
             "is_expense": True, "is_internal_transfer": True, "needs_review": False},
            {"date": "2026-10-03", "amount": 300, "category": "Shopping",
             "is_expense": True, "manual_category": "Shopping", "needs_review": False},
            {"date": "2026-10-04", "amount": 400, "category": "Unverified",
             "is_expense": False, "needs_review": True},
        ]

    monkeypatch.setattr(statements, "get_user_transactions", ledger)
    response = client.get("/statements/summary", headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["transactions_needing_review"] == 2
    assert response.json()["monthly"][0]["total_expenditure"] == 400

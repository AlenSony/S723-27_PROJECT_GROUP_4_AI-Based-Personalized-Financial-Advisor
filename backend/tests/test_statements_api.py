"""
Tests for the Statement Upload API.

FastAPI's TestClient executes BackgroundTasks *synchronously* before returning
the response, so there is no need to poll or sleep — by the time the upload
response arrives, the background job has already completed.  Where we want to
test a mid-processing state (status == "processing") we inject a stub job
directly into the store.

Coverage:
  1.  Upload valid CSV → 202 + job_id UUID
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
from fastapi.testclient import TestClient

from app.main import app

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

client = TestClient(app)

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


def _upload_csv(content: str = VALID_CSV_CONTENT, filename: str = "statement.csv") -> dict:
    """Upload a CSV and return the JSON response body."""
    file_bytes = io.BytesIO(content.encode())
    response = client.post(
        "/statements/upload",
        files={"file": (filename, file_bytes, "text/csv")},
    )
    return response


def _inject_processing_job() -> str:
    """Directly insert a job with status='processing' into the store.
    Used for the 409-while-processing test to avoid race conditions.
    """
    from app.api.routes.statements import _jobs, _jobs_lock

    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {
            "status": "processing",
            "error": None,
            "result": None,
            "created_at": datetime.now(tz=timezone.utc),
        }
    return job_id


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

def test_upload_valid_csv_returns_202_and_job_id():
    resp = _upload_csv()
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert "job_id" in body
    # Verify it's a valid UUID (raises ValueError if not)
    uuid.UUID(body["job_id"])


# ---------------------------------------------------------------------------
# Test 2: Upload valid CSV → result has correct shape after background task
# ---------------------------------------------------------------------------

def test_upload_csv_result_has_correct_shape():
    resp = _upload_csv()
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    # Background task has already run (TestClient is synchronous)
    status_resp = client.get(f"/statements/status/{job_id}")
    assert status_resp.status_code == 200
    status_body = status_resp.json()
    assert status_body["status"] == "done", f"Unexpected status: {status_body}"

    result_resp = client.get(f"/statements/result/{job_id}")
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

def test_upload_invalid_extension_rejected():
    from app.api.routes.statements import _jobs

    before = set(_jobs.keys())
    resp = client.post(
        "/statements/upload",
        files={"file": ("statement.txt", io.BytesIO(b"dummy"), "text/plain")},
    )
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]

    # No job should have been created
    after = set(_jobs.keys())
    assert before == after


# ---------------------------------------------------------------------------
# Test 4: File too large → 413 (no job created)
# ---------------------------------------------------------------------------

def test_upload_too_large_rejected():
    from app.api.routes.statements import _jobs, MAX_FILE_SIZE_BYTES

    before = set(_jobs.keys())
    big_content = b"x" * (MAX_FILE_SIZE_BYTES + 1)
    resp = client.post(
        "/statements/upload",
        files={"file": ("big.csv", io.BytesIO(big_content), "text/csv")},
    )
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"].lower()

    after = set(_jobs.keys())
    assert before == after


# ---------------------------------------------------------------------------
# Test 5: GET /result while status == "processing" → 409 Conflict
# ---------------------------------------------------------------------------

def test_result_while_processing_returns_409():
    job_id = _inject_processing_job()
    resp = client.get(f"/statements/result/{job_id}")
    assert resp.status_code == 409
    assert "not ready" in resp.json()["detail"].lower() or "still being processed" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Test 6: Unknown job_id on /status → 404
# ---------------------------------------------------------------------------

def test_status_unknown_job_returns_404():
    resp = client.get("/statements/status/does-not-exist-uuid")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Test 7: Unknown job_id on /result → 404
# ---------------------------------------------------------------------------

def test_result_unknown_job_returns_404():
    resp = client.get("/statements/result/does-not-exist-uuid")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Test 8: Malformed CSV (missing required columns) → job status "failed"
# ---------------------------------------------------------------------------

def test_upload_missing_columns_csv_sets_failed_status():
    resp = _upload_csv(content=MISSING_COLS_CSV, filename="bad_cols.csv")
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    status_resp = client.get(f"/statements/status/{job_id}")
    assert status_resp.status_code == 200
    body = status_resp.json()

    assert body["status"] == "failed", f"Expected 'failed', got: {body}"
    assert body["error"] is not None
    # Error should mention the missing columns in a user-friendly way
    assert "missing" in body["error"].lower() or "required" in body["error"].lower()

    # Result endpoint should return 409 (not 500 / unhandled exception)
    result_resp = client.get(f"/statements/result/{job_id}")
    assert result_resp.status_code == 409

"""
Pytest fixtures: synthetic bank statement PDFs, raw table data, and
MongoDB/auth fixtures for integration tests.

Shared infrastructure
---------------------
- ``mongo_db``: Patches ``app.db.mongo`` to use an in-memory mongomock-motor
  database.  Every test that imports ``client`` (the TestClient) gets an
  isolated MongoDB automatically — no real MongoDB server required.

- ``registered_user`` / ``auth_headers``: Convenience fixtures that
  register a user and return JWT auth headers so statement/auth tests
  can focus on business logic rather than setup boilerplate.
"""
import io
import os
from pathlib import Path
import sys
from unittest.mock import MagicMock

_BACKEND_DIR = str(Path(__file__).resolve().parents[1])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

if "fitz" not in sys.modules:
    try:
        import fitz
    except ImportError:
        sys.modules["fitz"] = MagicMock()

import pytest


@pytest.fixture
def recent_complete_months():
    from datetime import date, timedelta

    cursor = date.today().replace(day=1)
    months = []
    for _ in range(4):
        cursor = (cursor - timedelta(days=1)).replace(day=1)
        months.append(cursor.strftime("%Y-%m"))
    return sorted(months)

# ── Fixture: mongomock-motor database ────────────────────────────────────────

@pytest.fixture(autouse=True)
def mongo_db(monkeypatch):
    """Patch app.db.mongo to use an in-memory mongomock-motor database.

    This fixture is ``autouse=True`` so every test automatically gets a
    clean database — no real MongoDB server is needed.
    """
    from mongomock_motor import AsyncMongoMockClient

    mock_client = AsyncMongoMockClient()
    mock_db = mock_client["test_financial_advisor"]

    import app.db.mongo as mongo_mod
    monkeypatch.setattr(mongo_mod, "_client", mock_client)
    monkeypatch.setattr(mongo_mod, "_database", mock_db)

    yield mock_db

    # Cleanup is implicit — the in-memory client is discarded.


@pytest.fixture(autouse=True)
def set_jwt_secret(monkeypatch):
    """Ensure JWT_SECRET is set for all tests."""
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-for-unit-tests-only")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")


# ── Auth convenience fixtures ────────────────────────────────────────────────

@pytest.fixture
def client():
    """Return a TestClient for the FastAPI app."""
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def registered_user(client):
    """Register a test user and return (user_data_dict, raw_password)."""
    payload = {
        "email": "test@example.com",
        "password": "securepassword123",
        "name": "Test User",
    }
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code == 201, f"Registration failed: {resp.text}"
    return resp.json(), payload["password"]


@pytest.fixture
def auth_headers(client, registered_user):
    """Log in the registered test user and return Authorization headers."""
    user_data, password = registered_user
    resp = client.post("/auth/login", json={
        "email": user_data["email"],
        "password": password,
    })
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ── Fixture: HDFC-style raw table data ───────────────────────────────────────
# Columns: Date | Narration | Chq/Ref No | Value Date | Withdrawal Amt | Deposit Amt | Closing Balance

@pytest.fixture
def hdfc_table_rows():
    """HDFC-style table with separate Withdrawal/Deposit columns."""
    return [
        # Header row
        ["Date", "Narration", "Chq/Ref No", "Value Date",
         "Withdrawal Amt", "Deposit Amt", "Closing Balance"],
        # Opening balance summary
        ["01/04/2026", "Opening Balance", "", "01/04/2026",
         "", "", "50,000.00"],
        # Normal transaction: UPI debit
        ["02/04/2026", "UPI/412345678901/Payment to ravi.kumar@okicici",
         "412345678901", "02/04/2026", "1,500.00", "", "48,500.00"],
        # Multi-line narration — continuation row (no date, no amount)
        ["", "HDFC Bank Mobile Banking", "", "", "", "", ""],
        # Normal transaction: NEFT credit
        ["05/04/2026", "NEFT/N123456789012/SALARY APRIL 2026",
         "N123456789012", "05/04/2026", "", "75,000.00", "1,23,500.00"],
        # Normal transaction: debit
        ["07/04/2026", "POS/AMAZON RETAIL/Card ending 4471",
         "POS4471", "07/04/2026", "2,499.00", "", "1,21,001.00"],
        # Closing balance summary
        ["30/04/2026", "Closing Balance", "", "30/04/2026",
         "", "", "1,21,001.00"],
    ]


# ── Fixture: SBI-style raw table data ────────────────────────────────────────
# Columns: Txn Date | Description | Ref No | Debit | Credit | Balance

@pytest.fixture
def sbi_table_rows():
    """SBI-style table with Debit/Credit columns and multi-line descriptions."""
    return [
        # Header row
        ["Txn Date", "Description", "Ref No", "Debit", "Credit", "Balance"],
        # Opening balance
        ["01/01/2026", "Opening Balance - B/F", "", "", "", "₹25,000.00"],
        # UPI debit with multi-line narration
        ["05/01/2026", "UPI-SWIGGY-merchant@paytm-", "UTR123456",
         "₹850.00", "", "₹24,150.00"],
        # Continuation of above
        ["", "ORDER ID 98765-FOOD DELIVERY", "", "", "", ""],
        # IMPS credit
        ["10/01/2026", "IMPS/412345/FROM A/C XX5678",
         "IMPS412345", "", "Rs. 15,000.00", "₹39,150.00"],
        # ATM withdrawal
        ["15/01/2026", "ATM WDL-SBI ATM-MUMBAI", "ATM789",
         "Rs. 5,000.00", "", "₹34,150.00"],
        # Closing balance
        ["31/01/2026", "Closing Balance - C/F", "", "", "", "₹34,150.00"],
    ]


# ── Fixture: ICICI-style raw table data ──────────────────────────────────────
# Columns: Date | Particulars | Amount | Dr/Cr | Balance

@pytest.fixture
def icici_table_rows():
    """ICICI-style table with single Amount column and Dr/Cr indicator."""
    return [
        # Header row
        ["Date", "Particulars", "Amount", "Dr / Cr", "Balance"],
        # Opening balance
        ["01-Apr-2026", "Opening Balance", "", "", "1,00,000.00"],
        # Debit transaction
        ["03-Apr-2026", "UPI/ravi@okaxis/Payment",
         "5,000.00", "Dr", "95,000.00"],
        # Credit transaction
        ["05-Apr-2026", "NEFT/N987654321/SALARY CREDIT",
         "50,000.00", "Cr", "1,45,000.00"],
        # Debit with continuation
        ["10-Apr-2026", "NACH/HDFC ERGO/Insurance Premium",
         "12,500.00", "Dr", "1,32,500.00"],
        # Continuation row
        ["", "Policy No: INS12345-2026", "", "", ""],
        # Another debit
        ["15-Apr-2026", "UPI/9876543210@ybl/Transfer",
         "2,000.00", "Dr", "1,30,500.00"],
        # Closing balance
        ["30-Apr-2026", "Closing Balance", "", "", "1,30,500.00"],
    ]


# ── Fixture: Column map for each bank style ─────────────────────────────────

@pytest.fixture
def hdfc_expected_columns():
    """Expected column mapping for HDFC-style header."""
    return {
        "transaction_date": 0,
        "description": 1,
        "reference": 2,
        "value_date": 3,
        "debit": 4,
        "credit": 5,
        "balance": 6,
    }


@pytest.fixture
def sbi_expected_columns():
    """Expected column mapping for SBI-style header."""
    return {
        "transaction_date": 0,
        "description": 1,
        "reference": 2,
        "debit": 3,
        "credit": 4,
        "balance": 5,
    }


@pytest.fixture
def icici_expected_columns():
    """Expected column mapping for ICICI-style header."""
    return {
        "transaction_date": 0,
        "description": 1,
        "amount": 2,
        "dr_cr": 3,
        "balance": 4,
    }


# ── Fixture: Sample narrations for payee extraction ─────────────────────────

@pytest.fixture
def narration_samples():
    """Sample narrations with known payee identifiers."""
    return [
        # (narration, expected_payee_id)
        ("UPI/412345678901/Payment to ravi.kumar@okicici", "ravi.kumar@okicici"),
        ("NEFT/N123456789012/SALARY APRIL 2026", "NEFT/N123456789012"),
        ("IMPS/412345/FROM A/C XX5678", "IMPS/412345"),
        ("POS/AMAZON RETAIL/Card ending 4471", ""),  # No specific payee ID
        ("UPI-SWIGGY-merchant@paytm-ORDER ID 98765", "merchant@paytm"),
        ("ATM WDL-SBI ATM-MUMBAI", ""),  # No payee
        ("UPI/9876543210@ybl/Transfer", "9876543210@ybl"),
        ("Transfer to A/C XX456789", "ACCT-XX456789"),
    ]


# ── Fixture: Amount normalization samples ────────────────────────────────────

@pytest.fixture
def amount_samples():
    """Sample amount strings and expected parsed values."""
    return [
        # (raw_amount, expected_float)
        ("₹1,23,456.00", 123456.00),
        ("Rs. 5,000", 5000.00),
        ("Rs.5,000.50", 5000.50),
        ("1,23,456.00", 123456.00),
        ("INR 10,000.00", 10000.00),
        ("850.00", 850.00),
        ("(1,234.56)", 1234.56),
        ("-5,000.00", 5000.00),
        ("", 0.0),
        (None, 0.0),
        ("5,000.00 Dr", 5000.00),
        ("10,000.00 Cr", 10000.00),
    ]


# ── Fixture: Date parsing samples ───────────────────────────────────────────

@pytest.fixture
def date_samples():
    """Sample date strings and expected ISO output."""
    return [
        # (raw_date, expected_iso)
        ("31/01/2026", "2026-01-31"),
        ("31-01-2026", "2026-01-31"),
        ("12 Jan 2026", "2026-01-12"),
        ("12-Jan-2026", "2026-01-12"),
        ("01-Apr-2026", "2026-04-01"),
        ("31/01/26", "2026-01-31"),
        ("15-06-26", "2026-06-15"),
        ("", ""),
        (None, ""),
    ]


# ── Fixture: Reconciliation test data ───────────────────────────────────────

@pytest.fixture
def reconciliation_valid():
    """Transactions that should reconcile correctly."""
    return {
        "opening_balance": 50000.00,
        "closing_balance": 121001.00,
        "transactions": [
            {"debit_amount": 1500.00, "credit_amount": 0.0},
            {"debit_amount": 0.0, "credit_amount": 75000.00},
            {"debit_amount": 2499.00, "credit_amount": 0.0},
        ],
    }


@pytest.fixture
def reconciliation_invalid():
    """Transactions that should fail reconciliation."""
    return {
        "opening_balance": 50000.00,
        "closing_balance": 999999.99,  # Wrong closing balance
        "transactions": [
            {"debit_amount": 1500.00, "credit_amount": 0.0},
            {"debit_amount": 0.0, "credit_amount": 75000.00},
        ],
    }

from datetime import datetime
from decimal import Decimal

from bson import ObjectId
import pytest

from app.ml.loan_tracking import generate_amortization_schedule

TERMS = {
    "bank_name": "HDFC", "loan_type": "personal", "principal_amount": "1000.00",
    "interest_rate": 0, "tenure_months": 3, "start_date": "2024-01-31",
    "repayment_account_id": "salary",
}


@pytest.fixture
def loan(client, auth_headers):
    response = client.post("/loans", json=TERMS, headers=auth_headers)
    assert response.status_code == 200, response.text
    data = response.json()
    path = "/loans/" + data["loan"]["loan_id"]
    return path, data["schedule_preview"]


def test_owner_schedule_and_access_control(client, auth_headers, loan):
    path, preview = loan
    assert client.get("/loans").status_code == 401
    assert client.post("/loans", json=TERMS).status_code == 401
    assert len(client.get("/loans", headers=auth_headers).json()) == 1
    rows = client.get(path + "/schedule", headers=auth_headers).json()
    assert rows == preview
    assert [r["due_date"][:10] for r in rows] == ["2024-02-29", "2024-03-31", "2024-04-30"]
    assert [r["emi_amount"] for r in rows] == [333.33, 333.33, 333.34]
    assert rows[-1]["remaining_balance_after"] == 0
    creds = {"email": "other@example.com", "password": "securepassword123", "name": "Other"}
    assert client.post("/auth/register", json=creds).status_code == 201
    creds.pop("name")
    token = client.post("/auth/login", json=creds).json()["access_token"]
    other = {"Authorization": "Bearer " + token}
    assert client.get("/loans", headers=other).json() == []
    for suffix in ("", "/schedule", "/payments"):
        assert client.get(path + suffix, headers=other).status_code == 404
    payment = path + "/payments/" + rows[0]["payment_id"]
    assert client.patch(payment, json={"paid": True}, headers=other).status_code == 404
    assert client.patch(path + "/status", json={"status": "closed"}, headers=other).status_code == 404
    assert client.post(path + "/match-payments", headers=other).status_code == 404
    url = payment + "/allocations"
    assert client.post(url, json={"amount": 10}, headers=other).status_code == 404
    assert client.get(path + "/payments", headers=auth_headers).json() == []
    entry = client.post(url, json={"amount": 10}, headers=auth_headers).json()["allocations"][0]
    assert client.post(url + "/" + entry["allocation_id"] + "/reverse", headers=other).status_code == 404


def test_partial_payment_history_and_reversal(client, auth_headers, loan):
    path, rows = loan
    target = path + "/payments/" + rows[1]["payment_id"]
    url = target + "/allocations"
    for invalid in (-1, 0, "0.001"):
        assert client.post(url, json={"amount": invalid}, headers=auth_headers).status_code == 422
    response = client.post(url, json={"amount": "100.10", "paid_date": "2024-03-20"}, headers=auth_headers)
    assert response.status_code == 200, response.text
    changed = response.json()
    assert changed["remaining_amount"] == 233.23
    assert changed["payment_status"] == "partially_paid"
    assert changed["last_payment_date"] == "2024-03-20"
    assert changed["paid_date"] is None
    assert changed["is_overdue"] is True
    assert changed["allocations"][0]["source"] == "manual"
    assert client.post(url, json={"amount": 234}, headers=auth_headers).status_code == 409
    schedule = client.get(path + "/schedule", headers=auth_headers).json()
    assert [r["paid_amount"] for r in schedule] == [0, 100.10, 0]
    progress = client.get(path, headers=auth_headers).json()["progress"]
    assert progress["next_unpaid_instalment"]["payment_id"] == rows[0]["payment_id"]
    assert progress["remaining_principal"] == 899.90
    complete = client.post(url, json={"amount": 233.23, "paid_date": "2024-04-02"},
                           headers=auth_headers).json()
    assert complete["paid"] and complete["paid_late"] and not complete["is_overdue"]
    assert complete["remaining_amount"] == 0
    undo = url + "/" + changed["allocations"][0]["allocation_id"] + "/reverse"
    assert client.post(undo, json={"amount": "0.10"}, headers=auth_headers).json()["remaining_amount"] == 0.1
    assert client.post(undo, headers=auth_headers).json()["remaining_amount"] == 100.10
    assert client.post(undo, headers=auth_headers).status_code == 409
    history = client.get(path + "/payments", headers=auth_headers).json()
    assert [e["kind"] for e in history] == ["payment", "payment", "reversal", "reversal"]
    assert all(e["payment_id"] == rows[1]["payment_id"] for e in history)


def test_last_payment_excludes_returned_debit(client, auth_headers, loan):
    path, rows = loan
    url = path + "/payments/" + rows[0]["payment_id"] + "/allocations"
    for date in ("2024-02-12", "2024-02-14"):
        row = client.post(url, json={"amount": 100, "paid_date": date}, headers=auth_headers).json()
        assert row["last_payment_date"] == date
    undo = url + "/" + row["allocations"][-1]["allocation_id"] + "/reverse"
    reopened = client.post(undo, headers=auth_headers).json()
    assert reopened["last_payment_date"] == "2024-02-12"
    assert reopened["paid_amount"] == 100


def test_unreliable_schedule_hides_principal(loan):
    from app.ml.loan_tracking import progress_summary

    _, schedule = loan
    assert progress_summary(schedule, TERMS)["remaining_principal"] == 1000
    assert progress_summary(schedule[:-1], TERMS)["remaining_principal"] is None
    schedule[0].pop("interest_component")
    assert progress_summary(schedule, TERMS)["remaining_principal"] is None


def test_regular_emi_interest_and_last_payment(client, auth_headers):
    terms = {**TERMS, "interest_rate": 12, "emi_amount": 340}
    created = client.post("/loans", json=terms, headers=auth_headers).json()
    path = "/loans/" + created["loan"]["loan_id"]
    rows = created["schedule_preview"]
    assert [r["emi_amount"] for r in rows] == [340, 340, 340.07]
    payment = path + "/payments/" + rows[0]["payment_id"]
    assert client.post(payment + "/allocations", json={"amount": 50}, headers=auth_headers).is_success
    p = client.get(path, headers=auth_headers).json()["progress"]
    assert p["total_interest_paid"] == 10
    assert p["total_principal_paid"] == 40
    assert p["remaining_principal"] == 960
    assert p["remaining_emi_total"] == 970.07
    assert p["next_unpaid_instalment"]["remaining_amount"] == 290
    for row in rows:
        url = path + "/payments/" + row["payment_id"]
        assert client.patch(url, json={"paid": True}, headers=auth_headers).is_success
    p = client.get(path, headers=auth_headers).json()["progress"]
    assert p["remaining_principal"] == p["remaining_emi_total"] == 0
    assert p["next_unpaid_instalment"] is None
    assert client.patch(payment, json={"paid": False}, headers=auth_headers).is_success
    assert client.get(path, headers=auth_headers).json()["progress"]["remaining_principal"] == 330
    assert client.patch(path + "/status", json={"status": "closed"}, headers=auth_headers).is_success
    assert client.post("/loans", json={**terms, "emi_amount": 5}, headers=auth_headers).status_code == 422


def test_decimal_schedule_non_leap_year():
    schedule = generate_amortization_schedule(500000, 10.5, 36, datetime(2023, 1, 31))
    assert [p["due_date"].day for p in schedule[:2]] == [28, 31]
    assert sum(Decimal(str(p["principal_component"])) for p in schedule) == 500000
    assert schedule[-1]["remaining_balance_after"] == 0


def test_statement_upload_and_manual_confirmation_from_another_account(
    client, auth_headers, loan, monkeypatch,
):
    from unittest.mock import MagicMock
    from app.api.routes import statements

    categorizer = MagicMock()
    categorizer.return_value.categorize.return_value = {
        "category": "Loan/EMI", "source": "rule", "confidence": 1.0,
    }
    monkeypatch.setattr(statements, "ExpenseCategorizer", categorizer)
    path, rows = loan
    for account, amount in (("other", "333.33"), ("salary", "321.00")):
        csv = (
            "transaction_date,description,debit_amount,credit_amount,balance,payee_id\n"
            f"2024-02-29,HDFC EMI,{amount},0,2000,hdfc\n"
        )
        upload = client.post("/statements/upload", headers=auth_headers, data={"account_id": account},
                             files={"file": ("loan.csv", csv, "text/csv")})
        assert upload.status_code == 202
        job = client.get("/statements/status/" + upload.json()["job_id"], headers=auth_headers).json()
        assert job["status"] == "done", job
        first = client.get(path + "/schedule", headers=auth_headers).json()[0]
        assert first["statement_coverage_end"] == ("2024-02-29" if account == "salary" else None)
    matches = client.post(path + "/match-payments", headers=auth_headers).json()
    assert matches["auto_matched"] == []
    assert len(matches["needs_manual_review"][0]["candidates"]) == 1
    url = path + "/payments/" + rows[0]["payment_id"] + "/allocations"
    paid = client.post(url, headers=auth_headers, json={"amount": "333.33", "paid_date": "2024-02-29"})
    assert paid.json()["payment_status"] == "paid"
    assert paid.json()["statement_message"] is None
    assert paid.json()["allocations"][0]["transaction_id"] is None


@pytest.mark.anyio
async def test_stale_write_does_not_erase_allocations(client, auth_headers, loan):
    from fastapi import HTTPException
    from app.services.loan_repayments import get_payment, confirm_payment

    path, rows = loan
    parent = client.get(path, headers=auth_headers).json()["loan"]
    first = await get_payment(parent, rows[0]["payment_id"])
    stale = await get_payment(parent, rows[0]["payment_id"])
    await confirm_payment(parent, first, 100)
    with pytest.raises(HTTPException) as error:
        await confirm_payment(parent, stale, 500)
    assert error.value.status_code == 409
    assert client.get(path + "/schedule", headers=auth_headers).json()[0]["paid_amount"] == 1


@pytest.mark.anyio
async def test_coverage_and_matching(client, registered_user, auth_headers, loan, mongo_db):
    uid = registered_user[0]["id"]
    path, rows = loan
    own = {"user_id": uid, "status": "done", "account_id": "salary"}
    await mongo_db.statements.insert_many([
        {**own, "statement_period_end": "2024-02-28"},
        {**own, "user_id": str(ObjectId()), "statement_period_end": "2026-01-01"},
        {**own, "account_id": "savings", "statement_period_end": "2025-01-01"},
        {**own, "status": "failed", "statement_period_end": "2025-02-01"},
    ])
    first = client.get(path + "/schedule", headers=auth_headers).json()[0]
    assert first["statement_coverage_end"] == "2024-02-28"
    assert first["statement_message"] == "Awaiting statement update"
    await mongo_db.statements.insert_one({**own, "statement_period_end": "2024-02-29"})
    first = client.get(path + "/schedule", headers=auth_headers).json()[0]
    assert first["statement_message"] == "No payment found through 2024-02-29"

    txn = {"user_id": ObjectId(uid), "date": "2024-02-29", "account_id": "salary",
           "amount": 333.33, "is_expense": True, "description": "HDFC EMI"}
    await mongo_db.transactions.insert_many([
        {**txn, "_id": "foreign", "user_id": ObjectId()},
        {**txn, "_id": "credit", "is_expense": False},
        {**txn, "_id": "wrong", "account_id": "savings"},
    ])
    url = path + "/payments/" + rows[0]["payment_id"] + "/allocations"
    for invalid in ("foreign", "credit", "wrong"):
        assert client.post(url, json={"amount": 1, "transaction_id": invalid},
                           headers=auth_headers).status_code == 404
    assert client.post(path + "/match-payments", headers=auth_headers).json()["auto_matched"] == []
    await mongo_db.transactions.insert_one({**txn, "_id": "own"})
    assert client.post(path + "/match-payments", headers=auth_headers).json()["auto_matched"] == [rows[0]["payment_id"]]
    assert client.post(path + "/match-payments", headers=auth_headers).json()["auto_matched"] == []
    first = client.get(path + "/schedule", headers=auth_headers).json()[0]
    assert first["paid"] and first["statement_message"] is None
    assert first["matched_transaction_id"] == "own"
    other = client.post("/loans", json=TERMS, headers=auth_headers).json()
    url2 = "/loans/" + other["loan"]["loan_id"] + "/payments/" + other["schedule_preview"][0]["payment_id"] + "/allocations"
    assert client.post(url2, json={"amount": 1, "transaction_id": "own"}, headers=auth_headers).status_code == 409
    undo = url + "/" + first["allocations"][0]["allocation_id"] + "/reverse"
    assert client.post(undo, headers=auth_headers).json()["payment_status"] == "unpaid"
    assert client.post(path + "/match-payments", headers=auth_headers).json()["auto_matched"] == []
    assert client.post(url2, json={"amount": 100, "transaction_id": "own"}, headers=auth_headers).json()["paid_amount"] == 100


@pytest.mark.anyio
async def test_legacy_flags_and_account_link(client, registered_user, auth_headers, mongo_db):
    uid = registered_user[0]["id"]
    owner = {"user_id": uid, "loan_id": "old"}
    await mongo_db.user_loans.insert_one({**owner, "principal_amount": 200, "bank_name": "HDFC"})
    row = {**owner, "payment_id": "first", "month_number": 1, "emi_amount": 100,
           "interest_component": 0, "principal_component": 100, "paid": True, "due_date": datetime(2023, 2, 28)}
    await mongo_db.loan_payments.insert_one(row.copy())
    await mongo_db.loan_payments.insert_one({**row, "user_id": "other", "paid": False})
    job = await mongo_db.statements.insert_one({"user_id": uid, "status": "done", "statement_period_end": "2023-03-01"})
    await mongo_db.transactions.insert_one({"user_id": ObjectId(uid), "source_statement_ids": [str(job.inserted_id)]})
    result = client.get("/loans/old/schedule", headers=auth_headers).json()
    assert len(result) == 1 and result[0]["paid_amount"] == 100
    assert result[0]["statement_coverage_end"] == "2023-03-01"
    assert client.patch("/loans/old/payments/first", json={"paid": False}, headers=auth_headers).is_success
    assert client.get("/loans/old/schedule", headers=auth_headers).json()[0]["remaining_amount"] == 100
    assert "allocations" not in await mongo_db.loan_payments.find_one({"user_id": "other"})

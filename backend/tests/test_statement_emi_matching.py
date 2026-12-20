"""Exercise automatic matching through the normal statement upload endpoint."""
import asyncio
import csv
from io import StringIO
from unittest.mock import MagicMock

from bson import ObjectId
import pytest

from app.api.routes import statements
from app.services.loan_match_service import match_statement


@pytest.fixture
def api(client, auth_headers, monkeypatch):
    # Simulate the categoriser removing every reference from its cleaned text.
    categorizer = MagicMock()
    categorizer.categorize.return_value = {
        "category": "Loan/EMI", "source": "rule", "confidence": 1, "normalized_text": "emi",
    }
    monkeypatch.setattr(statements, "ExpenseCategorizer", lambda: categorizer)
    monkeypatch.setattr(statements, "get_llm_fallback_provider", lambda: None)
    monkeypatch.setenv("EMI_MATCH_DAYS_BEFORE", "3")
    monkeypatch.setenv("EMI_MATCH_DAYS_AFTER", "7")

    def request(path, body=None, status=200):
        response = (client.post(path, json=body, headers=auth_headers) if body is not None
                    else client.get(path, headers=auth_headers))
        assert response.status_code == status, response.text
        return response.json()

    def create(ref, bank="HDFC Bank", account="salary"):
        loan = request("/loans", {
            "bank_name": bank, "loan_type": "personal", "principal_amount": 3000,
            "interest_rate": 0, "tenure_months": 3, "start_date": "2024-01-31",
            "repayment_account_id": account, "loan_reference": ref,
        })
        return {"loan_id": loan["loan"]["loan_id"],
                "payment_id": loan["schedule_preview"][0]["payment_id"]}

    def upload(*rows, account="salary"):
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=[
            "transaction_date", "description", "debit_amount", "credit_amount",
            "bank_transaction_id", "reversal_of", "loan_reference", "raw_narration",
        ])
        writer.writeheader()
        for row in rows:
            writer.writerow({"transaction_date": "2024-02-29", "description": "NACH",
                             "debit_amount": 1000, "credit_amount": 0, **row})
        result = client.post("/statements/upload", headers=auth_headers,
                             data={"account_id": account},
                             files={"file": ("bank.csv", stream.getvalue(), "text/csv")})
        assert result.status_code == 202
        job_id = result.json()["job_id"]
        assert request("/statements/status/" + job_id)["status"] == "done"
        return job_id

    def first(loan):
        return request("/loans/" + loan["loan_id"] + "/schedule")[0]

    return request, create, upload, first


def match_url(item):
    return "/loans/matches/" + item["transaction_id"]


def test_reference_from_original_narration_across_loans_and_accounts(api):
    request, create, upload, first = api
    wrong = create("LN154321")
    right = create("LN123456")
    other = create("LN123456", account="other")
    upload({"description": "NACH", "raw_narration": "NACH LOAN REF LN123456",
            "bank_transaction_id": "000213"})
    assert first(right)["paid"]
    assert first(wrong)["paid_amount"] == first(other)["paid_amount"] == 0
    decision, = request("/loans/matches?status=confirmed")
    assert "loan reference" in decision["reason"]
    assert decision["transaction"]["bank_transaction_id"] == "000213"
    assert decision["transaction"]["raw_narration"].endswith("LN123456")
    assert decision["automatic"] is True


def test_equal_loans_need_review_and_undo_survives_reimport(api):
    request, create, upload, first = api
    a, b = create("ABC111"), create("ABC222")
    row = {"description": "EMI HDFC", "bank_transaction_id": "A001"}
    upload(row)
    review, = request("/loans/matches")
    assert "same amount" in review["reason"]
    assert len(review["candidates"]) == 2
    assert not first(a)["paid"] and not first(b)["paid"]
    url = match_url(review)
    request(url, {"action": "confirm", **b, "reason": "Checked the loan statement"})
    assert first(b)["paid"] and not first(a)["paid"]
    request(url, {"action": "undo"})
    upload(row)
    assert not first(b)["paid"]
    item, = request("/loans/matches?status=all")
    assert [e["status"] for e in item["history"]] == ["review", "confirmed", "undone"]
    assert item["history"][1]["reason"] == "Checked the loan statement"


def test_partial_amount_and_remaining_balance(api):
    request, create, upload, first = api
    loan = create("LN987")
    upload({"description": "HDFC NACH", "debit_amount": "250.12"})
    review, = request("/loans/matches")
    assert "Partial payment" in review["reason"]
    assert first(loan)["paid_amount"] == 0
    request(match_url(review), {"action": "allocate", "amount": 251, **loan}, status=422)
    request(match_url(review), {"action": "allocate", "amount": "250.12", **loan})
    assert first(loan)["remaining_amount"] == 749.88
    upload({"description": "HDFC NACH", "debit_amount": "749.88"})
    assert first(loan)["paid"]
    assert len(first(loan)["allocations"]) == 2


def test_pdf_reference_column_reaches_matcher(api, client, auth_headers):
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Table

    request, create, _, first = api
    loan = create("LN555")
    other = create("LN777")
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    table = Table([
        ["Date", "Narration", "Reference", "Debit", "Credit", "Balance"],
        ["29/02/2024", "NACH", "LN555", "1000", "", "5000"],
        ["01/03/2024", "Salary", "", "", "100", "5100"],
    ], colWidths=[80, 125, 85, 80, 80, 90],
       style=[("GRID", (0, 0), (-1, -1), 0.5, colors.black)])
    table.wrapOn(pdf, 570, 700)
    table.drawOn(pdf, 12, 675)
    pdf.showPage()
    pdf.save()
    upload = client.post("/statements/upload", data={"account_id": "salary"}, headers=auth_headers,
                         files={"file": ("loan.pdf", stream.getvalue(), "application/pdf")})
    job = request("/statements/status/" + upload.json()["job_id"])
    assert job["status"] == "done", job
    assert job["loan_matching"]["auto_matched"] == 1
    assert first(loan)["paid"] and not first(other)["paid"]
    match, = request("/loans/matches?status=confirmed")
    assert match["transaction"]["bank_reference"] == "LN555"


@pytest.mark.anyio
async def test_fresh_debit_race_and_owner_isolation(api, registered_user, mongo_db, client, monkeypatch):
    from app.services import loan_match_service as service

    request, create, upload, first = api
    loan = create("LN100")
    uid = registered_user[0]["id"]
    # Exercise the import stage twice before either worker starts matching.
    from app.db.transactions_repository import upsert_transactions
    row = {"date": "2024-02-29", "description": "NACH HDFC", "amount": 1000,
           "is_expense": True, "account_id": "salary", "bank_transaction_id": "posted-1"}
    await asyncio.gather(*(upsert_transactions(uid, job, [dict(row)]) for job in ("one", "two")))
    original = service.debit_decision

    async def yield_before_write(*args, **kwargs):
        await asyncio.sleep(0.03)
        return await original(*args, **kwargs)

    monkeypatch.setattr(service, "debit_decision", yield_before_write)
    results = await asyncio.gather(*(match_statement(uid, "salary", job) for job in ("one", "two")))
    assert sum(r["auto_matched"] for r in results) == 1
    assert len(first(loan)["allocations"]) == 1
    match, = request("/loans/matches?status=all")
    creds = {"email": "outsider@example.com", "name": "Other", "password": "longpass123"}
    assert client.post("/auth/register", json=creds).status_code == 201
    creds.pop("name")
    token = client.post("/auth/login", json=creds).json()["access_token"]
    other = {"Authorization": "Bearer " + token}
    assert client.get("/loans/matches?status=all", headers=other).json() == []
    assert client.post(match_url(match), headers=other, json={"action": "undo"}).status_code == 404
    assert first(loan)["paid"]


def test_overlap_reordered_same_amount_distinct_raw_references(api):
    request, create, upload, first = api
    a, b = create("LN111111"), create("LN222222")
    rows = [{"description": "NACH EMI", "raw_narration": "NACH LOAN " + ref}
            for ref in ("LN111111", "LN222222")]
    upload(*rows)
    upload(*reversed(rows))
    upload(rows[1])
    assert first(a)["paid"] and first(b)["paid"]
    matches = request("/loans/matches?status=all")
    assert len(matches) == 2
    refs = {m["loan_id"]: m["transaction"]["raw_narration"] for m in matches}
    assert refs[a["loan_id"]].endswith("111111") and refs[b["loan_id"]].endswith("222222")


def test_category_only_is_review_evidence_and_unpaid_cap(api):
    request, create, upload, first = api
    loan = create("ABC123")
    upload({"description": "Scheduled payment", "debit_amount": 1200})
    review, = request("/loans/matches")
    assert "exceeds" in review["reason"]
    request(match_url(review), {"action": "allocate", **loan}, status=409)
    request(match_url(review), {"action": "allocate", **loan, "amount": 1000})
    assert first(loan)["remaining_amount"] == 0
    request(match_url(review), {"action": "allocate", **loan, "amount": 1}, status=409)
    assert len(first(loan)["allocations"]) == 1


@pytest.mark.anyio
async def test_duplicate_and_overlap_concurrent_processing(api, registered_user, mongo_db):
    request, create, upload, first = api
    loan = create("LN9001")
    one = {"description": "HDFC EMI", "bank_transaction_id": "00088"}
    job = upload(one)
    # The same posting appears on a later export with a different display label.
    upload({**one, "description": "HDFC EMI reposted label"},
           {"description": "ECS", "bank_transaction_id": "00089"})
    uid = registered_user[0]["id"]
    await asyncio.gather(*(match_statement(uid, "salary", job) for _ in range(3)))
    assert await mongo_db.transactions.count_documents({"user_id": ObjectId(uid)}) == 2
    assert len(first(loan)["allocations"]) == 1
    decision, = request("/loans/matches?status=confirmed")
    assert decision["transaction"]["description"] == "HDFC EMI"
    assert len(decision["history"]) == 1


def test_manual_payment_link_and_unlink_do_not_credit_twice(api):
    request, create, upload, first = api
    loan = create("LN002")
    url = "/loans/{loan_id}/payments/{payment_id}/allocations".format(**loan)
    paid = request(url, {"amount": 1000, "paid_date": "2024-02-29"})
    key = paid["allocations"][0]["allocation_id"]
    upload({"description": "EMI HDFC"})
    review, = request("/loans/matches")
    assert "manual payment" in review["reason"]
    request(match_url(review), {"action": "link", "allocation_id": key, **loan})
    row = first(loan)
    assert row["paid_amount"] == 1000 and len(row["allocations"]) == 1
    assert row["matched_transaction_id"] == review["transaction_id"]
    request(match_url(review), {"action": "undo"})
    assert first(loan)["matched_transaction_id"] is None
    assert first(loan)["paid_amount"] == 1000


def test_credit_before_debit_in_file_and_repeat_import(api):
    request, create, upload, first = api
    loan = create("LN222")
    debit = {"description": "EMI HDFC", "bank_transaction_id": "D001"}
    credit = {"description": "NACH RETURN", "debit_amount": 0, "credit_amount": 1000,
              "bank_transaction_id": "C001", "reversal_of": "D001", "transaction_date": "2024-03-02"}
    upload(credit, debit)
    upload(debit, credit)
    row = first(loan)
    assert row["remaining_amount"] == 1000 and row["payment_status"] == "unpaid"
    original, reversal = row["allocations"]
    assert reversal["reverses"] == original["allocation_id"]
    assert reversal["debit_transaction_id"] == original["transaction_id"]
    decision, = request("/loans/matches?status=reversed")
    assert reversal["credit_transaction_id"] == decision["transaction_id"]
    request(match_url(decision), {"action": "undo"})
    assert first(loan)["paid"]


def test_uncertain_return_requires_owner(api):
    request, create, upload, first = api
    loan = create("LN123")
    upload({"description": "HDFC EMI", "bank_transaction_id": "D01"})
    upload({"description": "NACH RETURN", "credit_amount": 1000, "debit_amount": 0})
    item, = request("/loans/matches")
    assert "Uncertain return" in item["reason"] and first(loan)["paid"]
    request(match_url(item), {"action": "confirm_reversal",
                              "debit_transaction_id": first(loan)["matched_transaction_id"]})
    assert first(loan)["paid_amount"] == 0


def test_generic_conflicting_and_outside_window_reasons_and_reject(api):
    request, create, upload, first = api
    loan = create("ABC123")
    create("ABC234", bank="Axis")
    upload({"description": "NACH", "bank_transaction_id": "X1"},
           {"description": "HDFC EMI ABC234", "bank_transaction_id": "X2"},
           {"description": "HDFC EMI", "transaction_date": "2024-03-08", "bank_transaction_id": "X3"})
    items = {m["transaction"]["bank_transaction_id"]: m for m in request("/loans/matches")}
    assert "Generic" in items["X1"]["reason"] or "same amount" in items["X1"]["reason"]
    assert "Conflicting" in items["X2"]["reason"]
    assert "Outside" in items["X3"]["reason"]
    request(match_url(items["X1"]), {"action": "reject", "reason": "Other mandate"})
    upload({"description": "NACH", "bank_transaction_id": "X1"})
    assert len(request("/loans/matches")) == 2
    assert not first(loan)["paid"]


def test_multiple_same_day_debits_never_first_wins(api):
    request, create, upload, first = api
    loan = create("LN123")
    upload({"description": "HDFC EMI", "bank_transaction_id": "001"},
           {"description": "HDFC EMI", "bank_transaction_id": "002"})
    assert first(loan)["paid_amount"] == 0
    items = request("/loans/matches")
    assert len(items) == 2 and all("Multiple transactions" in i["reason"] for i in items)


def test_configurable_window(api, monkeypatch):
    _, create, upload, first = api
    loan = create("LN123")
    monkeypatch.setenv("EMI_MATCH_DAYS_AFTER", "8")
    upload({"description": "HDFC EMI", "transaction_date": "2024-03-08"})
    assert first(loan)["paid"]

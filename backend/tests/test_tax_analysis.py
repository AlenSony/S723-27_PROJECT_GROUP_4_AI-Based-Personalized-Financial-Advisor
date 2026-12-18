import base64
from datetime import datetime
from io import BytesIO

import fitz
import pytest
from openpyxl import Workbook, load_workbook

from app.services.individual_tax import StatementScope, TaxRequest
from app.services.tax_analysis import analyse, statement_income
from app.services.tax_report import pdf_report, excel_report


def entry(key="a", amount=1000, category="Salary/Income", description="Salary",
          day="2025-04-01", debit=False, **kwargs):
    return dict(transaction_id=key, date=day, amount=amount, is_expense=debit,
                description=description, category=category, **kwargs)


def report(year=2025, rows=None, **kw):
    p = TaxRequest(year=year, occupation=kw.pop("occupation", "Salaried"), ordinary_resident=True, **kw)
    return analyse(p, rows if rows is not None else [entry(day=f"{year}-06-01")])


@pytest.mark.parametrize("year,gross,slab,rebate,relief,tax", [
    (2024, 775000, 20000, 20000, 0, 0),
    (2024, 785000, 21000, 0, 11000, 10400),
    (2024, 1575000, 140000, 0, 0, 145600),
    (2025, 1275000, 60000, 60000, 0, 0),
    (2026, 1285000, 61500, 0, 51500, 10400),
    (2026, 2475000, 300000, 0, 0, 312000),
    (2025, 2575000, 330000, 0, 0, 343200),
])
def test_slab_rebate_and_marginal_relief(year, gross, slab, rebate, relief, tax):
    r = report(year, salary=gross)
    c = r["comparison"]["new"]
    assert (c["slab"], c["rebate"], c["relief"], c["payable"]) == (slab, rebate, relief, tax)
    assert r["rebate_section"] == ("156" if year == 2026 else "87A")


def test_old_age_bands_credits_and_deductions():
    for age, slab in [("Under 60", 112500), ("60–79", 110000), ("80+", 100000)]:
        x = report(salary=1250000, age=age, old_deductions=150000, old_exemptions=50000,
                   tds=120000, prepaid=10000)["comparison"]
        assert x["old"]["slab"] == slab and x["old"]["taxable"] == 1000000
        assert x["old"]["refund"] == 130000 - slab*104//100
        assert x["new"]["taxable"] == 1175000
    x = report(salary=550000)["comparison"]
    assert x["old"]["rebate"] == 12500 and x["lower"] == "Equal"
    assert report(salary=1400000, old_exemptions=600000, old_deductions=250000)["comparison"]["lower"] == "Old"


def test_credit_partition_partial_year_and_profit():
    rows = [entry("a", 800000), entry("b", 700000, "Transfer", "loan disbursed"),
            entry("c", 500000, "Own Account Transfer", "own"), entry("d", 55, "Interest & Cashback", "Cashback"),
            entry("e", 1000, "Interest & Cashback", "SBInt: 2025"),
            entry("f", 500, "Interest & Cashback", "FD INTEREST", day="2026-03-31"),
            entry("g", 20000, "Business Income", "UPI"), entry("h", 100, "Groceries", "Market", debit=True),
            entry("i", 100, "Transfer", "UPI", debit=True), entry("j", day="2026-04-01"),
            entry("k", day="2025-03-31"), entry("l", day="broken")]
    assert report(rows=rows)["comparison"] is None
    r = report(rows=rows, profit=5000, overrides={"b":"Loan principal"})
    assert r["totals"]["income"] == 801500 and r["totals"]["months"] == 2
    assert r["totals"]["credits"] == sum(r["receipts"].values())
    assert r["totals"]["excluded"] == 1200000 and r["receipts"]["Review"] == 55
    assert r["totals"]["spending"] == 100 and r["totals"]["debits"] == 200
    assert r["comparison"]["new"]["gross"] == 806500
    assert report(rows=rows, salary=900000, interest=2500, profit=0)["comparison"]["old"]["gross"] == 902500
    with pytest.raises(ValueError):
        report(rows=rows, overrides={"h":"Other income"})


def test_cash_and_recurring():
    rows = [entry(str(i), 20, "Transfer", "UPI", day=f"2025-0{i}-01", payee_id="same@upi") for i in range(4,8)]
    rows.append(entry("z", 70000, "Cash Deposit", "cash deposit"))
    r = report(rows=rows, occupation="Other")
    assert r["totals"]["recurring"] == 4 and r["methods"]["Cash"]["credits"] == 70000
    assert len(r["transactions"][0]["reasons"]) == 2
    assert r["comparison"] is None


@pytest.mark.parametrize("changes", [{"salary":5000001}, {"old_exemptions":5000}, {"new_deductions":1000}])
def test_unsupported_or_inconsistent(changes):
    r = report(**changes)
    assert r["blockers"] and not r["comparison"]


def test_preview_matches_year_and_reviewed_credits_without_overriding_manual_inputs():
    rows = [entry("a", 110000), entry("b", 3000.25, "Interest & Cashback", "SB INT"),
            entry("c", 500, "Transfer", "FD INTEREST", day="2026-03-31"),
            entry("d", 110000, day="2026-04-01"), entry("e", 1500, "Investment Income", "DIVIDEND"),
            entry("f", 20000, "Business Income", "UPI"), entry("g", 600, "Interest & Cashback", "Cashback"),
            entry("h", 900, "Transfer", "Own", is_internal_transfer=True),
            entry("i", 500, "Transfer", "Interest credit", debit=True), entry("j", day="broken")]
    before = statement_income(StatementScope(year=2025), rows)
    assert before == dict(months=2, salary=110000, bank_interest=3000.25, deposit_interest=500,
                          interest=3500.25, other_income=1500, business_receipts=20000)
    assert report(rows=rows)["statement_income"] == before
    changes = {"g": "Other income", "a": "Review"}
    after = statement_income(StatementScope(year=2025, overrides=changes), rows)
    assert after["salary"] == 0 and after["other_income"] == 2100
    r = report(rows=rows, salary=130000, interest=0, overrides=changes)
    assert r["statement_income"] == after
    assert r["inputs"] == dict(salary=130000, interest=0, profit=None, other_income=2100)
    assert r["input_sources"]["interest"] == "Entered" and r["input_sources"]["other_income"] == "Statement"
    with pytest.raises(ValueError):
        statement_income(StatementScope(year=2025, overrides={"d": "Salary"}), rows)


def test_documents():
    r = report(rows=[entry(description="=2+3")])
    doc = fitz.open(stream=pdf_report(r), filetype="pdf")
    assert len(doc) >= 4
    assert "Net payable" in doc[0].get_text()
    wb = load_workbook(BytesIO(excel_report(r)))
    assert wb["Transactions"]["B2"].data_type == "s"
    assert wb["Monthly"]["B2"].value == 1000 and wb["Monthly"]._charts


def test_report_overrides_are_temporary_and_sourced():
    rows = [entry("x", 90000, "Transfer", "FD maturity including interest"),
            entry("y", 2000, "Transfer", "INT ON FD"),
            entry("z", 1500, "Transfer", "NEFT credit")]
    r = report(rows=rows, salary=500000, overrides={"z": "Other income"})
    assert r["receipts"]["Review"] == 90000
    assert r["receipts"]["Deposit interest"] == 2000
    assert r["inputs"]["other_income"] == 1500
    assert r["input_sources"]["interest"] == "Statement"
    assert r["input_sources"]["salary"] == "Entered"
    assert report(rows=rows, salary=500000)["receipts"]["Review"] == 91500


@pytest.mark.parametrize("bad", [["=SUM(1,2)", 0], [1, 1], [-1, 0], [0, 0]])
def test_excel_invalid_entries(tmp_path, bad):
    from app.api.routes.statements import _read_excel_statement
    book = Workbook()
    book.active.append(["transaction_date", "description", "debit_amount", "credit_amount"])
    book.active.append(["2026-01-01", "test", *bad])
    path = tmp_path / "invalid.xlsx"
    book.save(path)
    with pytest.raises(ValueError):
        _read_excel_statement(path)


def test_tax_request_and_excel_upload(client, auth_headers):
    url = "/tax/analysis"
    preview = "/tax/statement-income"
    assert client.post(preview, json={"year": 2025}).status_code in (401, 403)
    assert client.post(preview, headers=auth_headers, json={"year": 2025, "user_id": "other"}).status_code == 422
    assert client.post(preview, headers=auth_headers, json={"year": 2025}).json()["months"] == 0
    p = dict(year=2025, occupation="Salaried")
    assert client.post(url, json=p).status_code in (401, 403)
    assert client.post(url, headers=auth_headers, json=p).status_code == 404
    for bad in (dict(year=2023), dict(tds=-1), dict(salary="NaN"), dict(user_id="forged")):
        assert client.post(url, headers=auth_headers, json={**p, **bad}).status_code == 422
    book = Workbook()
    book.active.append(["Transaction date", "description", "debit_amount", "credit_amount"])
    book.active.append([datetime(2025, 10, 8), "SALARY OCT", 0, 100000])
    buf = BytesIO()
    book.save(buf)
    result = client.post("/statements/upload", headers=auth_headers, files={"file": ("test.xlsx", buf.getvalue())})
    assert result.status_code == 202
    defaults = client.post(preview, headers=auth_headers, json={"year": 2025})
    assert "no-store" in defaults.headers["Cache-Control"]
    assert defaults.json()["salary"] == 100000 and "transactions" not in defaults.json()
    assert client.post(preview, headers=auth_headers, json={"year": 2026}).json()["salary"] == 0
    response = client.post(url, headers=auth_headers, json=p)
    assert response.status_code == 200, response.text
    assert "no-store" in response.headers["Cache-Control"]
    data = response.json()
    assert data["comparison"] is None and data["monthly"]["2025-10"]["credits"] == 100000
    p.update(ordinary_resident=True, salary=1400000)
    assert client.post(url, headers=auth_headers, json=p).json()["comparison"]["new"]["payable"] == 81900
    for fmt, prefix in [("xlsx", b"PK"), ("pdf", b"%PDF")]:
        data = client.post(url+"?export="+fmt, headers=auth_headers, json=p).json()
        assert base64.b64decode(data["content"]).startswith(prefix)

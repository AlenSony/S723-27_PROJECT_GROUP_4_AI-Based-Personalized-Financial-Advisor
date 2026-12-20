"""Counterparty data is separate from transfer references and transaction hashes."""
import pytest

from app.api.routes.statements import _parse_file
from app.ml.category_suggestions import payee_identity
from app.ml.parser.column_mapper import detect_header
from app.ml.parser.payee_extractor import extract_payee_details, extract_payee_id
from app.ml.parser.row_parser import parse_rows
from app.ml.transaction_id import assign_transaction_ids
from app.ml.upi_review import review_upi_payee


@pytest.mark.parametrize("text,method,name,ref", [
    ("FT_IMPS/IFI/123456789012/ANU__KUMAR/IMPS_TRANSFER", "IMPS", "ANU KUMAR", "123456789012"),
    ("NFT/EXAMPLE__SHOP/AB12345678/EXAMPLE_BANK", "NEFT", "EXAMPLE SHOP", "AB12345678"),
    ("NEFT/DR/N12345678/Example Store", "NEFT", "Example Store", "N12345678"),
    ("RTGS-HDFC0012345678-Example Stores", "RTGS", "Example Stores", "HDFC0012345678"),
    ("ACHCR/EXAMPLE_COMPANY/987654321012/ABC", "ACHCR", "EXAMPLE COMPANY", ""),
    ("ACHDR/INDIAN_CLEARING_CORP/AB123 456789/S", "ACHDR", "INDIAN CLEARING CORP", ""),
    ("POS/Corner Market/Card ending 5432", "POS", "Corner Market", ""),
    ("IMPS/123456789012/FROM A/C XX1234", "IMPS", "", "123456789012"),
])
def test_non_upi_fields(text, method, name, ref):
    result = extract_payee_details(text)
    assert (result["payment_method"], result["payee_name"], result["payment_reference"]) == (method, name, ref)
    assert not result["payee_id"]


def test_transfer_bank_and_memo_are_not_payee_or_reference():
    result = extract_payee_details("NEFT DR-SBIN0001234-Example Shop-N123456789012-UPI another@upi")
    assert result["payment_method"] == "NEFT" and result["payee_bank"] == "SBIN0001234"
    assert result["payee_name"] == "Example Shop"
    assert result["payment_reference"] == "N123456789012"
    assert not result["payee_id"]


def test_continuation_uses_complete_address_preserving_original_fingerprint():
    rows = [
        ["Date", "Description", "Debit", "Credit", "Balance"],
        ["01/03/2026", "UPI/DR/123456789012/Green_Cafe/SBIN/green-shop@ok", "100", "", "400"],
        ["", "axis/Paid to other@bank", "", "", ""],
    ]
    entries, _ = parse_rows(rows[1:], detect_header(rows))
    row, = entries
    assert row["payee_name"] == "Green Cafe"
    assert row["payee_bank"] == "SBIN"
    assert row["payee_id"] == "green-shop@okaxis"
    assert row["payment_reference"] == "123456789012"
    assert review_upi_payee(row["description"], "") == ("green-shop@okaxis", "Green Cafe")
    assert row["_identity_payee"] == "shop@ok"
    stored = dict(row, amount=100, is_expense=True)
    original = dict(stored, payee_id=stored["_identity_payee"])
    original.pop("_identity_payee")
    assert assign_transaction_ids([stored], "owner")[0]["transaction_id"] == (
        assign_transaction_ids([original], "owner")[0]["transaction_id"])


def test_bank_name_column_respects_transfer_direction():
    rows = [
        ["Date", "Description", "Beneficiary Name", "Remitter Name", "Debit", "Credit", "Balance"],
        ["01/03/2026", "Transfer", "Local Store", "Account owner", "150", "", "200"],
        ["02/03/2026", "Transfer", "Account owner", "Employer", "", "250", "450"],
    ]
    entries, _ = parse_rows(rows[1:], detect_header(rows))
    assert [r["payee_name"] for r in entries] == ["Local Store", "Employer"]


@pytest.mark.parametrize("text", [
    "Payment to contact@example.com", "UPI/123456789012/NA/memo@upi",
    "UPI/DR/123456789012/Example/SBIN/-/other@ybl",
    "UPI/DR/123456789012/Example/SBIN/a@/other@ybl",
    "UPI/DR/123456789012/Example/SBIN/ask other@upi",
    "UPIOUT/123456789012/contact other@upi/Paid/0000",
    "UPI/from a@upi to b@upi", "IMPS reference 12349876543210",
])
def test_unreliable_payee_keys_rejected(text):
    assert not extract_payee_id(text)
    assert not extract_payee_details(text)["payee_id"]


def test_compact_address_clipped_mid_suffix_is_display_only():
    text = "UPIOUT/123456789012/abcdefghijklmnopq@okicic/Paid/5812"
    fields = extract_payee_details(text)
    assert fields["payee_address"] == "abcdefghijklmnopq@okicic"
    assert fields["payee_address_partial"]
    assert not fields["payee_id"]
    assert fields["merchant_code"] == "5812" and fields["merchant_type"] == "Restaurant"
    assert not fields["payee_name"]
    assert payee_identity({"description": text, "is_expense": True}) is None
    assert review_upi_payee(text, fields["payee_address"])[0] is None
    complete = text.replace("q@okicic", "@okicici")
    assert extract_payee_id(complete) == "abcdefghijklmnop@okicici"


def test_merchant_code_requires_structured_debit_and_separate_field():
    text = "UPIOUT/123456789012/q12345@ybl/5814"
    assert extract_payee_details(text)["merchant_type"] == "Fast food"
    assert not extract_payee_details(text, debit=False)["merchant_code"]
    for other in ("UPI_IN/123456789012/q12345@ybl/Paid/5814", text + "/0000",
                  text.replace("5814", "paid 5814"), text.replace("123456789012", "123")):
        assert not extract_payee_details(other)["merchant_code"]


def test_csv_payee_and_explicit_name(tmp_path):
    csv = tmp_path / "rows.csv"
    csv.write_text("transaction_date,description,debit_amount,credit_amount,payee_name\n"
                   "2026-02-01,UPI-Pantry-shop-one@upi-123,100,0,Local Pantry\n")
    row = _parse_file("check", str(csv), ".csv", None).iloc[0]
    assert row.payee_id == "shop-one@upi"
    assert row.payee_name == "Local Pantry"
    assert row["_identity_payee"] == ""


def test_import_review_and_search_use_same_details(client, auth_headers):
    text = "UPIOUT/123456789012/q12345@ybl/Paid/5812"
    csv = f"transaction_date,description,debit_amount,credit_amount\n2026-03-02,{text},110,0\n"
    upload = client.post("/statements/upload", headers=auth_headers, files={
        "file": ("details.csv", csv.encode(), "text/csv")})
    job = upload.json()["job_id"]
    result = client.get(f"/statements/result/{job}", headers=auth_headers).json()["transactions"][0]
    assert result["description"] == text and result["merchant_type"] == "Restaurant"
    search = client.post("/transactions/review/search", headers=auth_headers, json={"search": "Restaurant"})
    row, = search.json()["transactions"]
    assert row["payee_address"] == "q12345@ybl" and row["merchant_code"] == "5812"
    assert row["needs_review"] and row["payment_reference"] == "123456789012"

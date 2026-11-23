"""
Unit tests for the bank statement parser.

Validates:
- Column mapping across 3 different Indian bank layouts (HDFC, SBI, ICICI)
- Indian amount normalization (₹, Rs., commas, Dr/Cr)
- Multi-format date parsing → ISO
- Multi-line row merging
- Non-transaction row filtering
- Payee ID extraction (UPI VPA, NEFT refs, account fragments)
- Balance reconciliation (pass and fail cases)
"""
import pytest

from app.ml.parser.column_mapper import detect_header
from app.ml.parser.amount_normalizer import (
    normalize_amount,
    split_debit_credit,
    parse_date,
)
from app.ml.parser.payee_extractor import extract_payee_id
from app.ml.parser.row_parser import parse_rows
from app.ml.parser.reconciler import reconcile
from app.ml.parser.bank_detector import detect_bank


def test_pdf_with_clipped_amount_headers_wrapped_dates_and_blank_amounts(tmp_path):
    from reportlab.lib import colors
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Table

    from app.ml.parser import parse_statement

    path = tmp_path / "clipped-ledger.pdf"
    pdf = canvas.Canvas(str(path))
    # Reproduce the clipped text the table extractor sees without using a
    # customer's PDF. The last CR refers to the balance, not the transaction.
    header = [
        "Sl No", "Date", "Value Date", "Particulars", "Tran Typ",
        "eCheque Details", "Withdraw", "aDlseposits", "Balance", "Dr/Cr",
    ]
    pages = [
        [
            ["1", "03-May-\n2026", "03-May-\n2026", "Purchase", "", "", "125.50", "", "874.50", "CR"],
            ["2", "04-May-\n2026", "05-May-\n2026", "Deposit", "", "", "", "250.75", "1125.25", "CR"],
        ],
        [
            ["3", "06-May-\n2026", "06-May-\n2026", "Purchase", "", "", "20", "", "1105.25", "CR"],
            ["4", "07-May-\n2026", "07-May-\n2026", "Balance only", "", "", "", "", "1105.25", "CR"],
            ["", "", "", "", "", "", "145.50", "250.75", "1105.25", ""],
        ],
    ]
    for rows in pages:
        table = Table(
            [header, *rows],
            colWidths=[35, 52, 58, 95, 45, 78, 55, 60, 54, 36],
            style=[("GRID", (0, 0), (-1, -1), 0.5, colors.black)],
        )
        table.wrapOn(pdf, 570, 700)
        table.drawOn(pdf, 12, 675)
        pdf.showPage()
    pdf.save()

    result = parse_statement(str(path))
    columns = ["transaction_date", "value_date", "debit_amount", "credit_amount", "balance"]
    assert list(result[columns].itertuples(index=False, name=None)) == [
        ("2026-05-03", "2026-05-03", 125.50, 0, 874.50),
        ("2026-05-04", "2026-05-05", 0, 250.75, 1125.25),
        ("2026-05-06", "2026-05-06", 20, 0, 1105.25),
    ]


# ═══════════════════════════════════════════════════════════════════════════════
# Column Mapping Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestColumnMappingHDFC:
    """Test column detection for HDFC-style headers (separate Withdrawal/Deposit)."""

    def test_header_detected(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.header_row_index == 0

    def test_transaction_date_mapped(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.mapping["transaction_date"] == 0

    def test_description_mapped(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.mapping["description"] == 1

    def test_value_date_mapped(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.mapping["value_date"] == 3

    def test_debit_mapped(self, hdfc_table_rows, hdfc_expected_columns):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.mapping["debit"] == hdfc_expected_columns["debit"]

    def test_credit_mapped(self, hdfc_table_rows, hdfc_expected_columns):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.mapping["credit"] == hdfc_expected_columns["credit"]

    def test_balance_mapped(self, hdfc_table_rows, hdfc_expected_columns):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.mapping["balance"] == hdfc_expected_columns["balance"]

    def test_separate_dr_cr_mode(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        assert col_map.has_separate_dr_cr is True


class TestColumnMappingSBI:
    """Test column detection for SBI-style headers (Debit/Credit columns)."""

    def test_header_detected(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        assert col_map.header_row_index == 0

    def test_transaction_date_mapped(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        assert col_map.mapping["transaction_date"] == 0

    def test_description_mapped(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        assert col_map.mapping["description"] == 1

    def test_debit_credit_mapped(self, sbi_table_rows, sbi_expected_columns):
        col_map = detect_header(sbi_table_rows)
        assert col_map.mapping["debit"] == sbi_expected_columns["debit"]
        assert col_map.mapping["credit"] == sbi_expected_columns["credit"]

    def test_separate_dr_cr_mode(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        assert col_map.has_separate_dr_cr is True


class TestColumnMappingICICI:
    """Test column detection for ICICI-style headers (single Amount + Dr/Cr)."""

    def test_header_detected(self, icici_table_rows):
        col_map = detect_header(icici_table_rows)
        assert col_map.header_row_index == 0

    def test_amount_column_mapped(self, icici_table_rows):
        col_map = detect_header(icici_table_rows)
        assert col_map.mapping["amount"] == 2

    def test_dr_cr_indicator_mapped(self, icici_table_rows):
        col_map = detect_header(icici_table_rows)
        assert col_map.mapping["dr_cr"] == 3
        assert col_map.has_dr_cr_indicator is True

    def test_single_amount_mode(self, icici_table_rows):
        col_map = detect_header(icici_table_rows)
        assert col_map.has_separate_dr_cr is False


# ═══════════════════════════════════════════════════════════════════════════════
# Amount Normalization Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestAmountNormalization:
    """Test Indian number format parsing and currency symbol stripping."""

    def test_indian_format(self, amount_samples):
        for raw, expected in amount_samples:
            result = normalize_amount(raw)
            assert result == expected, f"normalize_amount({raw!r}) = {result}, expected {expected}"

    def test_rupee_symbol(self):
        assert normalize_amount("₹1,23,456.00") == 123456.00

    def test_rs_prefix(self):
        assert normalize_amount("Rs. 5,000") == 5000.00

    def test_inr_prefix(self):
        assert normalize_amount("INR 10,000.00") == 10000.00

    def test_parenthesized_debit(self):
        assert normalize_amount("(1,234.56)") == 1234.56

    def test_empty_string(self):
        assert normalize_amount("") == 0.0

    def test_none_value(self):
        assert normalize_amount(None) == 0.0

    def test_large_indian_number(self):
        assert normalize_amount("12,34,567.89") == 1234567.89

    def test_no_decimals(self):
        assert normalize_amount("5,000") == 5000.00


class TestSplitDebitCredit:
    """Test Dr/Cr splitting for single-amount-column banks."""

    def test_dr_indicator(self):
        debit, credit = split_debit_credit("5,000.00", "Dr")
        assert debit == 5000.00
        assert credit == 0.0

    def test_cr_indicator(self):
        debit, credit = split_debit_credit("10,000.00", "Cr")
        assert debit == 0.0
        assert credit == 10000.00

    def test_inline_dr(self):
        debit, credit = split_debit_credit("5,000.00 Dr")
        assert debit == 5000.00
        assert credit == 0.0

    def test_inline_cr(self):
        debit, credit = split_debit_credit("10,000.00 Cr")
        assert debit == 0.0
        assert credit == 10000.00

    def test_negative_sign_is_debit(self):
        debit, credit = split_debit_credit("-5,000.00")
        assert debit == 5000.00
        assert credit == 0.0

    def test_positive_is_credit(self):
        debit, credit = split_debit_credit("10,000.00")
        assert debit == 0.0
        assert credit == 10000.00

    def test_empty_amount(self):
        debit, credit = split_debit_credit("")
        assert debit == 0.0
        assert credit == 0.0


# ═══════════════════════════════════════════════════════════════════════════════
# Date Parsing Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestDateParsing:
    """Test multi-format date parsing into ISO format."""

    def test_all_formats(self, date_samples):
        for raw, expected in date_samples:
            result = parse_date(raw)
            assert result == expected, f"parse_date({raw!r}) = {result!r}, expected {expected!r}"

    def test_dd_slash_mm_slash_yyyy(self):
        assert parse_date("31/01/2026") == "2026-01-31"

    def test_dd_dash_mm_dash_yyyy(self):
        assert parse_date("31-01-2026") == "2026-01-31"

    def test_dd_mmm_yyyy(self):
        assert parse_date("12 Jan 2026") == "2026-01-12"

    def test_dd_dash_mmm_dash_yyyy(self):
        assert parse_date("01-Apr-2026") == "2026-04-01"

    def test_two_digit_year(self):
        assert parse_date("31/01/26") == "2026-01-31"

    def test_empty_string(self):
        assert parse_date("") == ""

    def test_none_value(self):
        assert parse_date(None) == ""


# ═══════════════════════════════════════════════════════════════════════════════
# Multi-line Merge Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestMultiLineMerge:
    """Test that continuation rows are merged into the parent transaction."""

    def test_hdfc_multiline_merge(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        data_rows = hdfc_table_rows[col_map.header_row_index + 1:]
        transactions, _ = parse_rows(data_rows, col_map)

        # The UPI transaction (row 2) should have the continuation (row 3) merged
        upi_txn = next(
            (t for t in transactions if "UPI" in t["description"]),
            None,
        )
        assert upi_txn is not None
        assert "HDFC Bank Mobile Banking" in upi_txn["description"]
        assert "Payment to ravi.kumar@okicici" in upi_txn["description"]

    def test_sbi_multiline_merge(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        data_rows = sbi_table_rows[col_map.header_row_index + 1:]
        transactions, _ = parse_rows(data_rows, col_map)

        # Swiggy transaction should have continuation merged
        swiggy_txn = next(
            (t for t in transactions if "SWIGGY" in t["description"]),
            None,
        )
        assert swiggy_txn is not None
        assert "ORDER ID 98765" in swiggy_txn["description"]
        assert "FOOD DELIVERY" in swiggy_txn["description"]

    def test_icici_multiline_merge(self, icici_table_rows):
        col_map = detect_header(icici_table_rows)
        data_rows = icici_table_rows[col_map.header_row_index + 1:]
        transactions, _ = parse_rows(data_rows, col_map)

        # Insurance transaction should have policy number merged
        ins_txn = next(
            (t for t in transactions if "Insurance" in t["description"]),
            None,
        )
        assert ins_txn is not None
        assert "Policy No" in ins_txn["description"]

    def test_continuation_not_counted_as_transaction(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        data_rows = hdfc_table_rows[col_map.header_row_index + 1:]
        transactions, _ = parse_rows(data_rows, col_map)

        # Should have exactly 3 transactions (not 4, because the continuation
        # row is merged, and opening/closing balance are filtered out)
        assert len(transactions) == 3


# ═══════════════════════════════════════════════════════════════════════════════
# Non-Transaction Filtering Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestNonTransactionFiltering:
    """Test that summary rows and boilerplate are excluded from transactions."""

    def test_opening_balance_not_transaction(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        data_rows = hdfc_table_rows[col_map.header_row_index + 1:]
        transactions, balance_info = parse_rows(data_rows, col_map)

        # No transaction should have "Opening Balance" as description
        descs = [t["description"] for t in transactions]
        assert not any("Opening Balance" in d for d in descs)

    def test_closing_balance_not_transaction(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        data_rows = sbi_table_rows[col_map.header_row_index + 1:]
        transactions, balance_info = parse_rows(data_rows, col_map)

        descs = [t["description"] for t in transactions]
        assert not any("Closing Balance" in d for d in descs)

    def test_balance_info_extracted(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        data_rows = hdfc_table_rows[col_map.header_row_index + 1:]
        _, balance_info = parse_rows(data_rows, col_map)

        assert balance_info["opening_balance"] == 50000.00
        assert balance_info["closing_balance"] == 121001.00

    def test_disclaimer_skipped(self):
        """Rows with disclaimer text should be skipped."""
        rows = [
            ["Date", "Description", "Debit", "Credit", "Balance"],
            ["", "This is a computer generated statement", "", "", ""],
            ["01/01/2026", "UPI Payment", "500.00", "", "9,500.00"],
            ["", "Terms and conditions apply", "", "", ""],
        ]
        col_map = detect_header(rows)
        data_rows = rows[col_map.header_row_index + 1:]
        transactions, _ = parse_rows(data_rows, col_map)

        # Should have only the UPI transaction
        assert len(transactions) == 1
        assert "UPI Payment" in transactions[0]["description"]

    def test_dated_credits_survive_text_filters_but_balance_only_rows_do_not(self):
        rows = [
            ["Date", "Description", "Debit", "Credit", "Balance"],
            ["01/06/2026", "INTEREST CREDIT", "-", "26.00", "1,026.00"],
            ["01/06/2026", "Balance", "-", "-", "1,026.00"],
            ["02/06/2026", "Cash deposit at branch", "-", "5,300.00", "6,326.00"],
            ["02/06/2026", "Page 2", "0.00", "0.00", "6,326.00"],
        ]
        col_map = detect_header(rows)
        transactions, _ = parse_rows(rows[1:], col_map)

        assert [(t["description"], t["credit_amount"]) for t in transactions] == [
            ("INTEREST CREDIT", 26.0),
            ("Cash deposit at branch", 5300.0),
        ]


# ═══════════════════════════════════════════════════════════════════════════════
# Payee Extraction Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestPayeeExtraction:
    """Test payee ID extraction from narrations."""

    def test_upi_vpa_extraction(self):
        assert extract_payee_id("Payment to ravi.kumar@okicici") == "ravi.kumar@okicici"

    def test_neft_reference_extraction(self):
        result = extract_payee_id("NEFT/N123456789012/SALARY APRIL 2026")
        assert result == "NEFT/N123456789012"

    def test_imps_reference_extraction(self):
        result = extract_payee_id("IMPS/412345/FROM A/C XX5678")
        assert result == "IMPS/412345"

    def test_phone_number_extraction(self):
        result = extract_payee_id("UPI/9876543210@ybl/Transfer")
        assert result == "9876543210@ybl"

    def test_account_fragment_extraction(self):
        result = extract_payee_id("Transfer to A/C XX456789")
        assert result == "ACCT-XX456789"

    def test_no_payee(self):
        result = extract_payee_id("POS/AMAZON RETAIL/Card ending 4471")
        assert result == ""

    def test_empty_narration(self):
        assert extract_payee_id("") == ""

    def test_payee_samples(self, narration_samples):
        for narration, expected in narration_samples:
            result = extract_payee_id(narration)
            assert result == expected, (
                f"extract_payee_id({narration!r}) = {result!r}, "
                f"expected {expected!r}"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# Balance Reconciliation Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestReconciliation:
    """Test balance reconciliation logic."""

    def test_valid_reconciliation(self, reconciliation_valid):
        result = reconcile(
            transactions=reconciliation_valid["transactions"],
            opening_balance=reconciliation_valid["opening_balance"],
            closing_balance=reconciliation_valid["closing_balance"],
        )
        assert result is True

    def test_invalid_reconciliation(self, reconciliation_invalid):
        result = reconcile(
            transactions=reconciliation_invalid["transactions"],
            opening_balance=reconciliation_invalid["opening_balance"],
            closing_balance=reconciliation_invalid["closing_balance"],
        )
        assert result is False

    def test_missing_opening_balance(self):
        result = reconcile(
            transactions=[{"debit_amount": 100, "credit_amount": 0}],
            opening_balance=None,
            closing_balance=1000.00,
        )
        # Should return True (reconciliation skipped)
        assert result is True

    def test_missing_closing_balance(self):
        result = reconcile(
            transactions=[{"debit_amount": 100, "credit_amount": 0}],
            opening_balance=1000.00,
            closing_balance=None,
        )
        assert result is True

    def test_float_tolerance(self):
        """Reconciliation should pass within the tolerance window."""
        result = reconcile(
            transactions=[
                {"debit_amount": 0.0, "credit_amount": 100.00},
            ],
            opening_balance=1000.00,
            closing_balance=1100.49,  # Within ₹0.50 tolerance
        )
        assert result is True

    def test_float_tolerance_exceeded(self):
        """Reconciliation should fail when difference exceeds tolerance."""
        result = reconcile(
            transactions=[
                {"debit_amount": 0.0, "credit_amount": 100.00},
            ],
            opening_balance=1000.00,
            closing_balance=1101.00,  # Exceeds tolerance
        )
        assert result is False


# ═══════════════════════════════════════════════════════════════════════════════
# Bank Detection Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestBankDetection:
    """Test bank name detection from page text."""

    def test_hdfc_detection(self):
        assert detect_bank("HDFC Bank Statement of Account") == "HDFC"

    def test_sbi_detection(self):
        assert detect_bank("State Bank of India - Account Statement") == "SBI"

    def test_icici_detection(self):
        assert detect_bank("ICICI Bank Ltd. Transaction Statement") == "ICICI"

    def test_axis_detection(self):
        assert detect_bank("Axis Bank Account Statement") == "Axis"

    def test_kotak_detection(self):
        assert detect_bank("Kotak Mahindra Bank - Statement") == "Kotak"

    def test_unknown_bank(self):
        assert detect_bank("Some Random Bank Statement") == "Unknown"

    def test_empty_text(self):
        assert detect_bank("") == "Unknown"


# ═══════════════════════════════════════════════════════════════════════════════
# End-to-End Row Parsing Tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestEndToEndParsing:
    """Integration tests: parse raw rows from each bank format end-to-end."""

    def test_hdfc_full_parse(self, hdfc_table_rows):
        col_map = detect_header(hdfc_table_rows)
        data_rows = hdfc_table_rows[col_map.header_row_index + 1:]
        transactions, balance_info = parse_rows(
            data_rows, col_map, bank_name="HDFC", page_num=1,
        )

        assert len(transactions) == 3
        assert transactions[0]["transaction_date"] == "2026-04-02"
        assert transactions[0]["debit_amount"] == 1500.00
        assert transactions[0]["credit_amount"] == 0.0
        assert transactions[0]["source_bank"] == "HDFC"

        # NEFT salary credit
        assert transactions[1]["credit_amount"] == 75000.00
        assert transactions[1]["debit_amount"] == 0.0

    def test_sbi_full_parse(self, sbi_table_rows):
        col_map = detect_header(sbi_table_rows)
        data_rows = sbi_table_rows[col_map.header_row_index + 1:]
        transactions, balance_info = parse_rows(
            data_rows, col_map, bank_name="SBI", page_num=1,
        )

        assert len(transactions) == 3
        # First transaction: Swiggy debit
        assert transactions[0]["debit_amount"] == 850.00
        # Second transaction: IMPS credit
        assert transactions[1]["credit_amount"] == 15000.00

    def test_icici_full_parse(self, icici_table_rows):
        col_map = detect_header(icici_table_rows)
        data_rows = icici_table_rows[col_map.header_row_index + 1:]
        transactions, balance_info = parse_rows(
            data_rows, col_map, bank_name="ICICI", page_num=1,
        )

        # 4 transactions: UPI debit, NEFT credit, NACH debit (with merged
        # continuation), UPI transfer debit.  Opening/closing balance filtered.
        assert len(transactions) == 4
        # First transaction: UPI debit
        assert transactions[0]["debit_amount"] == 5000.00
        assert transactions[0]["credit_amount"] == 0.0
        # Second transaction: NEFT credit
        assert transactions[1]["debit_amount"] == 0.0
        assert transactions[1]["credit_amount"] == 50000.00
        # Third: NACH insurance debit
        assert transactions[2]["debit_amount"] == 12500.00
        # Fourth: UPI transfer debit
        assert transactions[3]["debit_amount"] == 2000.00

    def test_output_schema_completeness(self, hdfc_table_rows):
        """Verify all required output columns are present in each transaction."""
        col_map = detect_header(hdfc_table_rows)
        data_rows = hdfc_table_rows[col_map.header_row_index + 1:]
        transactions, _ = parse_rows(data_rows, col_map)

        required_keys = {
            "transaction_date", "value_date", "description",
            "debit_amount", "credit_amount", "balance",
            "payee_id", "source_bank", "source_page",
            "extraction_method", "extraction_confidence",
        }

        for txn in transactions:
            assert required_keys.issubset(txn.keys()), (
                f"Missing keys: {required_keys - txn.keys()}"
            )


class TestContentShapeFallback:
    @pytest.fixture
    def fallback_table_rows(self):
        return [
            ["", "", "", "", "", "", "Balance"],  # header missing other keywords
            ["01/01/2026", "01/01/2026", "Opening Balance", "-", "-", "-", "50,000.00"],
            ["02/01/2026", "02/01/2026", "UPI/PAYEE", "REF123", "500.00", "-", "49,500.00"],
            ["03/01/2026", "03/01/2026", "NEFT/SALARY", "-", "-", "10,000.00", "59,500.00"],
            ["04/01/2026", "04/01/2026", "Closing Balance", "-", "-", "-", "59,500.00"],
        ]
        
    def test_header_keyword_matching_fails(self, fallback_table_rows):
        from app.ml.parser.column_mapper import _score_header_row
        
        best_score = max(_score_header_row(row) for row in fallback_table_rows)
        assert best_score < 3, "Header keyword matching should fail on this fixture"
        
    def test_fallback_detects_columns(self, fallback_table_rows):
        col_map = detect_header(fallback_table_rows)
        assert col_map.header_row_index == -1
        assert col_map.get("value_date") == 0
        assert col_map.get("transaction_date") == 1
        assert col_map.get("description") == 2
        assert col_map.get("reference") == 3
        assert col_map.get("debit") == 4
        assert col_map.get("credit") == 5
        assert col_map.get("balance") == 6
        
    def test_fallback_full_parse(self, fallback_table_rows):
        col_map = detect_header(fallback_table_rows)
        # Without header row, data_rows is all rows
        data_rows = fallback_table_rows
        transactions, balance_info = parse_rows(data_rows, col_map, bank_name="UNKNOWN", page_num=1)
        
        # 2 real transactions
        assert len(transactions) == 2
        
        assert transactions[0]["debit_amount"] == 500.00
        assert transactions[0]["credit_amount"] == 0.0
        assert transactions[0]["balance"] == 49500.00
        
        assert transactions[1]["debit_amount"] == 0.0
        assert transactions[1]["credit_amount"] == 10000.00
        assert transactions[1]["balance"] == 59500.00
        
        from app.ml.parser.reconciler import reconcile
        assert reconcile(transactions, 50000.00, 59500.00)

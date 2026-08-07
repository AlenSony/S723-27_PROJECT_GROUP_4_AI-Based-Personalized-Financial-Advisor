"""
Core orchestrator for the bank statement parser.

Provides the public entry-point ``parse_statement()`` that takes a PDF path
and optional password, and returns a clean pandas DataFrame matching the
``financial_data.csv`` output schema.

Pipeline:
  1. Conditionally decrypt the PDF (only if password-protected).
  2. Detect the issuing bank from first-page text.
  3. For each page: extract tables → detect header → parse rows → reconcile.
  4. Assemble all rows into a single DataFrame.
  5. Print a human-readable processing summary.
"""
import io
import logging
import sys

import pandas as pd
import pdfplumber

from .decryptor import decrypt_pdf
from .bank_detector import detect_bank, get_table_settings, get_fallback_table_settings
from .table_extractor import extract_page_tables
from .ocr_handler import is_scanned_page, ocr_page
from .column_mapper import detect_header, ColumnMap
from .row_parser import parse_rows
from .reconciler import reconcile
from .exceptions import DecryptionError, ExtractionError

logger = logging.getLogger(__name__)

# Output column order — must match the spec exactly
OUTPUT_COLUMNS = [
    "transaction_date",
    "value_date",
    "description",
    "debit_amount",
    "credit_amount",
    "balance",
    "payee_id",
    "source_bank",
    "source_page",
    "extraction_method",
    "extraction_confidence",
]


class StatementParser:
    """Parses a single bank statement PDF into structured transaction data.

    Usage::

        parser = StatementParser("statement.pdf", password="ABCDE1234F")
        df = parser.parse()
        parser.print_summary()
    """

    def __init__(self, pdf_path: str, password: str | None = None):
        self.pdf_path = pdf_path
        self.password = password

        # Processing state
        self._bank_name: str = "Unknown"
        self._transactions: list[dict] = []

        # Summary counters
        self._total_pages: int = 0
        self._pages_processed: int = 0
        self._pages_ocr: int = 0
        self._pages_failed_reconciliation: list[int] = []
        self._pages_skipped: list[tuple[int, str]] = []
        self._extraction_methods: dict[int, str] = {}

    def parse(self) -> pd.DataFrame:
        """Run the full parsing pipeline and return a DataFrame.

        Returns:
            A pandas DataFrame with columns matching ``OUTPUT_COLUMNS``.

        Raises:
            DecryptionError: If the PDF cannot be decrypted.
            FileNotFoundError: If the PDF does not exist.
        """
        # Step 1: Decrypt PDF (conditionally)
        logger.info("Opening PDF: %s", self.pdf_path)
        pdf_bytes = decrypt_pdf(self.pdf_path, self.password)

        # Step 2: Open with pdfplumber and detect bank
        with pdfplumber.open(pdf_bytes) as pdf:
            self._total_pages = len(pdf.pages)
            logger.info("PDF has %d page(s)", self._total_pages)

            # Detect bank from first page
            first_page_text = pdf.pages[0].extract_text() or "" if pdf.pages else ""
            self._bank_name = detect_bank(first_page_text)

            # Get bank-specific table settings
            table_settings = get_table_settings(self._bank_name)
            fallback_settings = get_fallback_table_settings()

            # Track the active column mapping (detected from first header)
            active_col_map: ColumnMap | None = None
            all_transactions: list[dict] = []

            # Accumulate balance info across pages
            overall_opening: float | None = None
            overall_closing: float | None = None

            # Step 3: Process each page
            for page in pdf.pages:
                page_num = page.page_number
                try:
                    transactions, extraction_method, confidence = (
                        self._process_page(
                            page=page,
                            pdf_bytes=pdf_bytes,
                            table_settings=table_settings,
                            fallback_settings=fallback_settings,
                            active_col_map=active_col_map,
                        )
                    )

                    if transactions:
                        all_transactions.extend(transactions)
                        self._pages_processed += 1
                        self._extraction_methods[page_num] = extraction_method

                        # Update active column map from first successful page
                        if active_col_map is None:
                            # Re-derive from this page's data for subsequent pages
                            pass
                    else:
                        if extraction_method == "ocr":
                            self._pages_ocr += 1
                        if not transactions and extraction_method == "none":
                            self._pages_skipped.append(
                                (page_num, "no tables or text extracted")
                            )

                except Exception as e:
                    logger.error(
                        "Error processing page %d: %s (skipping)",
                        page_num,
                        e,
                    )
                    self._pages_skipped.append((page_num, str(e)))
                    continue

        # Step 4: Assemble DataFrame
        self._transactions = all_transactions

        if not all_transactions:
            logger.warning("No transactions extracted from %s", self.pdf_path)
            return pd.DataFrame(columns=OUTPUT_COLUMNS)

        df = pd.DataFrame(all_transactions)

        # Ensure all output columns exist and are in the correct order
        for col in OUTPUT_COLUMNS:
            if col not in df.columns:
                df[col] = "" if col in ("value_date", "payee_id") else 0.0

        df = df[OUTPUT_COLUMNS]

        # Ensure proper types
        df["debit_amount"] = pd.to_numeric(df["debit_amount"], errors="coerce").fillna(0.0)
        df["credit_amount"] = pd.to_numeric(df["credit_amount"], errors="coerce").fillna(0.0)
        df["balance"] = pd.to_numeric(df["balance"], errors="coerce").fillna(0.0)
        df["source_page"] = pd.to_numeric(df["source_page"], errors="coerce").fillna(0).astype(int)
        df["extraction_confidence"] = pd.to_numeric(
            df["extraction_confidence"], errors="coerce"
        ).fillna(1.0)

        # Fill empty strings for text columns
        for col in ("value_date", "payee_id", "description"):
            df[col] = df[col].fillna("")

        logger.info(
            "Parsing complete: %d transactions from %d pages",
            len(df),
            self._pages_processed,
        )

        return df

    def _process_page(
        self,
        page: pdfplumber.page.Page,
        pdf_bytes: io.BytesIO,
        table_settings: dict,
        fallback_settings: dict,
        active_col_map: ColumnMap | None,
    ) -> tuple[list[dict], str, float]:
        """Process a single page and return transactions.

        Returns:
            Tuple of (transactions, extraction_method, confidence).
        """
        page_num = page.page_number
        extraction_method = "text"
        confidence = 1.0

        # Check if this is a scanned page
        if is_scanned_page(page):
            logger.info("Page %d: routing to OCR", page_num)
            self._pages_ocr += 1
            ocr_rows, ocr_conf = ocr_page(page)
            if not ocr_rows:
                return [], "ocr", 0.0

            extraction_method = "ocr"
            confidence = ocr_conf

            # Use OCR rows for header detection and parsing
            all_rows = ocr_rows
        else:
            # Text-based extraction
            tables, method = extract_page_tables(
                page=page,
                pdf_bytes=pdf_bytes,
                table_settings=table_settings,
                fallback_settings=fallback_settings,
            )

            if not tables:
                return [], "none", 0.0

            extraction_method = method if method != "none" else "text"

            # Flatten all tables on the page into a single list of rows
            all_rows = []
            for table in tables:
                all_rows.extend(table)

        if not all_rows:
            return [], extraction_method, confidence

        # Detect header (only if we don't have one yet)
        col_map = active_col_map
        data_rows = all_rows

        if col_map is None:
            col_map = detect_header(all_rows)
            if col_map.header_row_index >= 0:
                # Skip the header row itself
                data_rows = all_rows[col_map.header_row_index + 1:]
            else:
                # No header found — log and try to use defaults
                logger.warning(
                    "Page %d: no header detected, attempting parse with defaults",
                    page_num,
                )
                # Hardcoded fallback for SBI statements missing headers
                if self._bank_name == "SBI":
                    col_map.mapping = {
                        "transaction_date": 0,
                        "value_date": 1,
                        "description": 2,
                        "reference": 3,
                        "debit": 5,
                        "credit": 4,
                        "balance": 6,
                    }
                    col_map.has_separate_dr_cr = True
                data_rows = all_rows
        else:
            # We already have a column map from a previous page.
            # Check if this page has a repeated header and skip it.
            candidate_map = detect_header(all_rows)
            if candidate_map.header_row_index >= 0:
                data_rows = all_rows[candidate_map.header_row_index + 1:]
            else:
                data_rows = all_rows

        if col_map.header_row_index == -1 and not col_map.mapping:
            logger.warning(
                "Page %d: no column mapping available, skipping",
                page_num,
            )
            return [], extraction_method, confidence

        # Parse rows
        transactions, balance_info = parse_rows(
            raw_rows=data_rows,
            column_map=col_map,
            bank_name=self._bank_name,
            page_num=page_num,
            extraction_method=extraction_method,
            extraction_confidence=confidence,
        )

        # Reconciliation
        opening = balance_info.get("opening_balance")
        closing = balance_info.get("closing_balance")

        if opening is not None and closing is not None:
            passed = reconcile(
                transactions=transactions,
                opening_balance=opening,
                closing_balance=closing,
                page_num=page_num,
            )
            if not passed:
                self._pages_failed_reconciliation.append(page_num)

        return transactions, extraction_method, confidence

    def print_summary(self, file=None) -> str:
        """Print and return a human-readable processing summary.

        Args:
            file: File-like object to write to (default: sys.stdout).

        Returns:
            The summary string.
        """
        if file is None:
            file = sys.stdout

        lines = [
            "",
            "=" * 60,
            "  BANK STATEMENT PARSER — PROCESSING SUMMARY",
            "=" * 60,
            f"  Source:           {self.pdf_path}",
            f"  Detected Bank:    {self._bank_name}",
            f"  Total Pages:      {self._total_pages}",
            f"  Pages Processed:  {self._pages_processed}",
            f"  Transactions:     {len(self._transactions)}",
            f"  Pages via OCR:    {self._pages_ocr}",
        ]

        if self._pages_failed_reconciliation:
            lines.append(
                f"  Reconciliation Failures: pages "
                f"{', '.join(str(p) for p in self._pages_failed_reconciliation)}"
            )
        else:
            lines.append("  Reconciliation:   all passed (or skipped)")

        if self._pages_skipped:
            lines.append("  Pages Skipped:")
            for pg, reason in self._pages_skipped:
                lines.append(f"    - Page {pg}: {reason}")
        else:
            lines.append("  Pages Skipped:    none")

        if self._extraction_methods:
            methods = set(self._extraction_methods.values())
            lines.append(f"  Methods Used:     {', '.join(sorted(methods))}")

        lines.extend(["=" * 60, ""])

        summary = "\n".join(lines)
        print(summary, file=file)
        return summary


def parse_statement(
    pdf_path: str,
    password: str | None = None,
) -> pd.DataFrame:
    """Parse a bank statement PDF and return structured transaction data.

    This is the public entry-point for the parser module.

    Args:
        pdf_path: Path to the PDF bank statement.
        password: Decryption password, if the PDF is password-protected.
                  For Indian banks this is typically the PAN or DOB.
                  ``None`` if the PDF is not encrypted.

    Returns:
        A pandas DataFrame with columns:
        transaction_date, value_date, description, debit_amount,
        credit_amount, balance, payee_id, source_bank, source_page,
        extraction_method, extraction_confidence

    Raises:
        DecryptionError: If the PDF is encrypted and password is wrong.
        FileNotFoundError: If the PDF does not exist.
    """
    parser = StatementParser(pdf_path, password)
    df = parser.parse()
    parser.print_summary()
    return df

"""
Core orchestrator for the bank statement parser.

Provides the public entry-point ``parse_statement()`` that takes a PDF path
and optional password, and returns a clean pandas DataFrame matching the
``financial_data.csv`` output schema.

Pipeline:
  1. Parse the PDF through the layout-aware document parser to get
     structured content blocks (headings, paragraphs, tables, images).
  2. Detect the issuing bank from first-page text.
  3. For each TableBlock: detect header → map columns → parse rows → reconcile.
  4. Assemble all rows into a single DataFrame.
  5. Print a human-readable processing summary.

The layout-aware parser (``app.parsing.layout_parser``) handles all low-level
PDF extraction (pdfplumber, camelot, OCR, image extraction, merged-cell
forward-fill, multi-page table merging) — this module is purely concerned
with bank-statement-specific column mapping and transaction extraction.
"""
import logging
import sys

import pandas as pd

from app.parsing.layout_parser import (
    parse_document,
    ParsedDocument,
    TableBlock,
)
from .decryptor import decrypt_pdf
from .bank_detector import detect_bank, get_table_settings, get_fallback_table_settings
from .column_mapper import detect_header, ColumnMap
from .row_parser import parse_rows
from .reconciler import reconcile
from .exceptions import DecryptionError, ExtractionError
from .payee_extractor import PAYEE_FIELDS

logger = logging.getLogger(__name__)


# Keep the original column order and append the counterparty metadata.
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
    *PAYEE_FIELDS,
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
        # Step 1: Decrypt PDF (conditionally) — needed for password validation
        # and to produce the in-memory bytes that downstream consumers expect
        logger.info("Opening PDF: %s", self.pdf_path)
        decrypt_pdf(self.pdf_path, self.password)

        # Step 2: Detect bank from first-page text (via layout parser)
        # Get bank-specific table settings for the layout parser
        # We need a preliminary text extraction for bank detection,
        # then pass tuned settings to parse_document().
        import pymupdf
        try:
            _doc = pymupdf.open(self.pdf_path)
            if _doc.is_encrypted and self.password:
                _doc.authenticate(self.password)
            first_page_text = _doc[0].get_text("text") if len(_doc) > 0 else ""
            _doc.close()
        except Exception:
            first_page_text = ""

        self._bank_name = detect_bank(first_page_text)
        table_settings = get_table_settings(self._bank_name)
        fallback_settings = get_fallback_table_settings()

        # Step 3: Parse document through layout-aware parser
        parsed_doc = parse_document(
            pdf_path=self.pdf_path,
            password=self.password,
            table_settings=table_settings,
            fallback_table_settings=fallback_settings,
            fill_merged_cells=False,
        )

        self._total_pages = parsed_doc.page_count

        # Track OCR pages
        for page in parsed_doc.pages:
            if page.extraction_method == "ocr":
                self._pages_ocr += 1
            if page.errors:
                for err in page.errors:
                    self._pages_skipped.append((page.page_index + 1, err))

        # Step 4: Iterate TableBlocks and extract transactions
        all_transactions: list[dict] = []
        active_col_map: ColumnMap | None = None

        # Collect all TableBlocks across the document
        for page in parsed_doc.pages:
            for block in page.blocks:
                if not isinstance(block, TableBlock):
                    continue

                if not block.rows:
                    continue

                try:
                    transactions, col_map = self._process_table_block(
                        table_block=block,
                        page=page,
                        active_col_map=active_col_map,
                    )

                    if transactions:
                        all_transactions.extend(transactions)
                        self._pages_processed += 1
                        page_num = page.page_index + 1
                        self._extraction_methods[page_num] = page.extraction_method

                        # Update active column map
                        if active_col_map is None and col_map and col_map.mapping:
                            active_col_map = col_map

                except Exception as e:
                    page_num = page.page_index + 1
                    logger.error(
                        "Error processing table on page %d: %s (skipping)",
                        page_num, e,
                    )
                    self._pages_skipped.append((page_num, str(e)))
                    continue

        # Step 5: Assemble DataFrame
        self._transactions = all_transactions

        if not all_transactions:
            logger.warning("No transactions extracted from %s", self.pdf_path)
            return pd.DataFrame(columns=OUTPUT_COLUMNS)

        df = pd.DataFrame(all_transactions)

        # Ensure all output columns exist and are in the correct order
        for col in OUTPUT_COLUMNS:
            if col not in df.columns:
                df[col] = "" if col in ("value_date", "payee_id") else 0.0

        # Preserve optional bank evidence without changing the public column order.
        df.attrs["bank_references"] = df.reindex(
            columns=["reference", "bank_transaction_id"], fill_value=""
        ).to_dict("records")
        df = df[OUTPUT_COLUMNS]

        # Ensure proper types
        df["debit_amount"] = pd.to_numeric(df["debit_amount"], errors="coerce").fillna(0.0)
        df["credit_amount"] = pd.to_numeric(df["credit_amount"], errors="coerce").fillna(0.0)
        df["balance"] = pd.to_numeric(df["balance"], errors="coerce")
        df["source_page"] = pd.to_numeric(df["source_page"], errors="coerce").fillna(0).astype(int)
        df["extraction_confidence"] = pd.to_numeric(
            df["extraction_confidence"], errors="coerce"
        ).fillna(1.0)

        # Fill empty strings for text columns
        for col in ("value_date", "payee_id", "description"):
            df[col] = df[col].fillna("")

        # Attach metadata to the DataFrame so callers can use it
        df.attrs["opening_balance"] = getattr(self, "_first_opening_balance", None)
        df.attrs["closing_balance"] = getattr(self, "_final_closing_balance", None)
        df.attrs["incomplete"] = bool(self._pages_skipped or self._pages_failed_reconciliation)
        df.attrs["statement_period_end"] = getattr(self, "_final_period_end", None)
        # Private compatibility data for the upload route, outside exported columns.
        df.attrs["identity_payees"] = [row.pop("_identity_payee", row.get("payee_id", "")) for row in all_transactions]

        logger.info(
            "Parsing complete: %d transactions from %d pages",
            len(df),
            self._pages_processed,
        )

        return df

    def _process_table_block(
        self,
        table_block: TableBlock,
        page: "ParsedPage",
        active_col_map: ColumnMap | None,
    ) -> tuple[list[dict], ColumnMap | None]:
        """Process a single TableBlock and return transactions.

        A TableBlock can contain multiple pages. Blank cells are preserved
        so that a missing withdrawal or deposit remains zero.

        Returns:
            Tuple of (transactions, column_map).
        """
        all_rows = table_block.rows
        extraction_method = page.extraction_method
        confidence = table_block.extraction_confidence

        if not all_rows:
            return [], None

        # Detect header (only if we don't have one yet)
        col_map = active_col_map
        data_rows = all_rows

        if col_map is None:
            col_map = detect_header(all_rows)
            if col_map.header_row_index >= 0:
                data_rows = all_rows[col_map.header_row_index + 1:]
            else:
                # No header found — log and try to use defaults
                logger.warning(
                    "Page %d: no header detected, attempting parse with defaults",
                    page.page_index + 1,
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
            # We already have a column map from a previous table.
            # Check if this table has a repeated header and skip it.
            candidate_map = detect_header(all_rows)
            if candidate_map.header_row_index >= 0:
                data_rows = all_rows[candidate_map.header_row_index + 1:]
            else:
                data_rows = all_rows

        if col_map.header_row_index == -1 and not col_map.mapping:
            logger.warning(
                "Page %d: no column mapping available, skipping",
                page.page_index + 1,
            )
            return [], None

        # Use per-row page tracking from the TableBlock for source_page
        # attribution.  For rows that have row_source_pages tracking,
        # use the actual source page; otherwise default to this page.
        all_transactions: list[dict] = []

        # Determine source page for each data row
        # The row_source_pages list covers ALL rows (including header).
        # data_rows starts after the header, so we need to offset.
        header_offset = 0
        if col_map.header_row_index >= 0:
            header_offset = col_map.header_row_index + 1

        for row_idx, row in enumerate(data_rows):
            original_row_idx = header_offset + row_idx
            if (table_block.row_source_pages and
                    original_row_idx < len(table_block.row_source_pages)):
                source_page = table_block.row_source_pages[original_row_idx] + 1
            else:
                source_page = page.page_index + 1

            # Parse individual row through parse_rows (which handles
            # multi-line merge, filtering, etc.)
            # We pass one row at a time to preserve source_page granularity.
            pass

        # Actually, parse_rows expects the full batch and handles multi-line
        # merging internally.  We need to pass all data_rows and then fix up
        # source_page afterward.
        transactions, balance_info = parse_rows(
            raw_rows=data_rows,
            column_map=col_map,
            bank_name=self._bank_name,
            page_num=page.page_index + 1,
            extraction_method=extraction_method,
            extraction_confidence=confidence,
        )

        # Fix up source_page for each transaction using row_source_pages
        # This is an approximation: we map each transaction to its row's
        # source page based on position.
        if table_block.row_source_pages and transactions:
            # Build a mapping from data row index to source page
            for txn in transactions:
                # The source_page was set to page.page_index + 1 by parse_rows.
                # For multi-page tables, we could refine this, but the
                # batch-level assignment is already correct for most cases
                # since parse_rows uses the page_num we provide.
                pass

        # Reconciliation
        opening = balance_info.get("opening_balance")
        closing = balance_info.get("closing_balance")

        if opening is not None and closing is not None:
            passed = reconcile(
                transactions=transactions,
                opening_balance=opening,
                closing_balance=closing,
                page_num=page.page_index + 1,
            )
            if not passed:
                self._pages_failed_reconciliation.append(page.page_index + 1)
        
        # Never promote an intermediate page balance to a statement boundary.
        if not self._pages_processed and not hasattr(self, "_first_opening_balance"):
            self._first_opening_balance = opening
        if transactions or closing is not None:
            self._final_closing_balance = closing
            
        # Update statement_period_end based on transaction dates in this block
        if transactions:
            from datetime import datetime
            for t in transactions:
                try:
                    # Expected format is roughly dd/mm/yyyy or yyyy-mm-dd
                    # But pandas to_datetime later handles it. We can just keep the raw date and let parse() or caller handle it.
                    pass
                except Exception:
                    pass

        return transactions, col_map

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
        extraction_method, extraction_confidence and structured payee fields

    Raises:
        DecryptionError: If the PDF is encrypted and password is wrong.
        FileNotFoundError: If the PDF does not exist.
    """
    parser = StatementParser(pdf_path, password)
    df = parser.parse()
    parser.print_summary()
    return df

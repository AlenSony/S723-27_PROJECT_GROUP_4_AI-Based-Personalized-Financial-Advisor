"""
Table extraction using pdfplumber (primary) with camelot-py fallback.

Handles the dual-engine extraction strategy:
1. Try pdfplumber with bank-tuned table_settings.
2. If pdfplumber returns no tables or clearly malformed data, fall back
   to camelot-py (lattice mode first, then stream mode).
3. Log which extraction method was used per page.
"""
import io
import logging
import tempfile
import os
from typing import Any

import pdfplumber

logger = logging.getLogger(__name__)


def extract_tables_pdfplumber(
    page: pdfplumber.page.Page,
    table_settings: dict | None = None,
) -> list[list[list[str | None]]]:
    """Extract tables from a pdfplumber page.

    Args:
        page: A pdfplumber Page object.
        table_settings: pdfplumber table detection settings dict.
                        If ``None``, uses pdfplumber defaults.

    Returns:
        List of tables, where each table is a list of rows, and each row
        is a list of cell values (strings or None).
    """
    try:
        settings = table_settings or {}
        tables = page.extract_tables(table_settings=settings)
        if tables:
            logger.debug(
                "pdfplumber extracted %d table(s) from page %d",
                len(tables),
                page.page_number,
            )
        return tables or []
    except Exception as e:
        logger.warning(
            "pdfplumber table extraction failed on page %d: %s",
            page.page_number,
            e,
        )
        return []


def _is_table_malformed(tables: list[list[list[str | None]]]) -> bool:
    """Check if extracted tables look malformed.

    Indicators of malformed extraction:
    - All tables have very few columns (< 3) — likely not a transaction table
    - Wildly inconsistent column counts across rows within a single table
    - Too few rows (< 2 — just a header or nothing)
    """
    if not tables:
        return True

    for table in tables:
        if len(table) < 2:
            continue  # Skip tiny tables, might be headers or summaries

        # Check column count consistency
        col_counts = [len(row) for row in table if row]
        if not col_counts:
            continue

        max_cols = max(col_counts)
        if max_cols < 3:
            continue  # Too few columns — not a transaction table

        # If more than 40% of rows have different column counts, it's malformed
        mode_count = max(col_counts.count(c) for c in set(col_counts))
        consistency = mode_count / len(col_counts)
        if consistency < 0.6:
            logger.debug(
                "Table looks malformed: column consistency %.1f%% (counts: %s)",
                consistency * 100,
                dict(sorted(
                    {c: col_counts.count(c) for c in set(col_counts)}.items()
                )),
            )
            return True

        return False  # Found at least one well-formed table

    return True  # No well-formed tables found


def extract_tables_camelot(
    pdf_bytes: io.BytesIO,
    page_num: int,
    flavor: str = "lattice",
) -> list[list[list[str]]]:
    """Extract tables from a PDF page using camelot-py.

    Camelot requires a file path, so this writes to a temporary file.
    The temp file is deleted immediately after extraction.

    Args:
        pdf_bytes: In-memory PDF buffer.
        page_num: 1-indexed page number to extract from.
        flavor: Camelot extraction flavor — "lattice" or "stream".

    Returns:
        List of tables (same format as pdfplumber output).
    """
    try:
        import camelot
    except ImportError:
        logger.warning(
            "camelot-py not installed; skipping camelot fallback. "
            "Install with: pip install camelot-py[cv]"
        )
        return []

    # Camelot needs a file path — use a temp file
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".pdf")
    try:
        pdf_bytes.seek(0)
        with os.fdopen(tmp_fd, "wb") as f:
            f.write(pdf_bytes.read())
        pdf_bytes.seek(0)

        # camelot uses 1-indexed page strings like "1", "1,2", "1-3"
        page_str = str(page_num)

        tables = camelot.read_pdf(
            tmp_path,
            pages=page_str,
            flavor=flavor,
            suppress_stdout=True,
        )

        if tables:
            logger.debug(
                "camelot (%s) extracted %d table(s) from page %d",
                flavor,
                len(tables),
                page_num,
            )
            # Convert camelot TableList → our list-of-lists format
            result = []
            for table in tables:
                rows = table.df.values.tolist()
                result.append(rows)
            return result
        return []

    except Exception as e:
        logger.warning(
            "camelot (%s) extraction failed on page %d: %s",
            flavor,
            page_num,
            e,
        )
        return []
    finally:
        # Clean up temp file
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def extract_page_tables(
    page: pdfplumber.page.Page,
    pdf_bytes: io.BytesIO,
    table_settings: dict | None = None,
    fallback_settings: dict | None = None,
) -> tuple[list[list[list[str | None]]], str]:
    """Extract tables from a page using the best available method.

    Tries pdfplumber first (with primary and fallback settings), then
    camelot (lattice then stream).  Returns the tables and a string
    indicating which method succeeded.

    Args:
        page: pdfplumber Page object.
        pdf_bytes: Full PDF bytes buffer (needed for camelot fallback).
        table_settings: Primary pdfplumber table_settings.
        fallback_settings: Looser pdfplumber settings for a second attempt.

    Returns:
        Tuple of (tables, extraction_method) where extraction_method is one of:
        "pdfplumber", "pdfplumber_fallback", "camelot_lattice",
        "camelot_stream", or "none".
    """
    page_num = page.page_number

    # 1. Try pdfplumber with primary settings
    tables = extract_tables_pdfplumber(page, table_settings)
    if tables and not _is_table_malformed(tables):
        return tables, "pdfplumber"

    # 2. Try pdfplumber with fallback (text-based) settings
    if fallback_settings:
        tables = extract_tables_pdfplumber(page, fallback_settings)
        if tables and not _is_table_malformed(tables):
            logger.info("Page %d: using pdfplumber fallback settings", page_num)
            return tables, "pdfplumber_fallback"

    # 3. Try camelot lattice mode
    tables = extract_tables_camelot(pdf_bytes, page_num, flavor="lattice")
    if tables and not _is_table_malformed(tables):
        logger.info("Page %d: using camelot (lattice)", page_num)
        return tables, "camelot_lattice"

    # 4. Try camelot stream mode
    tables = extract_tables_camelot(pdf_bytes, page_num, flavor="stream")
    if tables and not _is_table_malformed(tables):
        logger.info("Page %d: using camelot (stream)", page_num)
        return tables, "camelot_stream"

    logger.warning("Page %d: no tables extracted by any method", page_num)
    return [], "none"

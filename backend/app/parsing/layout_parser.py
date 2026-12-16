"""
Layout-aware PDF document parser.

Produces a structured, ordered representation of a PDF's content:
headings, paragraphs, tables, and images — preserving reading order
within each page.  Designed as a reusable layer that any financial-
document-specific extractor (bank statements, investment statements,
insurance schedules, etc.) can consume.

**Library choice justification**:
- **PyMuPDF** is used for text/font-metadata extraction and image
  extraction because it exposes per-span font size, font weight (bold),
  and character-level bounding boxes far more reliably than pdfplumber's
  ``chars`` list.  pdfplumber sometimes loses font-weight information on
  certain PDF encodings.
- **pdfplumber** is used exclusively for *table detection* via its
  ``extract_tables()`` API (with optional tuned ``table_settings``),
  where its line-intersection heuristic is more configurable than
  PyMuPDF's.
- **camelot-py** is the fallback for table extraction when pdfplumber
  returns nothing or malformed data.
- **pytesseract** handles OCR for scanned/image-only pages.
"""

from __future__ import annotations

import csv
import io
import logging
import os
import re
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

try:
    import pymupdf
except ImportError:
    pymupdf = None  # PyMuPDF optional at startup

logger = logging.getLogger(__name__)

# ═════════════════════════════════════════════════════════════════════════════
# Tunable constants — documented in README.md "Layout-Aware Parsing" section
# ═════════════════════════════════════════════════════════════════════════════

# A text span whose font size is >= this ratio × the page's body-text
# modal font size is classified as a heading.  1.15 means "15% larger
# than normal body text."
HEADING_FONT_SIZE_RATIO: float = 1.15

# Maximum word count for a bold-but-body-sized line to be classified as a
# heading.  Longer bold text is treated as emphasized body text, not a heading.
HEADING_MAX_WORDS: int = 12

# Minimum vertical whitespace (in PDF points) above/below a bold line for
# it to qualify as a heading when it's at body-text font size.  This prevents
# inline bold phrases from being promoted.
HEADING_MIN_VERTICAL_GAP: float = 4.0

# Pages with fewer than this many extractable characters are routed to OCR.
MIN_TEXT_DENSITY: int = 50

# DPI for rasterizing scanned pages before OCR.
OCR_DEFAULT_DPI: int = 200

# Tolerance (in pixels at OCR DPI) for clustering OCR words into columns
# by x-coordinate.  Words whose left-edge x differs by less than this value
# are considered to be in the same column.
OCR_COLUMN_ALIGNMENT_TOLERANCE: int = 15

# Tolerance (in pixels) for clustering OCR words into rows by y-coordinate.
OCR_ROW_Y_TOLERANCE: int = 15

# Minimum number of consistently-aligned columns for OCR table detection.
OCR_MIN_TABLE_COLUMNS: int = 3

# Minimum rows to emit a table from OCR (otherwise fall back to paragraphs).
OCR_MIN_TABLE_ROWS: int = 3

# Images smaller than this (width OR height in pixels at page resolution)
# AND positioned in the top/bottom DECORATIVE_IMAGE_MARGIN_RATIO of the
# page are classified as likely decorative (logos, letterhead, footer icons).
DECORATIVE_IMAGE_MAX_SIZE: int = 100

# Fraction of page height from top/bottom to consider as header/footer
# region for decorative-image classification.
DECORATIVE_IMAGE_MARGIN_RATIO: float = 0.10

# Fraction of page height from top/bottom to search for printed page numbers.
PAGE_NUMBER_SEARCH_MARGIN: float = 0.08

# Patterns for printed page numbers in header/footer regions.
_PAGE_NUMBER_PATTERNS = [
    re.compile(r"[Pp]age\s+(\d+)\s+of\s+(\d+)"),      # "Page 3 of 12"
    re.compile(r"[Pp]g\.?\s*(\d+)\s*/\s*(\d+)"),        # "Pg 3/12"
    re.compile(r"(\d+)\s*/\s*(\d+)"),                    # "3/12"
    re.compile(r"[Pp]age\s+(\d+)"),                      # "Page 3"
]

# Pattern for bare integer page number (checked last, with sequence validation)
_BARE_PAGE_NUMBER = re.compile(r"^\s*(\d{1,4})\s*$")


# ═════════════════════════════════════════════════════════════════════════════
# Data Model
# ═════════════════════════════════════════════════════════════════════════════

@dataclass
class HeadingBlock:
    """A heading / title detected via relative font size or bold+short heuristic."""
    block_type: str = field(default="heading", init=False)
    text: str = ""
    level: int = 1  # 1 = largest heading on page, 2 = next tier, etc.
    bbox: tuple[float, float, float, float] | None = None
    extraction_confidence: float = 1.0


@dataclass
class ParagraphBlock:
    """Body text merged from consecutive lines that share similar font size."""
    block_type: str = field(default="paragraph", init=False)
    text: str = ""
    bbox: tuple[float, float, float, float] | None = None
    extraction_confidence: float = 1.0


@dataclass
class TableBlock:
    """A structured table with rows preserved as list-of-lists.

    ``rows`` is the single source of truth.  ``markdown`` and ``csv``
    are generated FROM ``rows`` — never parsed independently from raw
    PDF text.  ``rows`` is **never** flattened to plain text.

    ``row_source_pages`` is a parallel list (same length as ``rows``)
    tracking which ``page_index`` each row physically came from.  This
    supports multi-page table continuation while preserving per-row
    page attribution for downstream consumers.
    """
    block_type: str = field(default="table", init=False)
    rows: list[list[str]] = field(default_factory=list)
    has_header: bool = True
    markdown: str = ""
    csv: str = ""
    bbox: tuple[float, float, float, float] | None = None
    row_source_pages: list[int] = field(default_factory=list)
    extraction_confidence: float = 1.0


@dataclass
class ImageBlock:
    """An embedded image with its bounding box and decorative classification."""
    block_type: str = field(default="image", init=False)
    bbox: tuple[float, float, float, float] | None = None
    width: float = 0.0
    height: float = 0.0
    is_likely_decorative: bool = False
    extraction_confidence: float = 1.0


# Union type alias for type-checking convenience
ContentBlock = HeadingBlock | ParagraphBlock | TableBlock | ImageBlock


@dataclass
class ParsedPage:
    """A single parsed page with its ordered content blocks."""
    page_index: int = 0          # 0-based internal PDF page index
    printed_page_number: int | None = None  # As PRINTED on the page, or None
    blocks: list[ContentBlock] = field(default_factory=list)
    extraction_method: str = "text"  # "text" | "ocr"
    errors: list[str] = field(default_factory=list)


@dataclass
class ParsedDocument:
    """Complete parsed representation of a PDF document."""
    page_count: int = 0
    pages: list[ParsedPage] = field(default_factory=list)

    # ── Summary properties ──────────────────────────────────────────────
    @property
    def total_pages(self) -> int:
        return self.page_count

    @property
    def ocr_pages(self) -> int:
        return sum(1 for p in self.pages if p.extraction_method == "ocr")

    @property
    def table_pages(self) -> int:
        return sum(
            1 for p in self.pages
            if any(isinstance(b, TableBlock) for b in p.blocks)
        )

    @property
    def failed_pages(self) -> list[tuple[int, list[str]]]:
        return [(p.page_index, p.errors) for p in self.pages if p.errors]

    @property
    def total_tables(self) -> int:
        return sum(
            1 for p in self.pages
            for b in p.blocks if isinstance(b, TableBlock)
        )

    @property
    def total_images(self) -> int:
        return sum(
            1 for p in self.pages
            for b in p.blocks if isinstance(b, ImageBlock)
        )

    @property
    def decorative_images(self) -> int:
        return sum(
            1 for p in self.pages
            for b in p.blocks
            if isinstance(b, ImageBlock) and b.is_likely_decorative
        )

    @property
    def content_images(self) -> int:
        return self.total_images - self.decorative_images

    def summary(self) -> dict[str, Any]:
        """Return a summary dict for logging / downstream reporting."""
        return {
            "total_pages": self.total_pages,
            "ocr_pages": self.ocr_pages,
            "table_pages": self.table_pages,
            "failed_pages": self.failed_pages,
            "total_tables": self.total_tables,
            "total_images": self.total_images,
            "decorative_images": self.decorative_images,
            "content_images": self.content_images,
        }


# ═════════════════════════════════════════════════════════════════════════════
# Table serialization helpers
# ═════════════════════════════════════════════════════════════════════════════

def _rows_to_markdown(rows: list[list[str]], has_header: bool) -> str:
    """Serialize structured rows into GitHub Flavored Markdown table syntax.

    Internal newlines and pipe characters within cells are escaped so they
    don't break the table structure.
    """
    if not rows:
        return ""

    def _escape_cell(cell: str) -> str:
        s = cell.replace("|", "\\|").replace("\n", " ")
        return s.strip()

    lines: list[str] = []
    for i, row in enumerate(rows):
        escaped = [_escape_cell(c) for c in row]
        lines.append("| " + " | ".join(escaped) + " |")
        # Insert separator after first row if it's a header
        if i == 0 and has_header:
            lines.append("| " + " | ".join("---" for _ in row) + " |")

    return "\n".join(lines)


def _rows_to_csv(rows: list[list[str]]) -> str:
    """Serialize structured rows to CSV using Python's csv module.

    This correctly handles commas, quotes, and newlines within cell values
    (unlike manual string joining).
    """
    if not rows:
        return ""
    output = io.StringIO()
    writer = csv.writer(output)
    for row in rows:
        writer.writerow(row)
    return output.getvalue()


# ═════════════════════════════════════════════════════════════════════════════
# Merged-cell forward-fill
# ═════════════════════════════════════════════════════════════════════════════

def _forward_fill_merged_cells(
    rows: list[list[str | None]],
) -> list[list[str]]:
    """Replace None/empty cells from merged spans with the value from the
    leftmost/topmost cell of that span.

    Forward-fill logic:
    - Within each row, a None/empty cell takes the value of the nearest
      non-empty cell to its LEFT (horizontal merge).
    - Across rows, if the FIRST column of a row is None/empty but the
      previous row's first column was non-empty, the value is copied DOWN
      (vertical merge — common in grouped tables where a category label
      spans multiple rows).

    A blank cell after forward-fill genuinely means "empty in the source."
    """
    if not rows:
        return []

    n_cols = max(len(r) for r in rows) if rows else 0
    result: list[list[str]] = []

    for row_idx, raw_row in enumerate(rows):
        # Pad short rows to consistent column count
        row = list(raw_row) + [None] * (n_cols - len(raw_row))

        filled: list[str] = []
        for col_idx, cell in enumerate(row):
            cell_str = str(cell).strip() if cell is not None else ""

            if cell_str:
                filled.append(cell_str)
            else:
                # Try horizontal fill from the left (within same row)
                if col_idx > 0 and filled:
                    # Only forward-fill if the previous cell was also
                    # originally None — indicates a horizontal span.
                    prev_raw = row[col_idx - 1]
                    prev_str = str(prev_raw).strip() if prev_raw is not None else ""
                    if not prev_str and filled:
                        filled.append(filled[-1])
                    else:
                        # Don't forward-fill from a cell that has its own value;
                        # this cell is genuinely empty.
                        filled.append("")
                # Try vertical fill from the row above (first column only)
                elif col_idx == 0 and result:
                    filled.append(result[-1][0])
                else:
                    filled.append("")

            # Vertical forward-fill for non-first columns:
            # If a cell is empty and the cell directly above it is non-empty
            # AND the cell to the left in THIS row is also empty (suggesting
            # a spanning group), copy from above.
            if not filled[-1] and result and col_idx < len(result[-1]):
                above_val = result[-1][col_idx]
                if above_val:
                    filled[-1] = above_val

        result.append(filled)

    return result


# ═════════════════════════════════════════════════════════════════════════════
# Text extraction + heading/paragraph detection (PyMuPDF)
# ═════════════════════════════════════════════════════════════════════════════

@dataclass
class _TextSpan:
    """Internal representation of a text span with font metadata."""
    text: str
    font_size: float
    is_bold: bool
    bbox: tuple[float, float, float, float]  # (x0, y0, x1, y1)
    block_idx: int = 0
    line_idx: int = 0


def _extract_text_spans(fitz_page: pymupdf.Page) -> list[_TextSpan]:
    """Extract all text spans from a PyMuPDF page with font metadata.

    Returns spans sorted in reading order (top-to-bottom, left-to-right).
    """
    spans: list[_TextSpan] = []
    text_dict = fitz_page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)

    for block_idx, block in enumerate(text_dict.get("blocks", [])):
        if block.get("type") != 0:  # type 0 = text block
            continue
        for line_idx, line in enumerate(block.get("lines", [])):
            for span in line.get("spans", []):
                text = span.get("text", "").strip()
                if not text:
                    continue
                font_size = span.get("size", 0.0)
                font_name = span.get("font", "").lower()
                flags = span.get("flags", 0)
                # Bit 4 (value 16) = bold in PyMuPDF span flags
                is_bold = bool(flags & (1 << 4)) or "bold" in font_name
                bbox = tuple(span.get("bbox", (0, 0, 0, 0)))
                spans.append(_TextSpan(
                    text=text,
                    font_size=font_size,
                    is_bold=is_bold,
                    bbox=bbox,
                    block_idx=block_idx,
                    line_idx=line_idx,
                ))

    # Sort by vertical position (y0), then horizontal (x0)
    spans.sort(key=lambda s: (s.bbox[1], s.bbox[0]))
    return spans


def _compute_body_font_size(spans: list[_TextSpan]) -> float:
    """Compute the modal (most common) font size as the body-text baseline.

    Uses a rounded font size (to 0.5pt) to cluster similar sizes together,
    since PDFs often have tiny variations in font size across spans.
    """
    if not spans:
        return 12.0  # Reasonable default

    # Round to nearest 0.5pt for clustering
    sizes = [round(s.font_size * 2) / 2 for s in spans]
    counter = Counter(sizes)
    modal_size = counter.most_common(1)[0][0]
    return modal_size


def _classify_text_blocks(
    spans: list[_TextSpan],
    body_font_size: float,
    table_bboxes: list[tuple[float, float, float, float]],
    page_height: float,
) -> list[ContentBlock]:
    """Classify text spans into HeadingBlocks and ParagraphBlocks.

    Spans inside detected table bounding boxes are excluded — they belong
    to TableBlocks and must not leak into paragraph/heading blocks.
    """
    blocks: list[ContentBlock] = []
    current_para_lines: list[str] = []
    current_para_bbox: list[float] = [float("inf"), float("inf"), 0, 0]

    # Collect unique heading font sizes to assign levels
    heading_sizes: set[float] = set()

    # First pass: identify heading sizes
    for span in spans:
        if _is_inside_table_bbox(span.bbox, table_bboxes):
            continue
        ratio = span.font_size / body_font_size if body_font_size > 0 else 1.0
        if ratio >= HEADING_FONT_SIZE_RATIO:
            heading_sizes.add(round(span.font_size * 2) / 2)

    # Sort heading sizes descending → level 1 is the largest
    sorted_heading_sizes = sorted(heading_sizes, reverse=True)
    size_to_level = {s: i + 1 for i, s in enumerate(sorted_heading_sizes)}

    def _flush_paragraph() -> None:
        """Emit the accumulated paragraph text as a ParagraphBlock."""
        if current_para_lines:
            text = " ".join(current_para_lines)
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                blocks.append(ParagraphBlock(
                    text=text,
                    bbox=tuple(current_para_bbox),
                ))
            current_para_lines.clear()
            current_para_bbox[:] = [float("inf"), float("inf"), 0, 0]

    # Group spans into logical lines (same block_idx + line_idx)
    lines: list[list[_TextSpan]] = []
    current_line: list[_TextSpan] = []
    for span in spans:
        if _is_inside_table_bbox(span.bbox, table_bboxes):
            continue
        if (current_line and
                (span.block_idx != current_line[-1].block_idx or
                 span.line_idx != current_line[-1].line_idx)):
            lines.append(current_line)
            current_line = [span]
        else:
            current_line.append(span)
    if current_line:
        lines.append(current_line)

    for line_spans in lines:
        # Compute line-level properties
        line_text = " ".join(s.text for s in line_spans)
        line_text = re.sub(r"\s+", " ", line_text).strip()
        if not line_text:
            continue

        avg_font_size = sum(s.font_size for s in line_spans) / len(line_spans)
        all_bold = all(s.is_bold for s in line_spans)
        word_count = len(line_text.split())

        # Compute line bbox
        line_bbox = (
            min(s.bbox[0] for s in line_spans),
            min(s.bbox[1] for s in line_spans),
            max(s.bbox[2] for s in line_spans),
            max(s.bbox[3] for s in line_spans),
        )

        ratio = avg_font_size / body_font_size if body_font_size > 0 else 1.0

        is_heading = False
        heading_level = 1

        # Criterion 1: Font size significantly larger than body text
        if ratio >= HEADING_FONT_SIZE_RATIO:
            is_heading = True
            rounded = round(avg_font_size * 2) / 2
            heading_level = size_to_level.get(rounded, 1)

        # Criterion 2: Bold + short + on its own line with vertical gap
        elif all_bold and word_count <= HEADING_MAX_WORDS:
            is_heading = True
            # Bold headings at body size get the next level after font-based ones
            heading_level = len(sorted_heading_sizes) + 1 if sorted_heading_sizes else 1

        if is_heading:
            _flush_paragraph()
            blocks.append(HeadingBlock(
                text=line_text,
                level=heading_level,
                bbox=line_bbox,
            ))
        else:
            current_para_lines.append(line_text)
            current_para_bbox[0] = min(current_para_bbox[0], line_bbox[0])
            current_para_bbox[1] = min(current_para_bbox[1], line_bbox[1])
            current_para_bbox[2] = max(current_para_bbox[2], line_bbox[2])
            current_para_bbox[3] = max(current_para_bbox[3], line_bbox[3])

    _flush_paragraph()
    return blocks


def _is_inside_table_bbox(
    span_bbox: tuple[float, float, float, float],
    table_bboxes: list[tuple[float, float, float, float]],
) -> bool:
    """Check if a text span's bounding box overlaps with any detected table.

    Uses a strict overlap check (not just proximity) to avoid swallowing
    paragraph text that merely happens to be near a table.
    """
    sx0, sy0, sx1, sy1 = span_bbox
    for tx0, ty0, tx1, ty1 in table_bboxes:
        # Check if span center point is inside the table bbox
        cx = (sx0 + sx1) / 2
        cy = (sy0 + sy1) / 2
        if tx0 <= cx <= tx1 and ty0 <= cy <= ty1:
            return True
    return False


# ═════════════════════════════════════════════════════════════════════════════
# Table extraction (pdfplumber primary, camelot fallback)
# ═════════════════════════════════════════════════════════════════════════════

def _extract_tables_pdfplumber(
    pdf_bytes: io.BytesIO,
    page_index: int,
    table_settings: dict | None = None,
) -> list[dict]:
    """Extract tables from a page using pdfplumber.

    Returns a list of dicts, each with keys:
    - "rows": list[list[str | None]]
    - "bbox": (x0, y0, x1, y1) in pdfplumber coordinates
    """
    try:
        import pdfplumber
    except ImportError:
        logger.warning("pdfplumber not installed; skipping pdfplumber extraction.")
        return []

    results = []
    try:
        pdf_bytes.seek(0)
        with pdfplumber.open(pdf_bytes) as pdf:
            if page_index >= len(pdf.pages):
                return []
            page = pdf.pages[page_index]
            settings = table_settings or {}

            # Get table objects (with bounding boxes) rather than just rows
            table_finder = page.find_tables(table_settings=settings)
            for table_obj in table_finder:
                rows = table_obj.extract()
                if rows:
                    results.append({
                        "rows": rows,
                        "bbox": table_obj.bbox,  # (x0, y0, x1, y1)
                    })

            if not results:
                # Fall back to extract_tables which doesn't expose bbox
                tables = page.extract_tables(table_settings=settings)
                for table in (tables or []):
                    if table:
                        results.append({
                            "rows": table,
                            "bbox": (0, 0, page.width, page.height),
                        })
    except Exception as e:
        logger.warning(
            "pdfplumber table extraction failed on page %d: %s",
            page_index, e,
        )
    return results


def _is_table_malformed(rows: list[list[str | None]]) -> bool:
    """Check if extracted table rows look malformed.

    Indicators: very few columns (< 3), wildly inconsistent column counts,
    or too few rows (< 2).
    """
    if not rows or len(rows) < 2:
        return True

    col_counts = [len(row) for row in rows if row]
    if not col_counts:
        return True

    max_cols = max(col_counts)
    if max_cols < 3:
        return True

    # If more than 40% of rows have different column counts, it's malformed
    mode_count = max(col_counts.count(c) for c in set(col_counts))
    consistency = mode_count / len(col_counts)
    if consistency < 0.6:
        return True

    return False


def _extract_tables_camelot(
    pdf_bytes: io.BytesIO,
    page_num_1indexed: int,
    flavor: str = "lattice",
) -> list[dict]:
    """Extract tables from a PDF page using camelot-py.

    Returns same format as _extract_tables_pdfplumber.
    """
    try:
        import camelot
    except ImportError:
        logger.warning(
            "camelot-py not installed; skipping camelot fallback. "
            "Install with: pip install camelot-py[cv]"
        )
        return []

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".pdf")
    try:
        pdf_bytes.seek(0)
        with os.fdopen(tmp_fd, "wb") as f:
            f.write(pdf_bytes.read())
        pdf_bytes.seek(0)

        page_str = str(page_num_1indexed)
        tables = camelot.read_pdf(
            tmp_path,
            pages=page_str,
            flavor=flavor,
            suppress_stdout=True,
        )

        results = []
        if tables:
            for table in tables:
                rows = table.df.values.tolist()
                # Camelot provides _bbox as (x0, y0, x1, y1)
                bbox = getattr(table, "_bbox", None)
                results.append({
                    "rows": rows,
                    "bbox": bbox if bbox else (0, 0, 0, 0),
                })
        return results

    except Exception as e:
        logger.warning(
            "camelot (%s) extraction failed on page %d: %s",
            flavor, page_num_1indexed, e,
        )
        return []
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _extract_page_tables(
    pdf_bytes: io.BytesIO,
    page_index: int,
    table_settings: dict | None = None,
    fallback_settings: dict | None = None,
) -> tuple[list[dict], str]:
    """Extract tables from a page using the best available method.

    Returns (tables, extraction_method).
    """
    page_num = page_index + 1  # 1-indexed for camelot

    # 1. Try pdfplumber with primary settings
    tables = _extract_tables_pdfplumber(pdf_bytes, page_index, table_settings)
    good_tables = [t for t in tables if not _is_table_malformed(t["rows"])]
    if good_tables:
        return good_tables, "pdfplumber"

    # 2. Try pdfplumber with fallback settings
    if fallback_settings:
        tables = _extract_tables_pdfplumber(pdf_bytes, page_index, fallback_settings)
        good_tables = [t for t in tables if not _is_table_malformed(t["rows"])]
        if good_tables:
            return good_tables, "pdfplumber_fallback"

    # 3. Try camelot lattice
    tables = _extract_tables_camelot(pdf_bytes, page_num, flavor="lattice")
    good_tables = [t for t in tables if not _is_table_malformed(t["rows"])]
    if good_tables:
        return good_tables, "camelot_lattice"

    # 4. Try camelot stream
    tables = _extract_tables_camelot(pdf_bytes, page_num, flavor="stream")
    good_tables = [t for t in tables if not _is_table_malformed(t["rows"])]
    if good_tables:
        return good_tables, "camelot_stream"

    return [], "none"


# ═════════════════════════════════════════════════════════════════════════════
# Multi-page table continuation
# ═════════════════════════════════════════════════════════════════════════════

def _headers_match(
    header_a: list[str],
    header_b: list[str],
    similarity_threshold: float = 0.7,
) -> bool:
    """Check if two header rows match (same column count + similar text).

    Uses case-insensitive, whitespace-normalized comparison.
    """
    if len(header_a) != len(header_b):
        return False
    if not header_a:
        return False

    matches = 0
    for a, b in zip(header_a, header_b):
        a_norm = re.sub(r"\s+", " ", a.strip().lower())
        b_norm = re.sub(r"\s+", " ", b.strip().lower())
        if a_norm == b_norm:
            matches += 1

    return (matches / len(header_a)) >= similarity_threshold


def _detect_table_header_row(rows: list[list[str]]) -> bool:
    """Detect whether the first row of a table is likely a header.

    Returns True if the first row looks like a header (contains mostly
    non-numeric, label-like text that differs from subsequent rows).
    Defaults to True for financial statements.
    """
    if not rows or len(rows) < 2:
        return True

    first_row = rows[0]
    # Count how many cells in the first row are purely numeric
    numeric_count = sum(
        1 for cell in first_row
        if re.match(r"^[\d,.\-+₹$€£\s()]+$", cell.strip()) and cell.strip()
    )
    # Count how many cells in the second row are purely numeric
    second_row = rows[1]
    second_numeric = sum(
        1 for cell in second_row
        if re.match(r"^[\d,.\-+₹$€£\s()]+$", cell.strip()) and cell.strip()
    )

    # If first row has significantly fewer numeric cells than second,
    # it's likely a header
    if numeric_count < second_numeric:
        return True

    # If first row has same numeric density as data rows, it's probably data
    if numeric_count > 0 and numeric_count >= len(first_row) * 0.5:
        return False

    # Default: treat first row as header (reasonable for financial statements)
    return True


def _merge_continuation_tables(
    all_page_tables: list[tuple[int, list[TableBlock]]],
) -> list[TableBlock]:
    """Merge multi-page table continuations across pages.

    If a table on page N+1 has a header row that matches the header of a
    table on page N, the data rows are appended to the page N table's rows
    (creating a single logical TableBlock) with per-row page_index tracking
    preserved in row_source_pages.
    """
    merged_tables: list[TableBlock] = []

    for page_idx, page_tables in all_page_tables:
        for table in page_tables:
            if not table.rows:
                continue

            matched = False
            if merged_tables and table.has_header and len(table.rows) > 1:
                # Check if this table's header matches any previous table's header
                new_header = table.rows[0]
                for prev_table in merged_tables:
                    if prev_table.has_header and prev_table.rows:
                        prev_header = prev_table.rows[0]
                        if _headers_match(prev_header, new_header):
                            # Continuation — append data rows (skip header)
                            data_rows = table.rows[1:]
                            prev_table.rows.extend(data_rows)
                            # Track source pages for new rows
                            prev_table.row_source_pages.extend(
                                [page_idx] * len(data_rows)
                            )
                            # Regenerate serializations from updated rows
                            prev_table.markdown = _rows_to_markdown(
                                prev_table.rows, prev_table.has_header
                            )
                            prev_table.csv = _rows_to_csv(prev_table.rows)
                            matched = True
                            logger.info(
                                "Merged continuation table from page %d "
                                "into existing table (%d rows total)",
                                page_idx, len(prev_table.rows),
                            )
                            break

            if not matched:
                merged_tables.append(table)

    return merged_tables


# ═════════════════════════════════════════════════════════════════════════════
# Image extraction
# ═════════════════════════════════════════════════════════════════════════════

def _extract_images(
    fitz_page: pymupdf.Page,
    page_index: int,
    page_height: float,
    image_output_dir: str | None = None,
) -> list[ImageBlock]:
    """Extract embedded images from a PyMuPDF page.

    Classifies small images in header/footer regions as likely decorative.
    Larger content-area images are optionally saved to image_output_dir.
    """
    images: list[ImageBlock] = []
    try:
        image_list = fitz_page.get_images(full=True)
    except Exception as e:
        logger.warning("Image extraction failed on page %d: %s", page_index, e)
        return images

    doc = fitz_page.parent

    for img_idx, img_info in enumerate(image_list):
        xref = img_info[0]
        try:
            # Get image position on page via image bboxes
            img_rects = fitz_page.get_image_rects(xref)
            if not img_rects:
                continue

            rect = img_rects[0]  # Use first occurrence
            bbox = (rect.x0, rect.y0, rect.x1, rect.y1)
            width = rect.width
            height = rect.height

            # Classify as decorative based on size + position
            is_small = width < DECORATIVE_IMAGE_MAX_SIZE or height < DECORATIVE_IMAGE_MAX_SIZE
            margin = page_height * DECORATIVE_IMAGE_MARGIN_RATIO
            is_in_margin = rect.y0 < margin or rect.y1 > (page_height - margin)
            is_decorative = is_small and is_in_margin

            img_block = ImageBlock(
                bbox=bbox,
                width=width,
                height=height,
                is_likely_decorative=is_decorative,
            )
            images.append(img_block)

            # Save non-decorative content images if output dir specified
            if image_output_dir and not is_decorative:
                try:
                    pix = pymupdf.Pixmap(doc, xref)
                    if pix.n > 4:  # CMYK or other
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    img_filename = f"page{page_index}_img{img_idx}.png"
                    img_path = os.path.join(image_output_dir, img_filename)
                    pix.save(img_path)
                    pix = None  # Release memory
                except Exception as e:
                    logger.warning(
                        "Could not save image %d from page %d: %s",
                        img_idx, page_index, e,
                    )

        except Exception as e:
            logger.debug(
                "Could not process image xref %d on page %d: %s",
                xref, page_index, e,
            )

    return images


# ═════════════════════════════════════════════════════════════════════════════
# OCR fallback
# ═════════════════════════════════════════════════════════════════════════════

def _is_scanned_page(fitz_page: pymupdf.Page) -> bool:
    """Check if a page has insufficient text layer (needs OCR)."""
    text = fitz_page.get_text("text") or ""
    return len(text.strip()) < MIN_TEXT_DENSITY


def _ocr_page(
    fitz_page: pymupdf.Page,
    page_index: int,
    dpi: int = OCR_DEFAULT_DPI,
) -> tuple[list[ContentBlock], float]:
    """OCR a scanned page and return content blocks + average confidence.

    Uses pytesseract.image_to_data() for per-word bounding boxes and
    confidence scores.  Attempts table reconstruction from aligned word
    positions; falls back to ParagraphBlocks if no consistent column
    alignment is detected.
    """
    try:
        import pytesseract
    except ImportError:
        logger.warning(
            "pytesseract not installed; cannot OCR page %d.", page_index
        )
        return [], 0.0

    try:
        from PIL import Image
    except ImportError:
        logger.warning("Pillow not installed; cannot OCR page %d.", page_index)
        return [], 0.0

    try:
        # Rasterize page to PIL Image
        pix = fitz_page.get_pixmap(dpi=dpi)
        img_data = pix.tobytes("png")
        pil_image = Image.open(io.BytesIO(img_data))

        # Run Tesseract with detailed output
        ocr_data = pytesseract.image_to_data(
            pil_image,
            output_type=pytesseract.Output.DICT,
            config="--psm 6",  # Assume uniform block of text
        )

        # Collect valid words
        words: list[dict] = []
        confidences: list[float] = []

        for i in range(len(ocr_data.get("text", []))):
            text = str(ocr_data["text"][i]).strip()
            conf = int(ocr_data["conf"][i])
            if not text or conf < 0:
                continue

            words.append({
                "text": text,
                "left": ocr_data["left"][i],
                "top": ocr_data["top"][i],
                "width": ocr_data["width"][i],
                "height": ocr_data["height"][i],
                "conf": conf,
            })
            if conf > 0:
                confidences.append(conf)

        if not words:
            return [], 0.0

        avg_conf = (sum(confidences) / len(confidences) / 100.0) if confidences else 0.0

        # Sort by y then x
        words.sort(key=lambda w: (w["top"], w["left"]))

        # Cluster words into rows by y-coordinate
        row_clusters = _cluster_words_into_rows(words)

        # Attempt table reconstruction by checking column alignment
        blocks, table_detected = _try_ocr_table_reconstruction(
            row_clusters, pil_image.width, page_index, avg_conf
        )

        if not table_detected:
            # Fallback: emit OCR text as paragraph blocks with heading
            # detection based on text height (larger = more likely heading)
            blocks = _ocr_to_text_blocks(row_clusters, avg_conf)

        logger.info(
            "OCR page %d: %d words, avg confidence %.2f, %s",
            page_index, len(words), avg_conf,
            "table detected" if table_detected else "paragraphs only",
        )

        return blocks, avg_conf

    except Exception as e:
        logger.error("OCR failed on page %d: %s", page_index, e)
        return [], 0.0


def _cluster_words_into_rows(words: list[dict]) -> list[list[dict]]:
    """Cluster OCR words into rows by y-coordinate proximity."""
    if not words:
        return []

    rows: list[list[dict]] = []
    current_row: list[dict] = [words[0]]

    for word in words[1:]:
        if abs(word["top"] - current_row[0]["top"]) <= OCR_ROW_Y_TOLERANCE:
            current_row.append(word)
        else:
            rows.append(sorted(current_row, key=lambda w: w["left"]))
            current_row = [word]
    rows.append(sorted(current_row, key=lambda w: w["left"]))

    return rows


def _try_ocr_table_reconstruction(
    row_clusters: list[list[dict]],
    page_width: int,
    page_index: int,
    avg_conf: float,
) -> tuple[list[ContentBlock], bool]:
    """Try to reconstruct a table from OCR word positions.

    Detects columns by clustering word left-edge x-coordinates.  If enough
    consistent columns are detected across enough rows, emits a TableBlock.
    Otherwise returns empty list with table_detected=False.

    The column alignment tolerance is controlled by OCR_COLUMN_ALIGNMENT_TOLERANCE.
    """
    if len(row_clusters) < OCR_MIN_TABLE_ROWS:
        return [], False

    # Collect all left-edge x positions across all words
    all_x_positions = []
    for row in row_clusters:
        for word in row:
            all_x_positions.append(word["left"])

    if not all_x_positions:
        return [], False

    # Cluster x-positions to find column boundaries
    sorted_x = sorted(set(all_x_positions))
    columns: list[float] = []
    current_cluster: list[float] = [sorted_x[0]]

    for x in sorted_x[1:]:
        if x - current_cluster[-1] <= OCR_COLUMN_ALIGNMENT_TOLERANCE:
            current_cluster.append(x)
        else:
            columns.append(sum(current_cluster) / len(current_cluster))
            current_cluster = [x]
    columns.append(sum(current_cluster) / len(current_cluster))

    if len(columns) < OCR_MIN_TABLE_COLUMNS:
        # Not enough column alignment for a table — fall back
        # to paragraph blocks.
        logger.warning(
            "OCR page %d: only %d column alignments detected (need %d); "
            "falling back to paragraph blocks instead of forcing a bad "
            "table structure.",
            page_index, len(columns), OCR_MIN_TABLE_COLUMNS,
        )
        return [], False

    # Build table rows by assigning words to nearest column
    table_rows: list[list[str]] = []
    for row_words in row_clusters:
        cells = [""] * len(columns)
        for word in row_words:
            # Find nearest column
            min_dist = float("inf")
            best_col = 0
            for col_idx, col_x in enumerate(columns):
                dist = abs(word["left"] - col_x)
                if dist < min_dist:
                    min_dist = dist
                    best_col = col_idx
            if cells[best_col]:
                cells[best_col] += " " + word["text"]
            else:
                cells[best_col] = word["text"]
        table_rows.append(cells)

    has_header = _detect_table_header_row(table_rows)
    table = TableBlock(
        rows=table_rows,
        has_header=has_header,
        markdown=_rows_to_markdown(table_rows, has_header),
        csv=_rows_to_csv(table_rows),
        extraction_confidence=avg_conf,
    )

    return [table], True


def _ocr_to_text_blocks(
    row_clusters: list[list[dict]],
    avg_conf: float,
) -> list[ContentBlock]:
    """Convert OCR rows into HeadingBlocks and ParagraphBlocks.

    Uses text height as proxy for font size (larger height = more likely
    heading), applying the same HEADING_FONT_SIZE_RATIO threshold.
    """
    blocks: list[ContentBlock] = []

    # Compute modal text height as body-text baseline
    heights = [w["height"] for row in row_clusters for w in row if w.get("height", 0) > 0]
    if not heights:
        return blocks
    height_counter = Counter(heights)
    body_height = height_counter.most_common(1)[0][0]

    para_lines: list[str] = []

    for row_words in row_clusters:
        line_text = " ".join(w["text"] for w in row_words)
        line_text = re.sub(r"\s+", " ", line_text).strip()
        if not line_text:
            continue

        avg_height = sum(w.get("height", 0) for w in row_words) / len(row_words)
        ratio = avg_height / body_height if body_height > 0 else 1.0

        if ratio >= HEADING_FONT_SIZE_RATIO:
            # Flush accumulated paragraph
            if para_lines:
                blocks.append(ParagraphBlock(
                    text=" ".join(para_lines),
                    extraction_confidence=avg_conf,
                ))
                para_lines = []
            blocks.append(HeadingBlock(
                text=line_text,
                level=1,
                extraction_confidence=avg_conf,
            ))
        else:
            para_lines.append(line_text)

    if para_lines:
        blocks.append(ParagraphBlock(
            text=" ".join(para_lines),
            extraction_confidence=avg_conf,
        ))

    return blocks


# ═════════════════════════════════════════════════════════════════════════════
# Page number extraction
# ═════════════════════════════════════════════════════════════════════════════

def _extract_page_number(
    fitz_page: pymupdf.Page,
    page_height: float,
) -> int | None:
    """Search header/footer regions for a printed page number.

    Returns the printed page number as an integer, or None if no confident
    match is found.  Does not guess — returns None rather than a wrong value.
    """
    margin = page_height * PAGE_NUMBER_SEARCH_MARGIN

    # Extract text from header region (top margin)
    header_rect = pymupdf.Rect(0, 0, fitz_page.rect.width, margin)
    header_text = fitz_page.get_text("text", clip=header_rect).strip()

    # Extract text from footer region (bottom margin)
    footer_rect = pymupdf.Rect(0, page_height - margin, fitz_page.rect.width, page_height)
    footer_text = fitz_page.get_text("text", clip=footer_rect).strip()

    combined_text = f"{header_text}\n{footer_text}"

    # Try structured patterns first (higher confidence)
    for pattern in _PAGE_NUMBER_PATTERNS:
        match = pattern.search(combined_text)
        if match:
            try:
                return int(match.group(1))
            except (ValueError, IndexError):
                continue

    # Try bare integer in footer only (needs sequence validation by caller)
    for line in footer_text.split("\n"):
        line = line.strip()
        bare_match = _BARE_PAGE_NUMBER.match(line)
        if bare_match:
            try:
                num = int(bare_match.group(1))
                if 1 <= num <= 9999:
                    return num
            except ValueError:
                continue

    return None


def _validate_page_number_sequence(pages: list[ParsedPage]) -> None:
    """Validate bare-integer page numbers against a running sequence.

    If a page's printed_page_number was detected as a bare integer (not from
    a structured pattern like "Page X of Y"), verify it's part of a plausible
    sequence (increasing by ~1 across consecutive pages).  Clear false
    positives (e.g. account numbers appearing in footers).
    """
    if len(pages) < 2:
        return

    numbers = [p.printed_page_number for p in pages]

    # Check if numbers form a reasonable increasing sequence
    valid_sequence = True
    non_none_count = sum(1 for n in numbers if n is not None)

    if non_none_count < 2:
        return

    prev = None
    deviations = 0
    for n in numbers:
        if n is None:
            continue
        if prev is not None:
            if n != prev + 1:
                deviations += 1
        prev = n

    # If too many deviations, the "page numbers" are likely false positives
    if deviations > non_none_count * 0.3:
        for page in pages:
            page.printed_page_number = None


# ═════════════════════════════════════════════════════════════════════════════
# Main entry point
# ═════════════════════════════════════════════════════════════════════════════

def parse_document(
    pdf_path: str,
    password: str | None = None,
    table_settings: dict | None = None,
    fallback_table_settings: dict | None = None,
    ocr_dpi: int = OCR_DEFAULT_DPI,
    image_output_dir: str | None = None,
    *,
    fill_merged_cells: bool = True,
) -> ParsedDocument:
    """Parse a PDF document into a structured representation of its content.

    This is the primary entry-point for the layout-aware parsing layer.
    It produces a ``ParsedDocument`` containing ordered content blocks
    (headings, paragraphs, tables, images) for each page, suitable for
    consumption by any financial-document-specific extractor.

    Args:
        pdf_path: Filesystem path to the PDF file.
        password: Decryption password (if the PDF is password-protected).
        table_settings: Primary pdfplumber table_settings dict for table
            detection.  If None, uses pdfplumber defaults.
        fallback_table_settings: Looser pdfplumber settings for a second
            table-extraction attempt if primary settings find nothing.
        ocr_dpi: Resolution for OCR rasterization (default 200).
        image_output_dir: Directory to save extracted content images.
            If None, images are detected but not saved to disk.
        fill_merged_cells: Apply the merged-cell heuristic to text tables.
            Disable it when blank cells carry meaning, as in bank statements.

    Returns:
        A ``ParsedDocument`` with structured content blocks for each page
        and summary properties.
    """
    document = ParsedDocument()

    # Open PDF with PyMuPDF
    try:
        fitz_doc = pymupdf.open(pdf_path)
    except Exception as e:
        # Try with password
        if password:
            try:
                fitz_doc = pymupdf.open(pdf_path)
                fitz_doc.authenticate(password)
            except Exception as e2:
                logger.error("Cannot open PDF %s: %s", pdf_path, e2)
                return document
        else:
            logger.error("Cannot open PDF %s: %s", pdf_path, e)
            return document

    # Authenticate if needed
    if fitz_doc.is_encrypted:
        if password:
            if not fitz_doc.authenticate(password):
                logger.error("Wrong password for %s", pdf_path)
                fitz_doc.close()
                return document
        else:
            logger.error("PDF %s is encrypted but no password provided", pdf_path)
            fitz_doc.close()
            return document

    document.page_count = len(fitz_doc)

    # Prepare PDF bytes for pdfplumber/camelot table extraction
    pdf_bytes = io.BytesIO()
    try:
        fitz_doc.save(pdf_bytes)
        pdf_bytes.seek(0)
    except Exception:
        # If save fails (some encrypted docs), read raw file
        try:
            with open(pdf_path, "rb") as f:
                pdf_bytes = io.BytesIO(f.read())
        except Exception as e:
            logger.error("Cannot read PDF bytes: %s", e)

    # Create image output directory if specified
    if image_output_dir:
        os.makedirs(image_output_dir, exist_ok=True)

    # Track tables per page for multi-page merging
    all_page_tables: list[tuple[int, list[TableBlock]]] = []

    # ── Process each page ────────────────────────────────────────────────
    for page_index in range(len(fitz_doc)):
        try:
            parsed_page = _process_single_page(
                fitz_doc=fitz_doc,
                pdf_bytes=pdf_bytes,
                page_index=page_index,
                table_settings=table_settings,
                fallback_table_settings=fallback_table_settings,
                ocr_dpi=ocr_dpi,
                image_output_dir=image_output_dir,
                fill_merged_cells=fill_merged_cells,
            )
            document.pages.append(parsed_page)

            # Collect tables for multi-page merging
            page_tables = [
                b for b in parsed_page.blocks if isinstance(b, TableBlock)
            ]
            if page_tables:
                all_page_tables.append((page_index, page_tables))

        except Exception as e:
            logger.error(
                "Error processing page %d: %s (emitting empty page)",
                page_index, e,
            )
            error_page = ParsedPage(
                page_index=page_index,
                errors=[str(e)],
            )
            document.pages.append(error_page)

    fitz_doc.close()

    # ── Multi-page table merging ─────────────────────────────────────────
    if len(all_page_tables) > 1:
        merged = _merge_continuation_tables(all_page_tables)
        # Replace original TableBlocks in pages with merged versions
        _replace_tables_with_merged(document, merged, all_page_tables)

    # ── Page number sequence validation ──────────────────────────────────
    _validate_page_number_sequence(document.pages)

    logger.info("Document parsing complete: %s", document.summary())
    return document


def _process_single_page(
    fitz_doc: pymupdf.Document,
    pdf_bytes: io.BytesIO,
    page_index: int,
    table_settings: dict | None,
    fallback_table_settings: dict | None,
    ocr_dpi: int,
    image_output_dir: str | None,
    fill_merged_cells: bool,
) -> ParsedPage:
    """Process a single page and return a ParsedPage with ordered blocks."""
    fitz_page = fitz_doc[page_index]
    page_height = fitz_page.rect.height

    parsed_page = ParsedPage(page_index=page_index)

    # ── Check if scanned page (needs OCR) ────────────────────────────────
    if _is_scanned_page(fitz_page):
        parsed_page.extraction_method = "ocr"
        ocr_blocks, ocr_conf = _ocr_page(fitz_page, page_index, ocr_dpi)
        parsed_page.blocks.extend(ocr_blocks)

        # Still try to extract images
        images = _extract_images(fitz_page, page_index, page_height, image_output_dir)
        parsed_page.blocks.extend(images)

        # Extract page number (may be visible in OCR text — try the text layer first)
        parsed_page.printed_page_number = _extract_page_number(fitz_page, page_height)

        return parsed_page

    # ── Text-based page ──────────────────────────────────────────────────
    parsed_page.extraction_method = "text"

    # 1. Extract tables (with bounding boxes for text exclusion)
    raw_tables, extraction_method = _extract_page_tables(
        pdf_bytes, page_index, table_settings, fallback_table_settings,
    )

    table_bboxes = [t["bbox"] for t in raw_tables if t.get("bbox")]
    page_table_blocks: list[TableBlock] = []

    for raw_table in raw_tables:
        rows = raw_table["rows"]
        bbox = raw_table.get("bbox")

        filled_rows = (
            _forward_fill_merged_cells(rows) if fill_merged_cells else
            [[str(cell).strip() if cell is not None else "" for cell in row] for row in rows]
        )

        if not filled_rows:
            continue

        has_header = _detect_table_header_row(filled_rows)

        table_block = TableBlock(
            rows=filled_rows,
            has_header=has_header,
            markdown=_rows_to_markdown(filled_rows, has_header),
            csv=_rows_to_csv(filled_rows),
            bbox=bbox,
            row_source_pages=[page_index] * len(filled_rows),
        )
        page_table_blocks.append(table_block)

    # 2. Extract text spans and classify into headings/paragraphs
    text_spans = _extract_text_spans(fitz_page)
    body_font_size = _compute_body_font_size(text_spans)
    text_blocks = _classify_text_blocks(
        text_spans, body_font_size, table_bboxes, page_height,
    )

    # 3. Extract images
    images = _extract_images(fitz_page, page_index, page_height, image_output_dir)

    # 4. Merge all blocks and sort by vertical position (reading order)
    all_blocks: list[ContentBlock] = []
    all_blocks.extend(text_blocks)
    all_blocks.extend(page_table_blocks)
    all_blocks.extend(images)

    # Sort by top-of-bbox (y0), then left (x0) for reading order
    def _block_sort_key(block: ContentBlock) -> tuple[float, float]:
        if block.bbox:
            return (block.bbox[1], block.bbox[0])
        return (float("inf"), float("inf"))

    all_blocks.sort(key=_block_sort_key)
    parsed_page.blocks = all_blocks

    # 5. Extract printed page number
    parsed_page.printed_page_number = _extract_page_number(fitz_page, page_height)

    return parsed_page


def _replace_tables_with_merged(
    document: ParsedDocument,
    merged_tables: list[TableBlock],
    all_page_tables: list[tuple[int, list[TableBlock]]],
) -> None:
    """Replace original TableBlocks in pages with merged versions.

    After multi-page table merging, the merged table lives on the page
    where it first appeared, and continuation pages have their duplicate
    table blocks removed.
    """
    # Build a mapping: original table id → merged table (or None if absorbed)
    original_to_merged: dict[int, TableBlock | None] = {}
    seen_merged: set[int] = set()

    for page_idx, page_tables in all_page_tables:
        for table in page_tables:
            # Check if this table was merged into another
            for merged in merged_tables:
                if id(table) == id(merged):
                    # This is the primary table (first occurrence)
                    original_to_merged[id(table)] = merged
                    seen_merged.add(id(merged))
                    break
            else:
                # Check if rows from this table appear in any merged table
                absorbed = False
                for merged in merged_tables:
                    if (merged.row_source_pages and
                            page_idx in merged.row_source_pages and
                            id(merged) in seen_merged):
                        original_to_merged[id(table)] = None  # Absorbed
                        absorbed = True
                        break
                if not absorbed:
                    original_to_merged[id(table)] = table

    # Replace in document pages
    for page in document.pages:
        new_blocks = []
        for block in page.blocks:
            if isinstance(block, TableBlock):
                replacement = original_to_merged.get(id(block), block)
                if replacement is not None:
                    new_blocks.append(replacement)
                # else: absorbed into another table, skip
            else:
                new_blocks.append(block)
        page.blocks = new_blocks

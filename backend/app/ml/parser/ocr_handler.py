"""
OCR handler for scanned/image-based PDF pages.

Detects pages with no extractable text (or extremely low text density) and
routes them through Tesseract OCR.  Rasterizes the page, runs OCR, groups
the recognized text into tabular rows by y-coordinate clustering, and
returns the data in the same row-based format as the text extractors.
"""
import logging
from typing import Any

import pdfplumber

logger = logging.getLogger(__name__)

# Minimum characters per page to consider it "text-rich" (not scanned).
# Pages below this threshold are routed to OCR.  Typical text-based
# statement pages have 500–3000+ characters; scanned pages have 0–50
# (from embedded metadata or stray characters).
_MIN_TEXT_DENSITY = 50


def is_scanned_page(page: pdfplumber.page.Page) -> bool:
    """Check if a page appears to be a scanned image rather than text.

    Uses character count as a proxy for text density.  Pages with very few
    extractable characters are assumed to be scanned images.

    Args:
        page: A pdfplumber Page object.

    Returns:
        True if the page likely needs OCR, False if it has sufficient text.
    """
    try:
        text = page.extract_text() or ""
        char_count = len(text.strip())
        is_scanned = char_count < _MIN_TEXT_DENSITY

        if is_scanned:
            logger.info(
                "Page %d appears scanned (only %d chars extracted)",
                page.page_number,
                char_count,
            )
        return is_scanned
    except Exception as e:
        logger.warning(
            "Error checking text density on page %d: %s",
            page.page_number,
            e,
        )
        return True  # Assume scanned on error — OCR is a safe fallback


def ocr_page(
    page: pdfplumber.page.Page,
    resolution: int = 300,
) -> tuple[list[list[str]], float]:
    """OCR a scanned page and return tabular rows + confidence score.

    Rasterizes the page using pdfplumber's page.to_image(), then runs
    Tesseract OCR.  Groups recognized words into rows by y-coordinate
    clustering and columns by x-coordinate position.

    Args:
        page: A pdfplumber Page object for the scanned page.
        resolution: DPI for rasterization (higher = better OCR but slower).

    Returns:
        Tuple of:
        - rows: List of rows, each a list of cell strings.
        - confidence: Average OCR confidence (0.0–1.0).

    Notes:
        Requires ``pytesseract`` and either ``pdf2image`` or a working
        pdfplumber image export.  Returns empty results if OCR dependencies
        are not available.
    """
    try:
        import pytesseract
    except ImportError:
        logger.warning(
            "pytesseract not installed; cannot OCR page %d. "
            "Install with: pip install pytesseract",
            page.page_number,
        )
        return [], 0.0

    try:
        from PIL import Image
    except ImportError:
        logger.warning("Pillow not installed; cannot OCR page %d.", page.page_number)
        return [], 0.0

    try:
        # Rasterize the page
        page_image = page.to_image(resolution=resolution)
        pil_image = page_image.original

        # Run Tesseract with detailed output (word-level bounding boxes + confidence)
        ocr_data = pytesseract.image_to_data(
            pil_image,
            output_type=pytesseract.Output.DICT,
            config="--psm 6",  # Assume a single uniform block of text
        )

        # Group words into rows by y-coordinate clustering
        rows, confidence = _group_ocr_into_rows(ocr_data, pil_image.width)

        logger.info(
            "OCR page %d: extracted %d rows, avg confidence %.2f",
            page.page_number,
            len(rows),
            confidence,
        )

        return rows, confidence

    except Exception as e:
        logger.error(
            "OCR failed on page %d: %s",
            page.page_number,
            e,
        )
        return [], 0.0


def _group_ocr_into_rows(
    ocr_data: dict[str, list],
    page_width: int,
    y_tolerance: int = 15,
    n_columns: int = 7,
) -> tuple[list[list[str]], float]:
    """Group OCR word-level data into tabular rows and columns.

    Words are clustered into rows based on their y-coordinate (top position).
    Within each row, words are assigned to columns based on their x-coordinate
    relative to the page width, divided into ``n_columns`` equal bins.

    Args:
        ocr_data: Tesseract output dict with keys: text, left, top, conf, etc.
        page_width: Width of the page image in pixels.
        y_tolerance: Maximum vertical distance (pixels) to group words in same row.
        n_columns: Number of columns to divide the page into.

    Returns:
        Tuple of (rows, avg_confidence).
    """
    # Collect valid words with position and confidence
    words = []
    confidences = []

    for i in range(len(ocr_data["text"])):
        text = str(ocr_data["text"][i]).strip()
        conf = int(ocr_data["conf"][i])

        # Skip empty text and low-confidence noise
        if not text or conf < 0:
            continue

        words.append({
            "text": text,
            "left": ocr_data["left"][i],
            "top": ocr_data["top"][i],
            "conf": conf,
        })
        if conf > 0:
            confidences.append(conf)

    if not words:
        return [], 0.0

    # Sort by y-coordinate (top), then x-coordinate (left)
    words.sort(key=lambda w: (w["top"], w["left"]))

    # Cluster into rows by y-coordinate
    row_clusters: list[list[dict]] = []
    current_row: list[dict] = [words[0]]

    for word in words[1:]:
        if abs(word["top"] - current_row[0]["top"]) <= y_tolerance:
            current_row.append(word)
        else:
            row_clusters.append(current_row)
            current_row = [word]
    row_clusters.append(current_row)

    # Convert clusters into column-based rows
    col_width = page_width / n_columns if n_columns > 0 else page_width
    rows = []

    for cluster in row_clusters:
        row = [""] * n_columns
        for word in cluster:
            col_idx = min(int(word["left"] / col_width), n_columns - 1)
            if row[col_idx]:
                row[col_idx] += " " + word["text"]
            else:
                row[col_idx] = word["text"]
        rows.append(row)

    # Calculate average confidence (0–1 scale)
    avg_conf = (sum(confidences) / len(confidences) / 100.0) if confidences else 0.0

    return rows, round(avg_conf, 3)

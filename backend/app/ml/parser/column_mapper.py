"""
Dynamic column mapper for Indian bank statement tables.

Detects the header row in extracted table data and builds a mapping from
semantic column roles (transaction_date, description, debit, credit, etc.)
to physical column indices.  This allows the parser to handle any column
order and varying column names across banks (e.g. "Narration" vs "Particulars"
vs "Description").
"""
import re
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# ── Column synonym dictionary ────────────────────────────────────────────────
# Maps variant header labels → canonical semantic role.
# All comparisons are done lowercase and stripped.

_COLUMN_SYNONYMS: dict[str, str] = {
    # Transaction date
    "date": "transaction_date",
    "txn date": "transaction_date",
    "txn. date": "transaction_date",
    "trans date": "transaction_date",
    "transaction date": "transaction_date",
    "posting date": "transaction_date",
    "post date": "transaction_date",
    # Value date
    "value date": "value_date",
    "val date": "value_date",
    "val dt": "value_date",
    "value dt": "value_date",
    # Description / narration
    "narration": "description",
    "description": "description",
    "particulars": "description",
    "details": "description",
    "remarks": "description",
    "transaction details": "description",
    "transaction remarks": "description",
    "txn details": "description",
    # Debit / withdrawal
    "withdrawal": "debit",
    "withdrawal amt": "debit",
    "withdrawal amount": "debit",
    "debit": "debit",
    "debit amt": "debit",
    "debit amount": "debit",
    "dr": "debit",
    "dr.": "debit",
    "dr amount": "debit",
    # Credit / deposit
    "deposit": "credit",
    "deposit amt": "credit",
    "deposit amount": "credit",
    "credit": "credit",
    "credit amt": "credit",
    "credit amount": "credit",
    "cr": "credit",
    "cr.": "credit",
    "cr amount": "credit",
    # Single amount column (needs Dr/Cr indicator parsing)
    "amount": "amount",
    "amount (inr)": "amount",
    "amount (rs.)": "amount",
    "txn amount": "amount",
    "transaction amount": "amount",
    # Balance
    "balance": "balance",
    "closing balance": "balance",
    "running balance": "balance",
    "balance (inr)": "balance",
    "available balance": "balance",
    # Reference / cheque number (not part of output schema but useful context)
    "chq/ref no": "reference",
    "chq no": "reference",
    "cheque no": "reference",
    "ref no": "reference",
    "ref no.": "reference",
    "reference": "reference",
    "reference no": "reference",
    "instrument id": "reference",
    # Dr/Cr indicator column (for single-amount statements)
    "dr/cr": "dr_cr",
    "dr / cr": "dr_cr",
    "type": "dr_cr",
    "txn type": "dr_cr",
}

# Keywords that must appear in a row for it to be considered a header.
# At least 2 of these should match for a confident header detection.
_HEADER_KEYWORDS = {
    "date", "narration", "description", "particulars", "debit", "credit",
    "withdrawal", "deposit", "balance", "amount", "dr", "cr", "details",
    "remarks",
}


@dataclass
class ColumnMap:
    """Result of header detection: column index mapping + metadata."""

    # Semantic role → column index
    mapping: dict[str, int] = field(default_factory=dict)

    # Whether separate debit/credit columns exist, or a single amount column
    has_separate_dr_cr: bool = True

    # Index of the header row in the original table data
    header_row_index: int = -1

    # Whether a Dr/Cr indicator column exists (for single-amount banks)
    has_dr_cr_indicator: bool = False

    def get(self, role: str, default: int = -1) -> int:
        """Get the column index for a semantic role."""
        return self.mapping.get(role, default)

    def has(self, role: str) -> bool:
        """Check if a semantic role was detected."""
        return role in self.mapping

    def __repr__(self) -> str:
        return (
            f"ColumnMap(mapping={self.mapping}, "
            f"separate_dr_cr={self.has_separate_dr_cr}, "
            f"header_row={self.header_row_index})"
        )


def _normalize_header(cell: str | None) -> str:
    """Lowercase, strip whitespace/newlines, collapse spaces."""
    if cell is None:
        return ""
    return re.sub(r"\s+", " ", str(cell).strip().lower())


def _score_header_row(row: list[str | None]) -> int:
    """Count how many cells in a row match known header keywords."""
    score = 0
    for cell in row:
        normalized = _normalize_header(cell)
        if not normalized:
            continue
        # Check full match against synonyms
        if normalized in _COLUMN_SYNONYMS:
            score += 2  # Strong match
            continue
        # Check partial keyword match
        for keyword in _HEADER_KEYWORDS:
            if keyword in normalized.split():
                score += 1
                break
    return score


def detect_header(rows: list[list[str | None]]) -> ColumnMap:
    """Detect the header row and build a column mapping.

    Scans the first ~10 rows of a table for the row with the highest
    concentration of known header keywords.  Then maps each cell to its
    semantic role using the synonym dictionary.

    Args:
        rows: Raw table data as a list of rows, each row a list of cell strings.

    Returns:
        A ``ColumnMap`` with the mapping and metadata.  If no header is
        detected, returns an empty ColumnMap with ``header_row_index = -1``.
    """
    if not rows:
        return ColumnMap()

    # Only search the first 10 rows for a header
    search_limit = min(len(rows), 10)

    best_score = 0
    best_index = -1

    for i in range(search_limit):
        row = rows[i]
        if not row:
            continue
        score = _score_header_row(row)
        if score > best_score:
            best_score = score
            best_index = i

    # Require at least 3 keyword matches for a confident header detection
    if best_score < 3 or best_index == -1:
        logger.warning(
            "No confident header detected (best score: %d). "
            "Table may need manual column specification.",
            best_score,
        )
        return ColumnMap()

    header_row = rows[best_index]
    col_map = ColumnMap(header_row_index=best_index)

    for col_idx, cell in enumerate(header_row):
        normalized = _normalize_header(cell)
        if not normalized:
            continue

        # Try exact match first
        if normalized in _COLUMN_SYNONYMS:
            role = _COLUMN_SYNONYMS[normalized]
            # Don't overwrite if we already have this role mapped
            if role not in col_map.mapping:
                col_map.mapping[role] = col_idx
            continue

        # Try matching the first meaningful word(s) against synonyms
        # This handles cases like "Withdrawal Amt (INR)" matching "withdrawal amt"
        for synonym, role in _COLUMN_SYNONYMS.items():
            if synonym in normalized:
                if role not in col_map.mapping:
                    col_map.mapping[role] = col_idx
                break

    # Determine debit/credit mode
    if "debit" in col_map.mapping and "credit" in col_map.mapping:
        col_map.has_separate_dr_cr = True
    elif "amount" in col_map.mapping:
        col_map.has_separate_dr_cr = False
    else:
        # Fallback: no amount columns detected at all — log and continue
        logger.warning(
            "No debit/credit or amount columns detected in header: %s",
            [_normalize_header(c) for c in header_row],
        )

    # Check for Dr/Cr indicator column
    if "dr_cr" in col_map.mapping:
        col_map.has_dr_cr_indicator = True

    logger.info(
        "Header detected at row %d: %s (mode: %s)",
        best_index,
        col_map.mapping,
        "separate_dr_cr" if col_map.has_separate_dr_cr else "single_amount",
    )

    return col_map

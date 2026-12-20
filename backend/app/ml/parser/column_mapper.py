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

from .amount_normalizer import normalize_amount, parse_date
from .exceptions import ExtractionError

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
    "payee": "payee_name",
    "payee name": "payee_name",
    "counterparty": "payee_name",
    "beneficiary name": "beneficiary",
    "remitter name": "remitter",
    # Debit / withdrawal
    "withdrawal": "debit",
    "withdrawals": "debit",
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
    "deposits": "credit",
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
    "cheque details": "reference",
    "ref no": "reference",
    "ref no.": "reference",
    "reference": "reference",
    "reference no": "reference",
    "instrument id": "reference",
    "transaction id": "bank_transaction_id",
    "txn id": "bank_transaction_id",
    "utr": "bank_transaction_id",
    "utr no": "bank_transaction_id",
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


def _recover_clipped_amount_headers(header: list[str | None], col_map: ColumnMap) -> None:
    """Recover the separate amount columns in a clipped serial-number ledger.

    A narrow PDF column can split "Withdrawals" at its edge. Its trailing
    characters may be interleaved with the next cell's "Deposits" label.
    Require the surrounding ledger headers and both recognizable labels.
    """
    balance = col_map.get("balance")
    if (
        balance < 5
        or balance + 2 != len(header)
        or _normalize_header(header[0]) not in {"sl no", "sl. no", "sl. no."}
        or col_map.get("transaction_date") != 1
        or col_map.get("value_date") != 2
        or col_map.get("description") != 3
        or col_map.get("dr_cr") != balance + 1
    ):
        return

    debit, credit = balance - 2, balance - 1
    if col_map.get("debit", debit) != debit or col_map.get("credit", credit) != credit:
        return
    withdrawal_label = _normalize_header(header[debit])
    deposit_label = _normalize_header(header[credit])
    if re.fullmatch(r"withdraw(?:al|als)?", withdrawal_label) and re.fullmatch(
        r"[a-z]{0,2}d[a-z]{0,2}eposits?", deposit_label
    ):
        col_map.mapping.update(debit=debit, credit=credit)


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

    # Require at least 2 keyword matches for a confident header detection
    # A single exact match gives a score of 2. So a score of < 3 means < 2 keywords found.
    if best_score < 3 or best_index == -1:
        logger.info(
            "No confident header detected (best score: %d). "
            "Falling back to content-shape inference.",
            best_score,
        )
        col_map = _infer_columns_from_content(rows)
        if not col_map.mapping or not {"transaction_date", "debit", "credit", "balance", "description"}.issubset(col_map.mapping):
            raise ExtractionError("Could not identify required columns via header text or content shape")
            
        logger.info(
            "Column mapping established via content_shape_inference: %s",
            col_map.mapping,
        )
        return col_map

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

    _recover_clipped_amount_headers(header_row, col_map)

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
        "Column mapping established via header_keyword_match at row %d: %s (mode: %s)",
        best_index,
        col_map.mapping,
        "separate_dr_cr" if col_map.has_separate_dr_cr else "single_amount",
    )

    return col_map


def _infer_columns_from_content(rows: list[list[str | None]]) -> ColumnMap:
    """Fallback logic to infer columns based on content shape when headers are missing."""
    if not rows:
        return ColumnMap()
        
    num_cols = max((len(r) for r in rows if r), default=0)
    if num_cols < 5:
        return ColumnMap()
        
    # Sample up to 50 rows for inference
    sample_rows = rows[:50]
    
    date_like_cols = []
    amount_like_cols = []
    
    for col_idx in range(num_cols):
        total_non_empty = 0
        date_matches = 0
        amount_matches = 0
        
        for row in sample_rows:
            if col_idx >= len(row): continue
            cell = row[col_idx]
            if cell is None: continue
            
            cell_str = str(cell).strip()
            if not cell_str: continue
            
            total_non_empty += 1
            
            # Check date-like
            if parse_date(cell_str):
                date_matches += 1
            else:
                # Check amount-like: "-" or matches currency amount
                if cell_str == "-":
                    amount_matches += 1
                else:
                    # Clean standard amount characters
                    clean = cell_str.lower().replace("dr", "").replace("cr", "").replace("rs", "").replace("inr", "")
                    clean = clean.replace("₹", "").replace(",", "").replace(".", "").replace(" ", "").replace("-", "").replace("(", "").replace(")", "").replace("+", "")
                    if clean.isdigit():
                        amount_matches += 1
                        
        if total_non_empty > 0:
            if date_matches / total_non_empty >= 0.8:
                date_like_cols.append(col_idx)
            elif amount_matches / total_non_empty >= 0.8:
                amount_like_cols.append(col_idx)
                
    if len(amount_like_cols) < 3:
        return ColumnMap()
        
    balance_col = amount_like_cols[-1]
    
    amount_like_cols_before_balance = [c for c in amount_like_cols if c < balance_col]
    if len(amount_like_cols_before_balance) < 2:
        return ColumnMap()
        
    col1 = amount_like_cols_before_balance[-2]
    col2 = amount_like_cols_before_balance[-1]
    
    debit_col = -1
    credit_col = -1
    
    # Try to distinguish debit/credit using balance reconciliation
    for i in range(len(sample_rows) - 1):
        curr_row = sample_rows[i]
        next_row = sample_rows[i+1]
        
        curr_bal_str = curr_row[balance_col] if balance_col < len(curr_row) else ""
        next_bal_str = next_row[balance_col] if balance_col < len(next_row) else ""
        
        if not curr_bal_str or not next_bal_str: continue
        if curr_bal_str == "-" or next_bal_str == "-": continue
        
        curr_bal = normalize_amount(curr_bal_str)
        next_bal = normalize_amount(next_bal_str)
        
        diff = next_bal - curr_bal
        
        val1_str = next_row[col1] if col1 < len(next_row) else ""
        val2_str = next_row[col2] if col2 < len(next_row) else ""
        
        val1 = normalize_amount(val1_str) if val1_str and val1_str != "-" else 0.0
        val2 = normalize_amount(val2_str) if val2_str and val2_str != "-" else 0.0
        
        if val1 > 0 and abs(diff + val1) < 1.0: # next_bal = curr_bal - val1 (val1 is debit)
            debit_col = col1
            credit_col = col2
            break
        elif val1 > 0 and abs(diff - val1) < 1.0: # next_bal = curr_bal + val1 (val1 is credit)
            credit_col = col1
            debit_col = col2
            break
        elif val2 > 0 and abs(diff + val2) < 1.0: # next_bal = curr_bal - val2 (val2 is debit)
            debit_col = col2
            credit_col = col1
            break
        elif val2 > 0 and abs(diff - val2) < 1.0: # next_bal = curr_bal + val2 (val2 is credit)
            credit_col = col2
            debit_col = col1
            break
            
    if debit_col == -1 or credit_col == -1:
        debit_col = col1
        credit_col = col2
        
    details_col = -1
    max_avg_len = -1
    
    for col_idx in range(num_cols):
        if col_idx in date_like_cols or col_idx in amount_like_cols:
            continue
            
        total_len = 0
        total_non_empty = 0
        
        for row in sample_rows:
            if col_idx >= len(row): continue
            cell = row[col_idx]
            if cell is not None and str(cell).strip():
                total_len += len(str(cell).strip())
                total_non_empty += 1
                
        if total_non_empty > 0:
            avg_len = total_len / total_non_empty
            if avg_len > max_avg_len:
                max_avg_len = avg_len
                details_col = col_idx
                
    ref_col = -1
    for col_idx in range(num_cols):
        if col_idx not in date_like_cols and col_idx not in amount_like_cols and col_idx != details_col:
            ref_col = col_idx
            break
            
    if not date_like_cols or details_col == -1:
        return ColumnMap()
        
    col_map = ColumnMap(header_row_index=-1) # -1 means no header row
    col_map.has_separate_dr_cr = True
    
    if len(date_like_cols) >= 2:
        # Check if they are nearly identical
        matches = 0
        total = 0
        c1, c2 = date_like_cols[0], date_like_cols[1]
        for row in sample_rows:
            if c1 < len(row) and c2 < len(row):
                v1, v2 = str(row[c1]).strip(), str(row[c2]).strip()
                if v1 and v2:
                    total += 1
                    if v1 == v2:
                        matches += 1
        
        if total > 0 and (matches / total) >= 0.95:
            col_map.mapping["value_date"] = c1
            col_map.mapping["transaction_date"] = c2
        else:
            col_map.mapping["transaction_date"] = c1
    else:
        col_map.mapping["transaction_date"] = date_like_cols[0]
        
    col_map.mapping["description"] = details_col
    if ref_col != -1:
        col_map.mapping["reference"] = ref_col
    col_map.mapping["debit"] = debit_col
    col_map.mapping["credit"] = credit_col
    col_map.mapping["balance"] = balance_col
    
    return col_map

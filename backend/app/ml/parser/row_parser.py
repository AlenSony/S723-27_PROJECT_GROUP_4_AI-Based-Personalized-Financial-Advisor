"""
Row parser: transforms raw table rows into structured transaction dicts.

Handles:
- Multi-line row merging (continuation rows with no date/amount → append to
  previous transaction's description)
- Non-transaction content filtering (opening/closing balance summaries,
  disclaimer text, page headers/footers, blank rows)
- Amount normalization and date parsing via amount_normalizer
- Payee ID extraction via payee_extractor
"""
import re
import logging

from .column_mapper import ColumnMap
from .amount_normalizer import normalize_amount, split_debit_credit, parse_balance, parse_date
from .payee_extractor import extract_payee_details, identity_v2_payee

logger = logging.getLogger(__name__)

# ── Non-transaction row patterns ─────────────────────────────────────────────
# Rows matching these patterns are skipped (not emitted as transactions).
# Opening/closing balance lines are captured separately for reconciliation.

_SKIP_PATTERNS = [
    re.compile(r"^\s*$"),  # Blank rows
    re.compile(r"(?:page|pg)\s*\d+\s*(?:of\s*\d+)?", re.IGNORECASE),
    re.compile(r"statement\s+of\s+(?:account|transaction)", re.IGNORECASE),
    re.compile(r"(?:terms|conditions|disclaimer|note\s*:)", re.IGNORECASE),
    re.compile(r"(?:this\s+is\s+a\s+computer\s+generated)", re.IGNORECASE),
    re.compile(r"(?:branch|ifsc|micr|customer\s+id|cif)", re.IGNORECASE),
    re.compile(r"(?:account\s+(?:number|no|holder|name|type))", re.IGNORECASE),
    re.compile(r"(?:registered\s+office|corporate\s+office)", re.IGNORECASE),
    re.compile(r"(?:cin|gstin|pan\s*:)", re.IGNORECASE),
    re.compile(r"(?:interest|charges?\s+levied)", re.IGNORECASE),
    re.compile(r"(?:total\s+(?:debit|credit|withdrawal|deposit))", re.IGNORECASE),
]

_BALANCE_SUMMARY_PATTERN = re.compile(
    r"(opening|closing|brought?\s*forward|carried?\s*forward)\s*balance",
    re.IGNORECASE,
)


def _get_cell(row: list, idx: int) -> str:
    """Safely get a cell value, returning empty string for out-of-range or None."""
    if idx < 0 or idx >= len(row):
        return ""
    val = row[idx]
    return str(val).strip() if val is not None else ""


def _join_text(parts: list[str]) -> str:
    """Join text parts with space, normalizing whitespace."""
    joined = " ".join(p for p in parts if p)
    return re.sub(r"\s+", " ", joined).strip()


def _is_skip_row(row_text: str) -> bool:
    """Check if row text matches a known non-transaction pattern."""
    for pattern in _SKIP_PATTERNS:
        if pattern.search(row_text):
            return True
    return False


def _has_valid_amount(amount_str: str) -> bool:
    """Check if a string contains a parseable amount > 0."""
    return normalize_amount(amount_str) > 0.0


def parse_rows(
    raw_rows: list[list[str | None]],
    column_map: ColumnMap,
    bank_name: str = "Unknown",
    page_num: int = 1,
    extraction_method: str = "text",
    extraction_confidence: float = 1.0,
) -> tuple[list[dict], dict]:
    """Parse raw table rows into structured transaction dicts.

    Handles multi-line merging, non-transaction filtering, and field
    extraction using the column mapping.

    Args:
        raw_rows: List of rows from table extraction (post-header rows only).
        column_map: ColumnMap from header detection.
        bank_name: Detected bank name for the ``source_bank`` field.
        page_num: PDF page number for the ``source_page`` field.
        extraction_method: "text" or "ocr".
        extraction_confidence: 1.0 for text, OCR score for OCR rows.

    Returns:
        Tuple of:
        - transactions: List of transaction dicts matching the output schema.
        - balance_info: Dict with "opening_balance" and "closing_balance"
                       (floats or None) extracted from summary rows.
    """
    transactions: list[dict] = []
    balance_info: dict[str, float | None] = {
        "opening_balance": None,
        "closing_balance": None,
    }

    for row in raw_rows:
        if not row:
            continue

        # Build full row text for pattern matching
        row_text = " ".join(str(c) for c in row if c)

        # ── Check for opening/closing balance summary lines ──────────────
        balance_match = _BALANCE_SUMMARY_PATTERN.search(row_text)
        if balance_match:
            balance_type = balance_match.group(1).lower()
            # Try to find the balance amount in the row
            bal_col = column_map.get("balance")
            bal_amount = parse_balance(_get_cell(row, bal_col))
            if bal_amount is None and bal_col < 0:
                values = [v for cell in row if (v := parse_balance(cell)) is not None]
                bal_amount = values[0] if len(values) == 1 else None
            if bal_amount is None:
                continue

            if "opening" in balance_type or "brought" in balance_type:
                balance_info["opening_balance"] = bal_amount
                logger.debug("Opening balance: %.2f", bal_amount)
            elif "closing" in balance_type or "carried" in balance_type:
                balance_info["closing_balance"] = bal_amount
                logger.debug("Closing balance: %.2f", bal_amount)

            continue  # Don't emit as a transaction

        # ── Extract fields using column map ──────────────────────────────
        date_str = _get_cell(row, column_map.get("transaction_date"))
        value_date_str = _get_cell(row, column_map.get("value_date"))
        description_str = _get_cell(row, column_map.get("description"))
        balance_str = _get_cell(row, column_map.get("balance"))

        # Parse amounts based on debit/credit mode
        debit_amount = 0.0
        credit_amount = 0.0

        if column_map.has_separate_dr_cr:
            # Separate debit and credit columns
            debit_str = _get_cell(row, column_map.get("debit"))
            credit_str = _get_cell(row, column_map.get("credit"))
            debit_amount = normalize_amount(debit_str)
            credit_amount = normalize_amount(credit_str)
        else:
            # Single amount column with Dr/Cr indicator
            amount_str = _get_cell(row, column_map.get("amount"))
            dr_cr_str = _get_cell(row, column_map.get("dr_cr")) if column_map.has_dr_cr_indicator else None
            debit_amount, credit_amount = split_debit_credit(amount_str, dr_cr_str)

        # ── Multi-line merge check ───────────────────────────────────────
        # A continuation row has no valid date AND no valid amounts, but
        # has non-empty description text.
        transaction_date = parse_date(date_str)
        has_date = bool(transaction_date)
        has_amount = debit_amount > 0 or credit_amount > 0

        # Text such as "interest" or "branch" can appear in a real transaction.
        # Use disclaimer and header patterns only when the row lacks dated movement.
        if not (has_date and has_amount) and _is_skip_row(row_text):
            continue

        if not has_date and not has_amount and description_str:
            # This is a continuation of the previous transaction's description
            if transactions:
                prev = transactions[-1]
                prev["description"] = _join_text([
                    prev["description"],
                    description_str,
                ])
                logger.debug("Merged a continuation row into the previous transaction")
            continue

        # Statement totals can contain amounts in both columns. A transaction
        # needs its own valid date as well as an amount.
        if not has_date or not has_amount:
            continue

        # ── Build transaction dict ───────────────────────────────────────
        transaction = {
            "transaction_date": transaction_date,
            "value_date": parse_date(value_date_str),
            "description": re.sub(r"\s+", " ", description_str).strip(),
            "reference": _get_cell(row, column_map.get("reference")),
            "bank_transaction_id": _get_cell(row, column_map.get("bank_transaction_id")),
            "debit_amount": debit_amount,
            "credit_amount": credit_amount,
            "balance": parse_balance(balance_str),
            "_identity_payee": identity_v2_payee(description_str),
            "payee_name": _get_cell(row, column_map.get("payee_name")) or
                          _get_cell(row, column_map.get("beneficiary" if debit_amount else "remitter")),
            "source_bank": bank_name,
            "source_page": page_num,
            "extraction_method": extraction_method,
            "extraction_confidence": extraction_confidence,
        }

        transactions.append(transaction)

    # The address may have been split across multiple physical table rows.
    for txn in transactions:
        details = extract_payee_details(txn["description"], debit=txn["debit_amount"] > 0)
        if txn["payee_name"].strip(" -"):
            details["payee_name"] = _join_text([txn["payee_name"]])
        txn.update(details)

    logger.debug(
        "Page %d: parsed %d transactions from %d rows",
        page_num,
        len(transactions),
        len(raw_rows),
    )

    return transactions, balance_info

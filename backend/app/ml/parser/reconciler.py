"""
Balance reconciliation for parsed transactions.

Verifies that:
  opening_balance + sum(credits) - sum(debits) ≈ closing_balance

Logs warnings on mismatches rather than raising exceptions, since
reconciliation failures are informational (the parser should still produce
output for downstream review).
"""
import logging
import warnings

from .exceptions import ReconciliationWarning

logger = logging.getLogger(__name__)

# Allow a small float tolerance due to rounding in printed statements
_DEFAULT_TOLERANCE = 0.50  # ₹0.50


def reconcile(
    transactions: list[dict],
    opening_balance: float | None,
    closing_balance: float | None,
    page_num: int | None = None,
    tolerance: float = _DEFAULT_TOLERANCE,
) -> bool:
    """Verify balance reconciliation for a set of transactions.

    Formula:
        expected_closing = opening + sum(credits) - sum(debits)
        |expected_closing - actual_closing| <= tolerance

    Args:
        transactions: List of transaction dicts with ``debit_amount`` and
                      ``credit_amount`` float fields.
        opening_balance: Opening balance for this section, or None if not
                         available (reconciliation is skipped).
        closing_balance: Closing balance for this section, or None.
        page_num: Page number for logging context (optional).
        tolerance: Maximum allowed difference in INR (default ₹0.50).

    Returns:
        True if reconciliation passes (or is skipped), False if it fails.
    """
    page_label = f"page {page_num}" if page_num else "statement"

    # Cannot reconcile without both balances
    if opening_balance is None or closing_balance is None:
        logger.info(
            "Reconciliation skipped for %s: %s",
            page_label,
            "no opening balance" if opening_balance is None
            else "no closing balance",
        )
        return True

    total_credits = sum(t.get("credit_amount", 0.0) for t in transactions)
    total_debits = sum(t.get("debit_amount", 0.0) for t in transactions)

    expected_closing = opening_balance + total_credits - total_debits
    difference = abs(expected_closing - closing_balance)

    if difference <= tolerance:
        logger.info(
            "Reconciliation PASSED for %s: "
            "opening=%.2f + credits=%.2f - debits=%.2f = %.2f "
            "(expected %.2f, actual %.2f, diff=%.2f)",
            page_label,
            opening_balance,
            total_credits,
            total_debits,
            expected_closing,
            expected_closing,
            closing_balance,
            difference,
        )
        return True
    else:
        msg = (
            f"Reconciliation FAILED for {page_label}: "
            f"opening={opening_balance:.2f} + credits={total_credits:.2f} "
            f"- debits={total_debits:.2f} = {expected_closing:.2f}, "
            f"but closing balance is {closing_balance:.2f} "
            f"(difference: {difference:.2f})"
        )
        logger.warning(msg)
        warnings.warn(msg, ReconciliationWarning, stacklevel=2)
        return False

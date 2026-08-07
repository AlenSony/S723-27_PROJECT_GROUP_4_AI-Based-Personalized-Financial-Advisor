"""
Custom exceptions for the bank statement parser.

These provide clear, actionable error messages for common failure modes
during PDF decryption, table extraction, and balance reconciliation.
"""


class DecryptionError(Exception):
    """Raised when a PDF cannot be decrypted.

    Common causes: wrong password, corrupted file, unsupported encryption.
    """

    pass


class ExtractionError(Exception):
    """Raised when table extraction fails completely for a page or document.

    This typically means both pdfplumber and camelot returned no usable data
    and OCR was either unavailable or also failed.
    """

    pass


class ReconciliationWarning(UserWarning):
    """Issued when a page's balance reconciliation fails.

    This is a warning rather than an exception because reconciliation failures
    are logged and reported but do not halt processing — the parser continues
    with the remaining pages.
    """

    pass

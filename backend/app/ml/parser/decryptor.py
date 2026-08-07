"""
PDF decryption handler using pikepdf.

Conditionally decrypts password-protected PDFs in memory.  Non-encrypted
PDFs are passed through without modification.  The decrypted content is
never written to disk — it stays as an in-memory BytesIO buffer.
"""
import io
import logging

import pikepdf

from .exceptions import DecryptionError

logger = logging.getLogger(__name__)


def decrypt_pdf(pdf_path: str, password: str | None = None) -> io.BytesIO:
    """Open a PDF and return its (decrypted) contents as an in-memory buffer.

    If the PDF is not encrypted, the password parameter is ignored and the
    file is loaded directly.  If encrypted, ``password`` is required.

    Args:
        pdf_path: Filesystem path to the PDF.
        password: Decryption password.  Typically the account holder's
                  PAN number or date of birth for Indian bank statements.
                  ``None`` if the PDF is not password-protected.

    Returns:
        A ``BytesIO`` buffer containing the (decrypted) PDF bytes, seeked
        to position 0 and ready for consumption by pdfplumber / camelot.

    Raises:
        DecryptionError: If the PDF is encrypted and the password is wrong,
                         missing, or the file is corrupt/unsupported.
        FileNotFoundError: If ``pdf_path`` does not exist.
    """
    buffer = io.BytesIO()

    try:
        # First try opening without a password to check if encryption exists
        try:
            pdf = pikepdf.open(pdf_path)
            # Successfully opened — PDF is not encrypted (or has an empty password)
            logger.info("PDF is not encrypted, loading directly")
            pdf.save(buffer)
            pdf.close()
            buffer.seek(0)
            return buffer
        except pikepdf.PasswordError:
            # PDF is encrypted — need a password
            if not password:
                raise DecryptionError(
                    f"PDF '{pdf_path}' is password-protected but no password "
                    f"was provided. For Indian bank statements, the password "
                    f"is typically your PAN number or date of birth."
                )

            logger.info("PDF is encrypted, attempting decryption")
            pdf = pikepdf.open(pdf_path, password=password)
            pdf.save(buffer)
            pdf.close()
            buffer.seek(0)
            logger.info("Decryption successful")
            return buffer

    except pikepdf.PasswordError:
        raise DecryptionError(
            f"Wrong password for '{pdf_path}'. For Indian bank statements, "
            f"try your PAN number (e.g. ABCDE1234F) or date of birth "
            f"(e.g. 01011990 or 01-01-1990)."
        )
    except pikepdf.PdfError as e:
        raise DecryptionError(
            f"Could not process PDF '{pdf_path}': {e}. "
            f"The file may be corrupt or use unsupported encryption."
        ) from e
    except FileNotFoundError:
        raise FileNotFoundError(f"PDF file not found: '{pdf_path}'")
    except Exception as e:
        raise DecryptionError(
            f"Unexpected error decrypting '{pdf_path}': {e}"
        ) from e

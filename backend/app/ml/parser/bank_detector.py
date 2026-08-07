"""
Bank detection and per-bank pdfplumber table_settings.

Identifies the issuing bank from the first page's text content and provides
bank-specific configuration for table extraction (line detection tolerances,
snap thresholds, etc.) tuned to each bank's typical statement layout.
"""
import re
import logging

logger = logging.getLogger(__name__)

# ── Bank name patterns ───────────────────────────────────────────────────────
# Each entry: (compiled regex, canonical bank name)
# Patterns are checked against the full first-page text (case-insensitive).

_BANK_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bHDFC\s*Bank\b", re.IGNORECASE), "HDFC"),
    (re.compile(r"\bState\s*Bank\s*of\s*India\b|\bSBI\b", re.IGNORECASE), "SBI"),
    (re.compile(r"\bICICI\s*Bank\b", re.IGNORECASE), "ICICI"),
    (re.compile(r"\bAxis\s*Bank\b", re.IGNORECASE), "Axis"),
    (re.compile(r"\bKotak\s*Mahindra\b|\bKotak\b", re.IGNORECASE), "Kotak"),
    (re.compile(r"\bPunjab\s*National\s*Bank\b|\bPNB\b", re.IGNORECASE), "PNB"),
    (re.compile(r"\bBank\s*of\s*Baroda\b|\bBOB\b", re.IGNORECASE), "BOB"),
    (re.compile(r"\bCanara\s*Bank\b", re.IGNORECASE), "Canara"),
    (re.compile(r"\bUnion\s*Bank\b", re.IGNORECASE), "Union"),
    (re.compile(r"\bIndusInd\s*Bank\b", re.IGNORECASE), "IndusInd"),
    (re.compile(r"\bYes\s*Bank\b", re.IGNORECASE), "Yes"),
    (re.compile(r"\bIDFC\s*First\b|\bIDFC\b", re.IGNORECASE), "IDFC First"),
    (re.compile(r"\bFederal\s*Bank\b", re.IGNORECASE), "Federal"),
    (re.compile(r"\bRBL\s*Bank\b|\bRatnakar\b", re.IGNORECASE), "RBL"),
    (re.compile(r"\bIDBI\s*Bank\b", re.IGNORECASE), "IDBI"),
    (re.compile(r"\bBank\s*of\s*India\b|\bBOI\b", re.IGNORECASE), "BOI"),
    (re.compile(r"\bIndian\s*Bank\b", re.IGNORECASE), "Indian Bank"),
    (re.compile(r"\bCentral\s*Bank\b", re.IGNORECASE), "Central Bank"),
    (re.compile(r"\bDCB\s*Bank\b", re.IGNORECASE), "DCB"),
    (re.compile(r"\bSouth\s*Indian\s*Bank\b|\bSIB\b", re.IGNORECASE), "SIB"),
]


def detect_bank(first_page_text: str) -> str:
    """Detect the issuing bank from the first page's extracted text.

    Args:
        first_page_text: Full text content of the PDF's first page.

    Returns:
        Canonical bank name string, or ``"Unknown"`` if no match is found.
    """
    if not first_page_text:
        return "Unknown"

    for pattern, bank_name in _BANK_PATTERNS:
        if pattern.search(first_page_text):
            logger.info("Detected bank: %s", bank_name)
            return bank_name

    logger.warning("Could not detect bank from first-page text")
    return "Unknown"


# ── Per-bank pdfplumber table_settings ───────────────────────────────────────
#
# These settings tune pdfplumber's table detection for each bank's typical
# statement layout.  The defaults work reasonably well for most statements;
# bank-specific overrides handle known quirks (e.g. HDFC uses very tight
# vertical lines, SBI sometimes has wider horizontal gaps).
#
# See: https://github.com/jsvine/pdfplumber#extracting-tables

_DEFAULT_TABLE_SETTINGS: dict = {
    "vertical_strategy": "lines_strict",
    "horizontal_strategy": "lines_strict",
    "snap_tolerance": 5,
    "snap_x_tolerance": 5,
    "snap_y_tolerance": 5,
    "join_tolerance": 5,
    "join_x_tolerance": 5,
    "join_y_tolerance": 5,
    "edge_min_length": 10,
    "min_words_vertical": 2,
    "min_words_horizontal": 1,
    "text_tolerance": 3,
    "text_x_tolerance": 3,
    "text_y_tolerance": 3,
}

_BANK_TABLE_SETTINGS: dict[str, dict] = {
    "HDFC": {
        **_DEFAULT_TABLE_SETTINGS,
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
        "snap_tolerance": 4,
    },
    "SBI": {
        **_DEFAULT_TABLE_SETTINGS,
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
        "snap_tolerance": 6,
        "join_tolerance": 6,
    },
    "ICICI": {
        **_DEFAULT_TABLE_SETTINGS,
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
        "snap_tolerance": 5,
    },
    "Axis": {
        **_DEFAULT_TABLE_SETTINGS,
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
        "snap_tolerance": 5,
        "text_tolerance": 4,
    },
    "Kotak": {
        **_DEFAULT_TABLE_SETTINGS,
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
        "snap_tolerance": 5,
    },
}

# Fallback settings for when strict line detection finds nothing.
# Uses text-position-based detection which is more aggressive but noisier.
_FALLBACK_TABLE_SETTINGS: dict = {
    "vertical_strategy": "text",
    "horizontal_strategy": "text",
    "snap_tolerance": 8,
    "snap_x_tolerance": 8,
    "snap_y_tolerance": 8,
    "join_tolerance": 8,
    "text_tolerance": 5,
    "text_x_tolerance": 5,
    "text_y_tolerance": 5,
}


def get_table_settings(bank_name: str) -> dict:
    """Return pdfplumber table_settings tuned for the given bank.

    Falls back to sensible defaults if the bank is not specifically tuned.
    """
    return _BANK_TABLE_SETTINGS.get(bank_name, _DEFAULT_TABLE_SETTINGS).copy()


def get_fallback_table_settings() -> dict:
    """Return looser text-based table_settings for a second extraction attempt."""
    return _FALLBACK_TABLE_SETTINGS.copy()

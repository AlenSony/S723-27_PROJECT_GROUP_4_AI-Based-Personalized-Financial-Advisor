"""
CLI wrapper for the bank statement parser.

Usage:
    python -m app.ml.parser.cli statement.pdf [--password PASS] [--output PATH]
    python -m app.ml.parser.cli statement.pdf --password ABCDE1234F
    python -m app.ml.parser.cli statement.pdf --output app/ml/data/financial_data.csv

If --output is not specified, writes to app/ml/data/financial_data.csv by default.
"""
import argparse
import logging
import os
import sys

from .core import parse_statement

# Default output path: app/ml/data/financial_data.csv (relative to backend/)
_DEFAULT_OUTPUT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "data",
    "financial_data.csv",
)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Command-line arguments (default: sys.argv[1:]).

    Returns:
        Exit code: 0 on success, 1 on error.
    """
    parser = argparse.ArgumentParser(
        prog="statement-parser",
        description=(
            "Parse Indian bank statement PDFs and extract transaction data "
            "into a clean CSV file."
        ),
    )
    parser.add_argument(
        "pdf_path",
        help="Path to the PDF bank statement file.",
    )
    parser.add_argument(
        "--password",
        "-p",
        default=None,
        help=(
            "Decryption password for password-protected PDFs. "
            "For Indian banks, this is typically your PAN number "
            "(e.g. ABCDE1234F) or date of birth (e.g. 01011990)."
        ),
    )
    parser.add_argument(
        "--output",
        "-o",
        default=_DEFAULT_OUTPUT,
        help=(
            "Output CSV file path. "
            "Default: app/ml/data/financial_data.csv"
        ),
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose (DEBUG) logging.",
    )

    args = parser.parse_args(argv)

    # Configure logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        # Parse the statement
        df = parse_statement(args.pdf_path, args.password)

        if df.empty:
            print("\n⚠ No transactions extracted. Check the logs for details.")
            return 1

        # Ensure output directory exists
        output_path = os.path.abspath(args.output)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # Write CSV
        df.to_csv(output_path, index=False)
        print(f"\n✓ Wrote {len(df)} transactions to: {output_path}")
        return 0

    except FileNotFoundError as e:
        print(f"\n✗ {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        logging.debug("Full traceback:", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

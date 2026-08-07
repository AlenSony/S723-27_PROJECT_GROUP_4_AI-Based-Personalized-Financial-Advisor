"""
Bank Statement Parser — public API.

Exports:
    parse_statement: The main entry-point function.
    StatementParser: The parser class for fine-grained control.
"""

from .core import parse_statement, StatementParser

__all__ = ["parse_statement", "StatementParser"]

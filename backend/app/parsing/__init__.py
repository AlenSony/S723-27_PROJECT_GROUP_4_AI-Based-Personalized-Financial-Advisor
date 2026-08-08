"""
Layout-Aware Document Parsing — public API.

Exports:
    parse_document: The main entry-point function.
    ParsedDocument, ParsedPage: Document-level data structures.
    HeadingBlock, ParagraphBlock, TableBlock, ImageBlock: Content block types.
"""

from .layout_parser import (
    parse_document,
    ParsedDocument,
    ParsedPage,
    HeadingBlock,
    ParagraphBlock,
    TableBlock,
    ImageBlock,
)

__all__ = [
    "parse_document",
    "ParsedDocument",
    "ParsedPage",
    "HeadingBlock",
    "ParagraphBlock",
    "TableBlock",
    "ImageBlock",
]

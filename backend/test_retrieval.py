"""Legacy RAG smoke script retained for historical context.

The current assistant uses deterministic database tools, not loan-document
retrieval; there is no ``app.rag`` package or supported RAG API to exercise.
"""

import pytest

pytest.skip(
    "Loan RAG was removed from the documented product scope; current chat uses tools.",
    allow_module_level=True,
)

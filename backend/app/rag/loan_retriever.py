"""
Semantic Retriever for Loan Knowledge Base.

Retrieves top matching loan products and regulatory guidelines from ChromaDB
based on semantic similarity and optional metadata filters.
"""

import logging
from typing import List, Dict, Any, Optional

from app.rag.loan_vector_store import get_loan_collection
from app.rag.loan_ingestor import ingest_loans

logger = logging.getLogger(__name__)


def retrieve_loans(
    query: str,
    n_results: int = 5,
    loan_type: Optional[str] = None,
    max_min_income: Optional[float] = None
) -> List[Dict[str, Any]]:
    """Retrieve top-k relevant loan products or policy documents from ChromaDB.

    Args:
        query: User question or description (e.g. "Personal loan low interest")
        n_results: Number of top documents to retrieve
        loan_type: Optional filter for loan_type (e.g. "personal_loan", "home_loan")
        max_min_income: Optional filter where loan min_income <= user income

    Returns:
        List of dicts with keys: loan_id, bank_name, loan_name, loan_type, interest_rate,
        processing_fee, min_income, max_tenure, eligibility, required_documents,
        prepayment_rules, source_url, last_updated, content, distance, similarity_score
    """
    collection = get_loan_collection()

    # Ensure collection is populated
    if collection.count() == 0:
        logger.info("ChromaDB collection is empty. Auto-running ingestion...")
        ingest_loans()

    # Construct metadata filter
    where_clause = None
    conditions = []
    if loan_type:
        conditions.append({"loan_type": {"$eq": loan_type}})
    
    if len(conditions) == 1:
        where_clause = conditions[0]
    elif len(conditions) > 1:
        where_clause = {"$and": conditions}

    # Query ChromaDB
    results = collection.query(
        query_texts=[query],
        n_results=min(n_results, max(collection.count(), 1)),
        where=where_clause
    )

    retrieved: List[Dict[str, Any]] = []

    if not results or not results["ids"] or not results["ids"][0]:
        return retrieved

    ids = results["ids"][0]
    documents = results["documents"][0] if results.get("documents") else []
    metadatas = results["metadatas"][0] if results.get("metadatas") else []
    distances = results["distances"][0] if results.get("distances") else []

    for i in range(len(ids)):
        meta = metadatas[i] if i < len(metadatas) else {}
        doc_content = documents[i] if i < len(documents) else ""
        dist = distances[i] if i < len(distances) else 1.0

        # Convert L2 distance / cosine distance to normalized similarity score (0.0 to 1.0)
        similarity = max(0.0, min(1.0, 1.0 - (dist / 2.0)))

        item = {
            "loan_id": meta.get("loan_id", ids[i]),
            "bank_name": meta.get("bank_name", "Unknown Bank"),
            "loan_name": meta.get("loan_name", "Loan Product"),
            "loan_type": meta.get("loan_type", "general"),
            "interest_rate": meta.get("interest_rate", "N/A"),
            "processing_fee": meta.get("processing_fee", "N/A"),
            "min_income": float(meta.get("min_income", 0)),
            "max_tenure": meta.get("max_tenure", "N/A"),
            "eligibility": meta.get("eligibility", "N/A"),
            "required_documents": meta.get("required_documents", "N/A"),
            "prepayment_rules": meta.get("prepayment_rules", "N/A"),
            "source_url": meta.get("source_url", ""),
            "last_updated": meta.get("last_updated", ""),
            "content": doc_content,
            "distance": dist,
            "similarity_score": similarity
        }

        # Filter by min_income if specified
        if max_min_income is not None and item["min_income"] > max_min_income:
            continue

        retrieved.append(item)

    return retrieved

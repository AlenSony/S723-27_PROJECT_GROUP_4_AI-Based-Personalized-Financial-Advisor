"""
Loan Product Matching & Deterministic Ranking Service.

Matches vector store loan products with user recommendations and ranks them
using a strict 4-part weighted formula:
  40% Eligibility Score
  30% Affordability Score
  20% Interest Rate Competitiveness
  10% Product Relevance
"""

import re
import logging
from typing import List, Dict, Any

from app.rag.loan_retriever import retrieve_loans

logger = logging.getLogger(__name__)


def extract_min_interest_rate(rate_str: str) -> float:
    """Extract numeric lower bound interest rate from rate string (e.g. '8.50% - 9.65% p.a.' -> 8.50)."""
    if not rate_str or rate_str == "N/A":
        return 10.0  # neutral benchmark

    matches = re.findall(r"(\d+(?:\.\d+)?)", rate_str)
    if matches:
        try:
            return float(matches[0])
        except ValueError:
            pass
    return 10.0


def calculate_interest_competitiveness(rate_str: str) -> float:
    """Calculate 0.0 to 1.0 interest rate competitiveness score. Lower interest rate yields higher score."""
    min_rate = extract_min_interest_rate(rate_str)
    # Benchmark: 7.0% is top score (1.0), 20.0% or higher is lower score (0.10)
    score = 1.0 - ((min_rate - 7.0) / 13.0)
    return round(max(0.10, min(1.0, score)), 2)


class LoanProductMatcher:
    """Matches and ranks loan products for recommendations."""

    @classmethod
    def match_products(
        cls,
        recommendation: Dict[str, Any],
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """Retrieve and rank top-k loan products matching a recommendation.

        Args:
            recommendation: Structured recommendation dict with 'loan_type' and 'evidence'
            top_k: Number of ranked matched products to return (default 5)

        Returns:
            List of top matched loan products sorted by final_rank_score descending.
        """
        loan_type = recommendation.get("loan_type", "personal_loan")
        evidence = recommendation.get("evidence", {})

        eligibility_score = float(evidence.get("loan_eligibility_score", 0.70))
        affordability_score = float(evidence.get("affordability_score", 0.70))
        monthly_income = float(evidence.get("monthly_income", 0))

        # Query vector store for candidates matching loan type
        query = f"Best {loan_type.replace('_', ' ')} products low interest rate eligibility documents"
        candidate_docs = retrieve_loans(
            query=query,
            n_results=10,
            loan_type=loan_type,
            max_min_income=monthly_income if monthly_income > 0 else None
        )

        # If no strict loan_type matches returned, query without strict filter
        if not candidate_docs:
            candidate_docs = retrieve_loans(
                query=f"Loan options for income {monthly_income}",
                n_results=10
            )

        ranked_products: List[Dict[str, Any]] = []

        for doc in candidate_docs:
            interest_rate = doc.get("interest_rate", "N/A")
            interest_competitiveness = calculate_interest_competitiveness(interest_rate)
            product_relevance = float(doc.get("similarity_score", 0.50))

            # Apply 4-part deterministic ranking formula:
            # 40% eligibility score + 30% affordability score + 20% interest rate competitiveness + 10% product relevance
            final_rank_score = round(
                (0.40 * eligibility_score) +
                (0.30 * affordability_score) +
                (0.20 * interest_competitiveness) +
                (0.10 * product_relevance),
                4
            )

            product_entry = {
                "loan_id": doc["loan_id"],
                "bank_name": doc["bank_name"],
                "loan_name": doc["loan_name"],
                "loan_type": doc["loan_type"],
                "interest_rate": doc["interest_rate"],
                "processing_fee": doc["processing_fee"],
                "min_income": doc["min_income"],
                "max_tenure": doc["max_tenure"],
                "eligibility": doc["eligibility"],
                "required_documents": doc["required_documents"],
                "prepayment_rules": doc["prepayment_rules"],
                "source_url": doc["source_url"],
                "last_updated": doc["last_updated"],
                "match_score": final_rank_score,
                "ranking_breakdown": {
                    "eligibility_weight": round(0.40 * eligibility_score, 4),
                    "affordability_weight": round(0.30 * affordability_score, 4),
                    "interest_competitiveness_weight": round(0.20 * interest_competitiveness, 4),
                    "relevance_weight": round(0.10 * product_relevance, 4)
                }
            }

            ranked_products.append(product_entry)

        # Sort descending by final_rank_score
        ranked_products.sort(key=lambda p: p["match_score"], reverse=True)

        return ranked_products[:top_k]

"""
Loan Recommendation Agent.

High-level agent coupling the deterministic Loan Recommendation Engine,
Vector Product Matcher, and RAG Chatbot Service.
"""

from typing import Dict, Any, List, Optional
from bson import ObjectId

from app.ml.affordability import calculate_affordability
from app.ml.emi_calculator import calculate_emi
from app.services.loan_recommendation_engine import LoanRecommendationEngine
from app.services.loan_product_matcher import LoanProductMatcher


class LoanRecommendationAgent:
    """Agent evaluating loan eligibility, matching products, and coupling with Chatbot RAG."""

    def __init__(self):
        self.engine = LoanRecommendationEngine()
        self.matcher = LoanProductMatcher()

    def recommend(
        self,
        monthly_income: float,
        monthly_expenses: float,
        loan_amount: float,
        interest_rate: float,
        tenure_years: int,
        existing_emi: float = 0.0,
        age: Optional[int] = None,
        gender: Optional[str] = None,
        education: Optional[str] = None,
        credit_score: Optional[int] = None,
        loan_type: str = "personal_loan"
    ) -> Dict[str, Any]:
        """Evaluate custom loan parameters for affordability, risk, and matched bank products."""
        affordability = calculate_affordability(
            monthly_income,
            monthly_expenses,
            existing_emi
        )

        emi = calculate_emi(
            loan_amount,
            interest_rate,
            tenure_years
        )

        affordable = emi <= affordability["remaining_emi_capacity"]
        risk = "Low" if affordable else "High"

        # Match bank products from vector store
        dummy_rec = {
            "loan_type": loan_type,
            "monthly_income": monthly_income,
            "loan_amount": loan_amount,
        }
        matched_products = self.matcher.match_products(dummy_rec, top_k=5)

        return {
            "loan_amount": loan_amount,
            "emi": round(emi, 2),
            "affordable": affordable,
            "safe_emi_limit": round(affordability["remaining_emi_capacity"], 2),
            "risk": risk,
            "recommendation": "Recommended" if affordable else "Not Recommended",
            "matched_products": matched_products,
            "user_profile": {
                "age": age,
                "gender": gender,
                "education": education,
                "credit_score": credit_score
            }
        }

    def recommend_for_user(
        self,
        monthly_summaries: List[Dict[str, Any]],
        transactions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Generate structured recommendations and match bank products for a user profile."""
        raw_recs = self.engine.generate_recommendations(monthly_summaries, transactions)

        for rec in raw_recs:
            rec["matched_products"] = self.matcher.match_products(rec, top_k=5)

        return raw_recs

    async def explain_with_rag(
        self,
        user_id: ObjectId | str,
        message: str,
        conversation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Delegate RAG explanation processing to the coupled RAG chatbot service."""
        from app.services.rag_chatbot_service import RAGChatbotService
        return await RAGChatbotService.process_chat_message(
            user_id=user_id,
            message=message,
            conversation_id=conversation_id,
            context=context
        )

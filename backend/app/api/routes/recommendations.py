"""
Recommendations API Endpoint (`GET /recommendations`).

Protected endpoint returning user's deterministic loan recommendations and
top 5 matched loan products via LoanRecommendationAgent.
"""

from typing import List, Dict, Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import get_current_user
from app.models.user import UserOut
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.transactions_repository import get_user_transactions
from app.agents.loan_recommendation_agent import LoanRecommendationAgent

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
agent = LoanRecommendationAgent()


class MatchedProductOut(BaseModel):
    loan_id: str
    bank_name: str
    loan_name: str
    loan_type: str
    interest_rate: str
    processing_fee: str
    min_income: float
    max_tenure: str
    eligibility: str
    required_documents: str
    prepayment_rules: str
    source_url: str
    last_updated: str
    match_score: float


class RecommendationOut(BaseModel):
    id: str
    recommendation_id: str
    loan_type: str
    priority: str
    title: str
    summary: str
    confidence: float
    reasoning: List[str]
    evidence: Dict[str, Any]
    suggested_action: str
    generated_at: str
    matched_products: List[MatchedProductOut] = []


class RecommendationsResponse(BaseModel):
    recommendations: List[RecommendationOut]


@router.get(
    "",
    response_model=RecommendationsResponse,
    summary="Get personalized loan recommendations and matched bank products"
)
async def get_recommendations(current_user: UserOut = Depends(get_current_user)):
    """Retrieve personalized loan recommendations produced by the LoanRecommendationAgent.

    Returns:
        List of recommendations, each including top 5 matched vector store loan products.
    """
    user_id = current_user.id

    monthly_summaries = await get_monthly_summaries(user_id)
    transactions = await get_user_transactions(user_id)

    raw_recs = agent.recommend_for_user(monthly_summaries, transactions)

    formatted_recs: List[RecommendationOut] = []

    for rec in raw_recs:
        matched = rec.get("matched_products", [])
        
        formatted_recs.append(
            RecommendationOut(
                id=rec["id"],
                recommendation_id=rec["recommendation_id"],
                loan_type=rec["loan_type"],
                priority=rec["priority"],
                title=rec["title"],
                summary=rec["summary"],
                confidence=rec["confidence"],
                reasoning=rec["reasoning"],
                evidence=rec["evidence"],
                suggested_action=rec["suggested_action"],
                generated_at=rec["generated_at"],
                matched_products=[MatchedProductOut(**p) for p in matched]
            )
        )

    return RecommendationsResponse(recommendations=formatted_recs)

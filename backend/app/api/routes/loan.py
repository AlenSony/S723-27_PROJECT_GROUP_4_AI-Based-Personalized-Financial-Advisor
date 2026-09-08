from fastapi import APIRouter
from app.models.loan import LoanRequest
from app.agents.loan_recommendation_agent import LoanRecommendationAgent

router = APIRouter(prefix="/loan", tags=["loan"])

agent = LoanRecommendationAgent()


@router.post("/recommend")
async def recommend_loan(data: LoanRequest):

    result = agent.recommend(
        monthly_income=data.monthly_income,
        monthly_expenses=data.monthly_expenses,
        loan_amount=data.loan_amount,
        interest_rate=data.interest_rate,
        tenure_years=data.tenure_years,
        existing_emi=data.existing_emi,

        age=data.age,
        gender=data.gender,
        education=data.education,
        credit_score=data.credit_score,
    )

    return result
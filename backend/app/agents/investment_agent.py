"""Advisor-chat entry point for the shared personalized investment workflow."""
from app.services.personalized_recommendations_service import get_personalized_recommendations


async def run_investment_agent(user_id: str) -> dict:
    """Use the same profile guards, market snapshot and cache as the API."""
    return await get_personalized_recommendations(user_id)

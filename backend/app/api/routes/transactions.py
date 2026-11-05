"""
Transaction endpoints - includes the categorization endpoint that wraps
ExpenseCategorizer for use by the Flutter app and by other agents in the graph.
"""
from fastapi import APIRouter
from pydantic import BaseModel

from app.ml.categorizer import ExpenseCategorizer

router = APIRouter(prefix="/transactions", tags=["transactions"])

# Loaded once at import time, not per-request - the model file read is the
# expensive part, inference itself is cheap.
_categorizer = ExpenseCategorizer()


class CategorizeRequest(BaseModel):
    description: str


class CategorizeResponse(BaseModel):
    category: str | None
    spend_type: str | None = None
    source: str          # "rule" | "ml" | "needs_llm_fallback"
    confidence: float
    normalized_text: str
    ml_best_guess: str | None = None


class CorrectionRequest(BaseModel):
    description: str
    corrected_category: str


@router.post("/categorize", response_model=CategorizeResponse)
def categorize_transaction(payload: CategorizeRequest):
    """
    Categorizes a single transaction. If source == "needs_llm_fallback",
    the caller (orchestrator agent) should route this to the LLM few-shot
    fallback rather than showing an uncategorized transaction to the user.
    """
    result = _categorizer.categorize(payload.description)
    return CategorizeResponse(**result)


@router.post("/categorize/correct")
def submit_correction(payload: CorrectionRequest):
    """
    Records a user's manual category correction. In the full implementation
    this should:
      1. Store the (description, corrected_category) pair in the database
      2. Periodically retrain the ML classifier on accumulated corrections
      3. If the merchant is common/recognizable, consider promoting it to
         app/ml/rules.py as a permanent rule
    This stub only demonstrates the endpoint contract.
    """
    # TODO: persist to DB (transactions_corrections table) and queue for retraining
    return {"status": "recorded", "description": payload.description, "category": payload.corrected_category}

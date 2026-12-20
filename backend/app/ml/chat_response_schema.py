import logging
from typing import TypedDict, List, Optional, Any, Dict, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.agents.loan_based_recommendation_agent.scheme_catalogue import CatalogueScheme, LoanSchemeComparison

logger = logging.getLogger(__name__)

class KeyFigureModel(BaseModel):
    label: str
    value: str
    source_tool: str

class StructuredResponseModel(BaseModel):
    summary: str
    key_figures: List[KeyFigureModel] = Field(default_factory=list)
    suggested_actions: List[str] = Field(default_factory=list)
    follow_up_questions: List[str] = Field(default_factory=list)
    disclaimer_required: bool = True
    insufficient_data_note: Optional[str] = None
    schemes: Optional[List[Dict[str, Any]]] = None


class StockComparisonAttachment(BaseModel):
    symbols: List[str] = Field(min_length=2, max_length=3)
    period: Literal["1mo", "3mo", "6mo", "1y", "5y"] = "3mo"


class LoanScenarioAttachment(BaseModel):
    loan_amount: float = Field(ge=1, le=10_000_000_000)
    annual_interest_rate: float = Field(ge=0, le=100)
    tenure_months: int = Field(ge=1, le=480)
    catalogue: List[CatalogueScheme] = Field(default_factory=list)


class LoanOptionsAttachment(BaseModel):
    available_schemes: List[LoanSchemeComparison] = Field(default_factory=list)
    loan_amount: Optional[float] = None
    tenure_months: Optional[int] = None
    verdict: str
    message: str
    disclaimer: str = ""


class FundAction(BaseModel):
    kind: Literal["compare", "sip", "monitor", "plan"]
    codes: list[int] = Field(default_factory=list, max_length=4)
    months: Literal[12, 36, 60] = 36
    monthly_sip: int = Field(default=5000, ge=1, le=100_000_000)
    split: list[int] | None = Field(default=None, max_length=4)


class SipScenarioAction(BaseModel):
    """Only simulator inputs travel with a turn. The chart recomputes its points."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    kind: Literal["scenario"] = "scenario"
    from_funds: bool
    goal_name: str = Field(min_length=1, max_length=80)
    monthly_sip: int = Field(ge=1, le=100_000_000, strict=True)
    months: int = Field(ge=1, le=600, strict=True)
    initial_amount: float = Field(ge=0, le=1_000_000_000)
    annual_income_growth_pct: float = Field(ge=0, le=30)
    rates: list[float] = Field(min_length=3, max_length=3)
    inflation_pct: float = Field(ge=0, le=30)
    target_amount: float | None = Field(default=None, gt=0, le=10_000_000_000)
    target_is_today: bool = False

    @field_validator("rates")
    @classmethod
    def ordered(cls, rates):
        if not -20 <= rates[0] <= rates[1] <= rates[2] <= 30:
            raise ValueError("Invalid annual return scenarios")
        return rates


class ChatStructuredResponseModel(StructuredResponseModel):
    """API response, including attachments supplied by server-side workflows."""

    stock_comparison: Optional[StockComparisonAttachment] = None
    fund_action: FundAction | SipScenarioAction | None = None
    loan_scenario: Optional[LoanScenarioAttachment] = None
    loan_options: Optional[LoanOptionsAttachment] = None

class KeyFigure(TypedDict):
    label: str
    value: str
    source_tool: str

class ChatResponseStructure(TypedDict):
    summary: str
    key_figures: List[KeyFigure]
    suggested_actions: List[str]
    follow_up_questions: List[str]
    disclaimer_required: bool
    insufficient_data_note: Optional[str]
    schemes: Optional[List[Dict[str, Any]]]

def get_minimal_safe_structure(reason: str = "I couldn't process that clearly - could you rephrase?") -> ChatResponseStructure:
    """Returns a minimal safe structure when parsing fails."""
    return {
        "summary": reason,
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": [],
        "disclaimer_required": False,
        "insufficient_data_note": None,
        "schemes": None
    }


def build_no_data_response(
    month: Optional[str] = None,
    latest_data_month: Optional[str] = None,
    category: Optional[str] = None,
    follow_ups: Optional[List[str]] = None,
) -> ChatResponseStructure:
    """Return a descriptive, helpful error structure when transactions are missing."""
    from app.ml.intent_router import format_month_label

    if category and month:
        summary = (
            f"I couldn't find any transactions for '{category}' in {format_month_label(month)}."
        )
    elif month and latest_data_month and month != latest_data_month:
        summary = (
            f"I don't have transaction data for {format_month_label(month)}. "
            f"Your latest available data is from {format_month_label(latest_data_month)}."
        )
    elif month:
        summary = f"No transaction data found for {format_month_label(month)}."
    elif latest_data_month:
        summary = f"Your latest available transaction data is from {format_month_label(latest_data_month)}."
    else:
        summary = "No transaction data found for your account yet."

    note = "No transaction data available for the requested period."

    return {
        "summary": summary,
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": follow_ups or [],
        "disclaimer_required": False,
        "insufficient_data_note": note,
        "schemes": None,
    }


def build_clarification_response(
    prompt: str,
    follow_ups: Optional[List[str]] = None,
) -> ChatResponseStructure:
    """Return a response prompting the user to clarify with helpful suggestion chips."""
    return {
        "summary": prompt,
        "key_figures": [],
        "suggested_actions": [],
        "follow_up_questions": follow_ups or [],
        "disclaimer_required": False,
        "insufficient_data_note": None,
        "schemes": None,
    }


def validate_chat_response(
    parsed: Dict[str, Any],
    tool_calls_used: List[str]
) -> ChatResponseStructure:
    """Validate and sanitize a parsed LLM JSON response.
    
    Drops hallucinated key_figures that cite tools not actually used this turn.
    Truncates lists to reasonable limits.
    Provides safe defaults for missing fields.
    """
    
    # -- summary --------------------------------------------------------------
    summary = str(parsed.get("summary", "I couldn't process that clearly - could you rephrase?"))
    if not summary.strip():
        summary = "I couldn't process that clearly - could you rephrase?"
        
    # -- key_figures ----------------------------------------------------------
    raw_key_figures = parsed.get("key_figures", [])
    valid_key_figures = []
    
    if isinstance(raw_key_figures, list):
        for kf in raw_key_figures:
            if isinstance(kf, dict):
                source_tool = str(kf.get("source_tool", ""))
                label = str(kf.get("label", ""))
                value = str(kf.get("value", ""))
                
                if source_tool not in tool_calls_used:
                    logger.warning(
                        "Dropped hallucinated key_figure '%s': cited source_tool '%s' "
                        "was not called this turn.", label, source_tool
                    )
                else:
                    valid_key_figures.append({
                        "label": label,
                        "value": value,
                        "source_tool": source_tool
                    })
    
    # -- suggested_actions ----------------------------------------------------
    raw_actions = parsed.get("suggested_actions", [])
    valid_actions = []
    if isinstance(raw_actions, list):
        valid_actions = [str(a) for a in raw_actions if isinstance(a, str)][:3]
        
    # -- follow_up_questions --------------------------------------------------
    raw_questions = parsed.get("follow_up_questions", [])
    valid_questions = []
    if isinstance(raw_questions, list):
        valid_questions = [str(q) for q in raw_questions if isinstance(q, str)][:3]
        
    # -- disclaimer_required --------------------------------------------------
    disclaimer_required = parsed.get("disclaimer_required")
    if not isinstance(disclaimer_required, bool):
        # Default to true if missing or malformed (safer)
        disclaimer_required = True
        
    # -- insufficient_data_note -----------------------------------------------
    insufficient_data_note = parsed.get("insufficient_data_note")
    if insufficient_data_note is not None:
        insufficient_data_note = str(insufficient_data_note)
        
    return {
        "summary": summary,
        "key_figures": valid_key_figures,
        "suggested_actions": valid_actions,
        "follow_up_questions": valid_questions,
        "disclaimer_required": disclaimer_required,
        "insufficient_data_note": insufficient_data_note,
        "schemes": parsed.get("schemes")
    }

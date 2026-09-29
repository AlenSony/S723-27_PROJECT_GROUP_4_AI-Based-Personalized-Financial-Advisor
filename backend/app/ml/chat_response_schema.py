import logging
from typing import TypedDict, List, Optional, Any, Dict
from pydantic import BaseModel, Field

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

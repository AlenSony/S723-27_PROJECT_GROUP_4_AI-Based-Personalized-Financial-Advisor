from typing import Optional
from pydantic import BaseModel

class Category(BaseModel):
    name: str
    spend_type: str  # "discretionary" or "non_discretionary"
    financial_role: Optional[str] = None

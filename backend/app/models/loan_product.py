"""
Pydantic models for Loan Products.

NOTE: The `loan_products` collection is designed strictly for RAG retrieval.
It must NEVER be written to or directly modified by the LLM. It serves as a 
read-only factual knowledge base updated asynchronously by ingestion adapters.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class LoanType(str, Enum):
    PERSONAL = "personal"
    HOME = "home"
    AUTO = "auto"
    EDUCATION = "education"
    BUSINESS = "business"
    GOLD = "gold"
    OTHER = "other"


class RateType(str, Enum):
    FIXED = "fixed"
    FLOATING = "floating"
    HYBRID = "hybrid"


class LoanProduct(BaseModel):
    """
    Canonical schema for one loan product document, covering fields common across 
    banks plus room for bank-specific extras via the `extra='allow'` config.
    """
    product_id: str
    bank_code: str
    bank_name: str
    
    loan_type: LoanType
    
    interest_rate_min: Optional[float] = None
    interest_rate_max: Optional[float] = None
    rate_type: Optional[RateType] = None
    
    tenure_min_months: Optional[int] = None
    tenure_max_months: Optional[int] = None
    
    loan_amount_min: Optional[float] = None
    loan_amount_max: Optional[float] = None
    
    processing_fee_description: Optional[str] = None
    eligibility_summary: Optional[str] = None
    foir_or_emi_notes: Optional[str] = None
    special_conditions: Optional[str] = None
    
    source_url: Optional[str] = None
    
    last_verified_at: datetime
    ingested_at: datetime
    
    raw_source_snapshot: Optional[str] = Field(
        default=None, 
        description="Untouched raw text/JSON this record was derived from. For audit and debugging only."
    )
    
    is_stale: bool = Field(
        default=False, 
        description="True if last_verified_at is older than STALENESS_THRESHOLD_DAYS (e.g. 30)"
    )
    
    embedding_text: Optional[str] = Field(
        default=None, 
        description="The flattened text representation used to generate the vector embedding."
    )
    
    embedding: Optional[List[float]] = Field(
        default=None, 
        description="Vector embedding. Indexing to be set up separately for vector search."
    )

    model_config = ConfigDict(
        extra="allow",  # Allows storing bank-specific extra fields
        use_enum_values=True
    )


class IngestionStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class IngestionTrigger(str, Enum):
    SCHEDULED = "scheduled"
    MANUAL = "manual"


class IngestionRun(BaseModel):
    """
    Audit trail for ingestion adapter runs.
    """
    bank_code: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    status: IngestionStatus
    
    products_upserted: int = 0
    products_failed: int = 0
    
    error_detail: Optional[str] = None
    triggered_by: IngestionTrigger

    model_config = ConfigDict(
        use_enum_values=True
    )

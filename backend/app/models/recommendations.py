"""
Pydantic models for the Personalized Investment Recommendations module.

These models form the contract between the recommendation engine, the API
layer, and the Flutter frontend.  All optional fields use Dart-compatible
nullable types — never coerced to zero.

Mirrors the output shape of ``recommendation_engine.generate_recommendations()``.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Surplus info ────────────────────────────────────────────────────────────

class SurplusInfo(BaseModel):
    """Investable surplus calculation result."""
    monthly_surplus: float
    emergency_fund_status: str  # "adequate" | "inadequate" | "unknown"
    emergency_months_covered: Optional[float] = None
    sufficient_data: bool
    constraints_applied: List[str] = Field(default_factory=list)


# ── Regime info ─────────────────────────────────────────────────────────────

class RegimeInfo(BaseModel):
    """Market regime classification result."""
    regime: str  # "Bull" | "Bear" | "Sideways" | "Volatile" | "Uncertain"
    confidence: str  # "high" | "moderate" | "none"
    description: str


# ── Allocation ──────────────────────────────────────────────────────────────

class AllocationBucket(BaseModel):
    """A single asset-class allocation entry."""
    asset_class: str
    weight_pct: float
    monthly_amount: float
    rationale: str
    description: str = ""


class AllocationInfo(BaseModel):
    """Portfolio allocation result."""
    allocations: List[AllocationBucket] = Field(default_factory=list)
    total_monthly: float
    regime_used: str
    risk_category_used: str
    constraints: List[str] = Field(default_factory=list)


# ── Recommendation candidate ───────────────────────────────────────────────

class RecommendationCandidate(BaseModel):
    """A single ranked recommendation entry."""
    rank: int
    symbol: str
    name: str
    personalized_score: float
    opportunity_score: Optional[float] = None
    suitability_status: str  # "suitable" | "caution" | "unsuitable" | "unavailable"
    suitability_notes: List[str] = Field(default_factory=list)
    asset_class_bucket: str
    allocation_for_bucket_pct: float
    key_signals: List[str] = Field(default_factory=list)
    risk_level: str = "unavailable"
    sector: Optional[str] = None
    latest_price: Optional[float] = None
    price_change_pct: Optional[float] = None


# ── Non-equity guidance ─────────────────────────────────────────────────────

class NonEquityGuidance(BaseModel):
    """General guidance for non-equity asset classes (Debt, Gold)."""
    asset_class: str
    monthly_amount: float
    weight_pct: float
    description: str
    rationale: str = ""


# ── Framing info ────────────────────────────────────────────────────────────

class FramingInfo(BaseModel):
    """Risk-aware framing guidance for narrative tone."""
    framing_hint: str
    risk_category_used: str
    risk_profile_available: bool = False


# ── Top-level response ──────────────────────────────────────────────────────

class PersonalizedRecommendationResponse(BaseModel):
    """Complete personalized recommendation response.

    Returned by ``GET /market-analysis/recommendations``.
    """
    user_id: str
    surplus: SurplusInfo
    regime: RegimeInfo
    allocation: AllocationInfo
    recommendations: List[RecommendationCandidate] = Field(default_factory=list)
    non_equity_guidance: List[NonEquityGuidance] = Field(default_factory=list)
    framing: FramingInfo
    narrative: str = ""
    disclaimer: str = ""
    warnings: List[str] = Field(default_factory=list)
    generated_at: Optional[str] = None
    scan_completed_at: Optional[str] = None
    is_demo_mode: bool = False
    is_stale: bool = False
    has_risk_profile: bool = False
    risk_category_used: str = "Moderate"

"""
Pydantic models for the Investment Analysis & Stock Discovery module.

These models form the contract between the analysis engine, the API layer,
and the Flutter frontend.  All optional fields that represent unavailable data
must be typed ``Optional[X] = None`` — never coerced to zero.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Enumerations ────────────────────────────────────────────────────────────

class RiskLevel(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"
    UNAVAILABLE = "unavailable"


class DataQuality(str, Enum):
    GOOD = "good"
    PARTIAL = "partial"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


class ScanStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class SortField(str, Enum):
    OPPORTUNITY_SCORE = "opportunity_score"
    PRICE_CHANGE_PCT = "price_change_pct"
    VOLATILITY = "volatility"
    SYMBOL = "symbol"


# ── Market data primitives ──────────────────────────────────────────────────

class PriceObservation(BaseModel):
    """A single historical price data point."""
    date: str  # ISO 8601 date string YYYY-MM-DD
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: float
    volume: Optional[int] = None
    adjusted_close: Optional[float] = None


class FundamentalsData(BaseModel):
    """Fundamental financial metrics. All fields optional — missing ≠ zero."""
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    dividend_yield: Optional[float] = None          # as decimal, e.g. 0.025 = 2.5%
    debt_to_equity: Optional[float] = None
    market_cap: Optional[float] = None              # in reporting currency
    revenue_growth_yoy: Optional[float] = None      # as decimal
    earnings_growth_yoy: Optional[float] = None     # as decimal
    sector: Optional[str] = None
    industry: Optional[str] = None
    data_date: Optional[str] = None                 # when fundamentals were sourced
    source: Optional[str] = None


class TechnicalIndicators(BaseModel):
    """Technical analysis indicators computed from validated price history."""
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    rsi_14: Optional[float] = None
    price_change_1m_pct: Optional[float] = None
    price_change_3m_pct: Optional[float] = None
    price_change_6m_pct: Optional[float] = None
    price_change_1y_pct: Optional[float] = None
    volatility_30d_annualised: Optional[float] = None
    drawdown_52w_pct: Optional[float] = None
    above_sma_20: Optional[bool] = None
    above_sma_50: Optional[bool] = None
    above_sma_200: Optional[bool] = None
    observations_used: int = 0
    computed_at: Optional[datetime] = None


class ScoreComponent(BaseModel):
    """A single component of the opportunity score, with evidence."""
    name: str
    value: Optional[float] = None          # normalised 0–1 contribution
    raw_value: Optional[float] = None      # original metric value
    weight: float                          # configured weight in scoring model
    direction: str                         # "higher_is_better" | "lower_is_better" | "neutral"
    description: str


class ScoreBreakdown(BaseModel):
    """Detailed opportunity score with component evidence."""
    total_score: Optional[float] = None        # 0–100 scale
    components: List[ScoreComponent] = Field(default_factory=list)
    model_version: str = "v1.0"
    sufficient_data: bool = False
    missing_inputs: List[str] = Field(default_factory=list)
    computed_at: Optional[datetime] = None


# ── Candidate models ────────────────────────────────────────────────────────

class CandidateSummary(BaseModel):
    """Compact stock candidate card data for the discovery list."""
    symbol: str
    name: str
    exchange: str
    currency: str = "INR"
    latest_price: Optional[float] = None
    price_change_pct: Optional[float] = None    # over the identified period
    price_change_period: Optional[str] = None   # e.g. "1M", "1D"
    opportunity_score: Optional[float] = None   # 0–100, None if insufficient data
    risk_level: RiskLevel = RiskLevel.UNAVAILABLE
    sector: Optional[str] = None
    bucket: Optional[str] = None
    pe_ratio: Optional[float] = None
    dividend_yield: Optional[float] = None
    market_cap: Optional[float] = None
    above_sma_200: Optional[bool] = None
    key_signals: List[str] = Field(default_factory=list)   # short human-readable bullet points
    warnings: List[str] = Field(default_factory=list)
    data_quality_reasons: List[str] = Field(default_factory=list)
    data_quality: DataQuality = DataQuality.UNAVAILABLE
    is_stale: bool = False
    last_updated: Optional[datetime] = None
    data_timestamp: Optional[datetime] = None   # when the price data was captured

class TickerAnalysis(BaseModel):
    """Full analysis for a single ticker, used on the detail page."""
    symbol: str
    name: str
    exchange: str
    currency: str = "INR"

    # Price
    latest_price: Optional[float] = None
    price_change_abs: Optional[float] = None
    price_change_pct: Optional[float] = None
    price_change_period: Optional[str] = None
    data_timestamp: Optional[datetime] = None
    data_source: Optional[str] = None

    # Risk classification
    risk_level: RiskLevel = RiskLevel.UNAVAILABLE

    # Technical
    technicals: Optional[TechnicalIndicators] = None

    # Fundamentals
    fundamentals: Optional[FundamentalsData] = None

    # Scoring
    score: ScoreBreakdown

    # Analysis narrative
    opportunity_summary: Optional[str] = None
    supporting_evidence: List[str] = Field(default_factory=list)
    counter_evidence: List[str] = Field(default_factory=list)
    key_risks: List[str] = Field(default_factory=list)
    data_quality_warnings: List[str] = Field(default_factory=list)
    data_quality_reasons: List[str] = Field(default_factory=list)
    
    # Suitability (only populated when risk profile is available)
    suitability_status: str = "unavailable"  # "unavailable" | "assessed" | "not_applicable"
    suitability_notes: List[str] = Field(default_factory=list)

    # Provenance
    data_quality: DataQuality = DataQuality.UNAVAILABLE
    is_stale: bool = False
    scan_id: Optional[str] = None
    analysis_timestamp: Optional[datetime] = None


class PriceHistoryResponse(BaseModel):
    """Historical price series for a given symbol and period."""
    symbol: str
    currency: str
    period: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    observations: List[PriceObservation] = Field(default_factory=list)
    data_source: Optional[str] = None
    is_adjusted: bool = False
    data_quality: DataQuality = DataQuality.UNAVAILABLE
    warnings: List[str] = Field(default_factory=list)
    fetched_at: Optional[datetime] = None


# ── Market overview ─────────────────────────────────────────────────────────

class BenchmarkInfo(BaseModel):
    """Latest benchmark snapshot."""
    symbol: str
    name: str
    latest_value: Optional[float] = None
    change_pct: Optional[float] = None
    change_period: Optional[str] = None
    data_timestamp: Optional[datetime] = None
    currency: str = "INR"


class MarketOverview(BaseModel):
    """Top-level market overview returned by GET /market-analysis/overview."""
    benchmark: Optional[BenchmarkInfo] = None
    market_regime: Optional[str] = None           # None means not implemented
    market_regime_available: bool = False
    candidates_analyzed: int = 0
    candidates_with_scores: int = 0
    last_scan_at: Optional[datetime] = None
    scan_status: ScanStatus = ScanStatus.IDLE
    data_freshness: DataQuality = DataQuality.UNAVAILABLE
    warnings: List[str] = Field(default_factory=list)
    is_demo_mode: bool = False


# ── API Request / Response wrappers ────────────────────────────────────────

class CandidateListResponse(BaseModel):
    """Paginated list of candidates returned by GET /market-analysis/candidates."""
    candidates: List[CandidateSummary]
    total: int
    offset: int
    limit: int
    scan_id: Optional[str] = None
    generated_at: Optional[datetime] = None
    warnings: List[str] = Field(default_factory=list)
    is_demo_mode: bool = False


class WatchlistResponse(BaseModel):
    stocks: List[CandidateSummary] = Field(default_factory=list)
    is_demo_mode: bool = False


class CompareRequest(BaseModel):
    """Request body for POST /market-analysis/compare."""
    symbols: List[str] = Field(
        ...,
        min_length=2,
        max_length=3,
        description="2–3 ticker symbols to compare (must be in the supported universe)",
    )


class ComparisonField(BaseModel):
    """One comparable field across multiple tickers."""
    field_name: str
    label: str
    unit: Optional[str] = None      # e.g. "%" or "INR"
    values: Dict[str, Optional[Any]]   # symbol → value (None = unavailable)


class CompareResponse(BaseModel):
    """Comparison table for 2–3 tickers."""
    symbols: List[str]
    period: str
    fields: List[ComparisonField]
    warnings: List[str] = Field(default_factory=list)
    generated_at: Optional[datetime] = None


class ScanStatusResponse(BaseModel):
    """Scan status and metadata."""
    scan_id: Optional[str] = None
    status: ScanStatus = ScanStatus.IDLE
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    candidates_attempted: int = 0
    candidates_succeeded: int = 0
    candidates_failed: int = 0
    is_demo_mode: bool = False
    warnings: List[str] = Field(default_factory=list)

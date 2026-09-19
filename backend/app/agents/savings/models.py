"""
Pydantic models for the Savings Recommender.

``Opportunity`` is the output of every detector — a single, evidence-backed
recommendation with deterministic figures.  ``SavingsResult`` wraps the
ranked list and provides the aggregate total.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


OpportunityType = Literal[
    "subscription",
    "overspend",
    "fee",
    "idle_cash",
    "leakage",
    "repeat_anomaly",
]


class Opportunity(BaseModel):
    """A single savings opportunity produced by a deterministic detector."""

    type: OpportunityType
    category: str
    title: str
    monthly_saving: float = Field(
        ..., ge=0, description="Estimated monthly saving in INR",
    )
    confidence: float = Field(
        ..., ge=0, le=1, description="Detector confidence (0–1)",
    )
    ease: float = Field(
        ..., ge=0, le=1, description="How easy it is to act on (0–1)",
    )
    evidence: list[str] = Field(
        default_factory=list,
        description="Transaction IDs supporting this opportunity",
    )
    action: str = Field(
        ..., description="Short deterministic action text",
    )
    meta: dict[str, Any] = Field(
        default_factory=dict,
        description="Detector-specific details",
    )

    # Computed at ranking time, not by detectors.
    priority: float = Field(
        default=0.0,
        description="Ranking score = monthly_saving × confidence × ease (set by ranker)",
    )
    fingerprint: str = Field(
        default="",
        description="Stable identifier: type + category + merchant/payee (set by ranker)",
    )


class SavingsResult(BaseModel):
    """Ranked list of savings opportunities with aggregate totals."""

    opportunities: list[Opportunity]
    total_monthly_saving: float = Field(
        ..., ge=0, description="Sum of monthly_saving across returned opportunities (INR)",
    )
    month: str = Field(
        ..., description="Target month analysed (YYYY-MM)",
    )


class ExplainedSavingsResult(BaseModel):
    """SavingsResult augmented with LLM-generated explanation."""

    opportunities: list[Opportunity]
    total_monthly_saving: float
    month: str
    explanation: str = Field(
        default="",
        description="Plain-language explanation and action plan from the LLM",
    )
    explanation_source: str = Field(
        default="template",
        description="'llm' if LLM-generated, 'template' if deterministic fallback",
    )

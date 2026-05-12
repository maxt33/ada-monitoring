"""Strict JSON-oriented models for GoTurn / maxt33 monitoring analysis."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class TimeRange(BaseModel):
    """Inclusive-ish window; stored as JSON on analyses.time_range."""

    start: datetime
    end: datetime


class AnalysisFocus(str, Enum):
    all = "all"
    product = "product"
    code = "code"
    business = "business"


class AnalysisDepth(str, Enum):
    quick = "quick"
    standard = "standard"
    deep = "deep"


Severity = Literal["info", "low", "medium", "high", "critical"]
ImpactLevel = Literal["low", "medium", "high"]
EffortSize = Literal["S", "M", "L", "XL"]
Confidence = Literal["low", "medium", "high"]
FindingStatus = Literal["open", "resolved", "dismissed"]


class Finding(BaseModel):
    """
    findings[] entry — id uses F-NNN style (assigned by recommendation engine).
    """

    id: str = Field(..., description="Stable display id, e.g. F-001")
    category: Literal["product", "code", "business", "meta"]
    severity: Severity
    title: str
    evidence: str
    impact: ImpactLevel
    recommendation: str
    effort: EffortSize
    data_sources: list[str] = Field(default_factory=list)
    confidence: Confidence = "medium"


class RankedAction(BaseModel):
    """Ranked prioritized action from merged findings."""

    rank: int
    title: str
    rationale: str
    finding_ids: list[str]
    impact_score: float = Field(ge=0.0)
    effort_score: float = Field(ge=0.1, description="Numeric effort; larger = harder")
    score: float = Field(description="impact_score * (1/effort_score)")


class AntiRecommendation(BaseModel):
    """What *not* to do this week — avoids thrash / false positives."""

    title: str
    rationale: str
    risk: str


class AnalysisRecord(BaseModel):
    """Full persisted analysis shape returned by GET endpoints."""

    analysis_id: UUID
    project_slug: str
    time_range: TimeRange
    focus: AnalysisFocus
    depth: AnalysisDepth
    findings: list[Finding]
    summary: str
    top_3_actions: list[RankedAction]
    anti_recommendations: list[AntiRecommendation]
    created_at: datetime
    cost_cents: int = 0


class AnalyzeRequest(BaseModel):
    time_range: TimeRange
    focus: AnalysisFocus = AnalysisFocus.all
    depth: AnalysisDepth = AnalysisDepth.standard


class ResolveFindingBody(BaseModel):
    status: Literal["resolved", "dismissed"]


def effort_to_numeric(effort: EffortSize) -> float:
    return {"S": 1.0, "M": 2.0, "L": 3.0, "XL": 4.0}[effort]


def impact_to_numeric(impact: ImpactLevel) -> float:
    return {"low": 1.0, "medium": 2.0, "high": 4.0}[impact]

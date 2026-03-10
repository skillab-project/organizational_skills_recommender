"""
Pydantic request/response schemas matching the UI contract
(GapCompetition.js ↔ Skillab-Tracker API).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ── Competitor CRUD ──────────────────────────────────────────────────────

class CompetitorCreateIn(BaseModel):
    user_organization_id: int
    competitor_organization_id: int
    sector: Optional[str] = None
    region: Optional[str] = None
    priority: int = Field(default=3, ge=1, le=5)
    notes: Optional[str] = None


class CompetitorUpdateIn(BaseModel):
    sector: Optional[str] = None
    region: Optional[str] = None
    priority: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = None


class CompetitorRecommendationIn(BaseModel):
    user_organization_id: int
    sector: Optional[str] = None
    region: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=50)


# ── Analysis Task ────────────────────────────────────────────────────────

class AnalysisParameters(BaseModel):
    n_skills: int = Field(default=20, ge=5, le=50)
    company_size: int = Field(default=15, ge=5, le=100)
    n_occupations: int = Field(default=10, ge=5, le=30)
    visualizations: List[str] = Field(default=["histogram", "radar", "bubble"])


class AnalysisStartIn(BaseModel):
    user_organization_id: int
    competitor_organization_ids: List[int]
    sector_filter: Optional[str] = None
    region_filter: Optional[str] = None
    parameters: Optional[AnalysisParameters] = None


class TaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
    user_organization_id: int
    competitor_count: int


class TaskStatus(BaseModel):
    task_id: str
    status: str  # PENDING | RUNNING | SUCCESS | FAILURE
    analysis_type: str
    progress: Optional[float] = None
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class TaskResults(BaseModel):
    task_id: str
    status: str
    analysis_type: str
    competitor_count: int = 0
    total_skills_analyzed: int = 0
    total_jobs_analyzed: int = 0
    result_data: Dict[str, Any] = {}
    visualization_data: Dict[str, Any] = {}
    created_at: Optional[str] = None

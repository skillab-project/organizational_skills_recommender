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


# ── Recruitment Strategies (Epic #12 / US #25) ─────────────────────────


class EmployeeSkillIn(BaseModel):
    skill_id: Optional[str] = None
    skill_label: str
    proficiency: float = Field(ge=1, le=5)


class EmployeeProfileIn(BaseModel):
    employee_id: str
    full_name: str
    department: str
    skills: List[EmployeeSkillIn] = Field(default_factory=list)


class EmployeesUploadIn(BaseModel):
    company_id: str
    employees: List[EmployeeProfileIn] = Field(default_factory=list)


class EmployeesUploadOut(BaseModel):
    dataset_id: str
    company_id: str
    employees_count: int
    departments: List[str]


class ObjectiveExtractionIn(BaseModel):
    company_objective: str
    department_objectives: Dict[str, str] = Field(default_factory=dict)
    candidate_skill_labels: Optional[List[str]] = None
    max_skills: int = Field(default=25, ge=5, le=100)


class ObjectiveSkillOut(BaseModel):
    skill_label: str
    inferred_importance: float
    esco_skill_id: Optional[str] = None


class ObjectiveExtractionOut(BaseModel):
    company_skills: List[ObjectiveSkillOut]
    department_skills: Dict[str, List[ObjectiveSkillOut]]


class TimeWindowIn(BaseModel):
    from_date: Optional[str] = None
    to_date: Optional[str] = None


class RecruitmentRunIn(BaseModel):
    company_id: str
    dataset_id: Optional[str] = None
    employees: Optional[List[EmployeeProfileIn]] = None
    company_objective: str
    department_objectives: Dict[str, str] = Field(default_factory=dict)
    target_openings: int = Field(default=0, ge=0)
    internal_similarity_threshold: float = Field(default=0.65, ge=0, le=1)
    objective_skill_weights: Dict[str, float] = Field(default_factory=dict)
    employee_skill_weights: Dict[str, float] = Field(default_factory=dict)
    time_window: Optional[TimeWindowIn] = None
    supply_source: Optional[str] = None


class RecruitmentRunOut(BaseModel):
    session_id: str
    status: str
    internal_candidates_count: int
    remaining_openings: int


class CandidateDecisionIn(BaseModel):
    employee_id: str
    decision: str = Field(description="approved|rejected|needs_info|interview_scheduled")
    comments: Optional[str] = None


class InterviewLogIn(BaseModel):
    employee_id: str
    interviewer: str
    summary: str
    score: Optional[float] = Field(default=None, ge=1, le=5)


class HRReviewUpdateIn(BaseModel):
    decisions: List[CandidateDecisionIn] = Field(default_factory=list)
    interviews: List[InterviewLogIn] = Field(default_factory=list)


class HRReviewUpdateOut(BaseModel):
    session_id: str
    approved_count: int
    pending_count: int
    rejected_count: int
    remaining_openings: int

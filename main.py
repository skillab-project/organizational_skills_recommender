"""
Organizational Skills Recommender – FastAPI microservice.

Acts as the Backend-for-Frontend (BFF) for gap analysis:
  • Proxies competitor CRUD to the Skillab-Tracker
  • Fetches raw job/skill data from the Tracker
  • Runs skills-gap and jobs-gap analysis locally
  • Serves results (incl. visualization-ready data) to the UI
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Union

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import tracker_client, task_manager, gap_analysis_service, recruitment_service
from app.schemas import (
    AnalysisStartIn,
    CompetitorCreateIn,
    CompetitorRecommendationIn,
    CompetitorUpdateIn,
    EmployeesUploadIn,
    EmployeesUploadOut,
    HRReviewUpdateIn,
    HRReviewUpdateOut,
    ObjectiveExtractionIn,
    ObjectiveExtractionOut,
    RecruitmentRunIn,
    RecruitmentRunOut,
    TaskResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)-28s  %(levelname)-8s  %(message)s",
)
logger = logging.getLogger(__name__)


def _model_dump(model: Any, **kwargs: Any) -> Dict[str, Any]:
    dump = getattr(model, "model_dump", None)
    if callable(dump):
        return dump(**kwargs)
    return model.dict(**kwargs)

app = FastAPI(
    title="Organizational Skills Recommender",
    version="2.0.0",
    description="Gap-analysis microservice – fetches data from the Skillab-Tracker and serves analysis results to the UI.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ───────────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


# ── Legacy endpoint (kept for backward compatibility) ────────────────────

@app.get("/get_recommendations/{item_id}", tags=["Legacy"])
def get_recommendations(item_id: int, options: Union[str, None] = None):
    result = tracker_client.fetch_jobs(
        page=1,
        page_size=100,
        keywords=["python", "java"],
        keywords_logic="and",
        skill_ids_logic="or",
        occupation_ids_logic="or",
    )
    return {"count": result["count"]}


# ═══════════════════════════════════════════════════════════════════════════
#  COMPETITOR CRUD  (proxied to Skillab-Tracker)
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/competitors", tags=["Competitors"])
def list_competitors(filters: Optional[Dict[str, Any]] = None):
    try:
        return tracker_client.list_competitors(filters)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/competitors/add", tags=["Competitors"])
def add_competitor(data: CompetitorCreateIn):
    try:
        return tracker_client.add_competitor(_model_dump(data))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.put("/api/competitors/{competitor_id}", tags=["Competitors"])
def update_competitor(competitor_id: int, data: CompetitorUpdateIn):
    try:
        return tracker_client.update_competitor(competitor_id, _model_dump(data, exclude_unset=True))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.delete("/api/competitors/{competitor_id}", tags=["Competitors"])
def delete_competitor(competitor_id: int):
    try:
        return tracker_client.delete_competitor(competitor_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/competitors/recommendations", tags=["Competitors"])
def get_competitor_recommendations(data: CompetitorRecommendationIn):
    try:
        return tracker_client.get_competitor_recommendations(_model_dump(data))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/organizations", tags=["Organizations"])
def search_organizations(payload: Dict[str, Any]):
    search_term = payload.get("search", "")
    try:
        return tracker_client.search_organizations(search_term)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


# ═══════════════════════════════════════════════════════════════════════════
#  GAP ANALYSIS  (runs locally, data from Tracker)
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/competitors/analysis/skills-gap/start", tags=["Analysis"], response_model=TaskResponse)
def start_skills_gap_analysis(data: AnalysisStartIn):
    params = data.parameters
    n_skills = params.n_skills if params else 20

    task_id = task_manager.submit_task(
        "skills_gap",
        gap_analysis_service.run_skills_gap_analysis,
        user_org_id=data.user_organization_id,
        competitor_org_ids=data.competitor_organization_ids,
        n_skills=n_skills,
        meta={"analysis_type": "skills-gap"},
    )

    return TaskResponse(
        task_id=task_id,
        status="PENDING",
        message="Skills gap analysis task started successfully",
        user_organization_id=data.user_organization_id,
        competitor_count=len(data.competitor_organization_ids),
    )


@app.post("/api/competitors/analysis/jobs-gap/start", tags=["Analysis"], response_model=TaskResponse)
def start_jobs_gap_analysis(data: AnalysisStartIn):
    params = data.parameters
    n_occupations = params.n_occupations if params else 10

    task_id = task_manager.submit_task(
        "jobs_gap",
        gap_analysis_service.run_jobs_gap_analysis,
        user_org_id=data.user_organization_id,
        competitor_org_ids=data.competitor_organization_ids,
        n_occupations=n_occupations,
        meta={"analysis_type": "jobs-gap"},
    )

    return TaskResponse(
        task_id=task_id,
        status="PENDING",
        message="Jobs gap analysis task started successfully",
        user_organization_id=data.user_organization_id,
        competitor_count=len(data.competitor_organization_ids),
    )


@app.post("/api/competitors/analysis/job-ads/start", tags=["Analysis"], response_model=TaskResponse)
def start_job_ads_retrieval(data: AnalysisStartIn):
    task_id = task_manager.submit_task(
        "job_ads",
        gap_analysis_service.run_job_ads_retrieval,
        user_org_id=data.user_organization_id,
        competitor_org_ids=data.competitor_organization_ids,
        meta={"analysis_type": "job-ads"},
    )

    return TaskResponse(
        task_id=task_id,
        status="PENDING",
        message="Job ads retrieval task started successfully",
        user_organization_id=data.user_organization_id,
        competitor_count=len(data.competitor_organization_ids),
    )


# ── Task polling ─────────────────────────────────────────────────────────

@app.get("/api/competitors/analysis/tasks/{task_id}/status", tags=["Analysis"])
def get_task_status(task_id: str):
    try:
        return task_manager.get_status(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


@app.get("/api/competitors/analysis/tasks/{task_id}/results", tags=["Analysis"])
def get_task_results(task_id: str):
    try:
        return task_manager.get_results(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ═══════════════════════════════════════════════════════════════════════════
#  RECRUITMENT STRATEGIES (Epic #12 / US #25)
# ═══════════════════════════════════════════════════════════════════════════


@app.post("/api/recruitment/employees/upload", tags=["Recruitment"], response_model=EmployeesUploadOut)
def upload_employee_profiles(data: EmployeesUploadIn):
    try:
        return recruitment_service.register_employees(
            company_id=data.company_id,
            employees=[_model_dump(row) for row in data.employees],
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/recruitment/objectives/extract-skills", tags=["Recruitment"], response_model=ObjectiveExtractionOut)
def extract_objective_skills(data: ObjectiveExtractionIn):
    try:
        return recruitment_service.extract_objective_skills(
            company_objective=data.company_objective,
            department_objectives=data.department_objectives,
            candidate_skill_labels=data.candidate_skill_labels,
            max_skills=data.max_skills,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/recruitment/strategy/run", tags=["Recruitment"], response_model=RecruitmentRunOut)
def run_recruitment_strategy(data: RecruitmentRunIn):
    try:
        session = recruitment_service.compute_recruitment_strategy(_model_dump(data))
        return {
            "session_id": session["session_id"],
            "status": "SUCCESS",
            "internal_candidates_count": len(session.get("internal_candidates", [])),
            "remaining_openings": int(session.get("remaining_openings", 0)),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/recruitment/strategy/{session_id}", tags=["Recruitment"])
def get_recruitment_strategy(session_id: str):
    try:
        return recruitment_service.get_recruitment_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/recruitment/review/{session_id}", tags=["Recruitment"], response_model=HRReviewUpdateOut)
def update_hr_review(session_id: str, data: HRReviewUpdateIn):
    try:
        return recruitment_service.update_hr_review(session_id, _model_dump(data))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8012, reload=True)


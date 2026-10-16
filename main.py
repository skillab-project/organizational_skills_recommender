from typing import Union
from pathlib import Path
import sys
import logging

INTEGRATION_DIR = Path(__file__).resolve().parent / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from external_queries import (
    api_get_jobs,
    get_employee_company_esco_context,
    resolve_organization_id_by_name,
    get_jobs_keywords,
    get_skill_keywords,
)
from analysis import recommend_jobs
from analysis_jobs import (
    STATUS_COMPLETED,
    STATUS_RUNNING,
    JobOutcome,
    get_job_manager,
)
from workforce_recommender import (
    WorkforceRecommendationRequest,
    collect_workforce_inputs,
    recommend_workforce_strategy,
)
logger = logging.getLogger(__name__)

app = FastAPI()

WORKFORCE_GAP_REQUEST_EXAMPLE = {
    "department_id": 11,
    "market_page_size": 30,
    "top_market_skills": 8,
    "reskill_threshold": 0.55,
}

WORKFORCE_GAP_RESKILL_RESPONSE_EXAMPLE = {
    "objective": {
        "company_objectives": ["Expand service capabilities by adopting AI technologies."],
        "department_objectives": ["Build a pilot AI engineering team."],
    },
    "target_role": {
        "id": "http://data.europa.eu/esco/occupation/example",
        "label": "ai engineer",
    },
    "market_insights": {
        "query_keywords": [
            "Expand service capabilities by adopting AI technologies.",
            "Build a pilot AI engineering team.",
        ],
        "jobs_analyzed": 100,
        "total_market_matches": 842,
        "top_market_skills": [
            {"id": "http://data.europa.eu/esco/skill/a1", "label": "machine learning"},
            {"id": "http://data.europa.eu/esco/skill/a2", "label": "prompt engineering"},
        ],
        "gap_skills": [
            {"id": "http://data.europa.eu/esco/skill/a3", "label": "natural language processing"}
        ],
    },
    "recommendation": {
        "action": "reskill",
        "reason": "Top internal candidate reaches embedding threshold.",
        "recommended_employee": {
            "employee_id": "emp-3",
            "name": "Nikos T.",
            "embedding_score_avg": 0.713,
            "embedding_threshold_pass": True,
        },
        "external_hiring_profile": None,
    },
}

WORKFORCE_GAP_EXTERNAL_HIRE_RESPONSE_EXAMPLE = {
    "objective": {
        "company_objectives": ["Expand service capabilities by adopting AI technologies."],
        "department_objectives": ["Build a pilot AI engineering team."],
    },
    "target_role": {
        "id": "http://data.europa.eu/esco/occupation/example",
        "label": "ai engineer",
    },
    "market_insights": {
        "query_keywords": [
            "Expand service capabilities by adopting AI technologies.",
            "Build a pilot AI engineering team.",
        ],
        "jobs_analyzed": 100,
        "total_market_matches": 842,
        "top_market_skills": [
            {"id": "http://data.europa.eu/esco/skill/a1", "label": "machine learning"},
            {"id": "http://data.europa.eu/esco/skill/a2", "label": "prompt engineering"},
        ],
        "gap_skills": [
            {"id": "http://data.europa.eu/esco/skill/a3", "label": "natural language processing"}
        ],
    },
    "recommendation": {
        "action": "external_hire",
        "reason": "Top internal candidate is below threshold, external hiring is recommended.",
        "recommended_employee": {
            "employee_id": "emp-3",
            "name": "Nikos T.",
            "embedding_score_avg": 0.513,
            "embedding_threshold_pass": False,
        },
        "external_hiring_profile": {
            "role": "ai engineer",
            "priority_skills": [
                {"id": "http://data.europa.eu/esco/skill/a3", "label": "natural language processing"}
            ],
            "top_candidates": [
                {
                    "profile_id": 42,
                    "name": "Jane D.",
                    "current_role": "ML Engineer",
                    "source": "revelio",
                    "match_ratio": 0.75,
                    "matched_skills": [
                        {"id": "http://data.europa.eu/esco/skill/a3", "label": "natural language processing"}
                    ],
                    "skill_ids": ["http://data.europa.eu/esco/skill/a3"],
                }
            ],
            "recommended_candidate": {
                "profile_id": 42,
                "name": "Jane D.",
                "current_role": "ML Engineer",
                "source": "revelio",
                "match_ratio": 0.75,
                "matched_skills": [
                    {"id": "http://data.europa.eu/esco/skill/a3", "label": "natural language processing"}
                ],
                "skill_ids": ["http://data.europa.eu/esco/skill/a3"],
            },
        },
    },
}


GAP_ANALYSIS_SKILL_RESPONSE_EXAMPLE = {
    "count": 46986,
    "analysis_results": {
        "common": {
            "skill": {
                "0": "Java (computer programming)",
                "4": "solve problems",
                "9": "gender studies",
                "6": "SQL",
                "11": "perform project management",
                "13": "Ansible",
                "10": "scientific computing",
                "8": "DevOps",
                "5": "interact with users to gather requirements",
                "12": "Angular",
                "7": "provide user documentation",
                "1": "monitor developments in field of expertise",
                "2": "Python (computer programming)",
                "3": "digital curation",
            },
            "my_ad_prob": {
                "0": 0.03982300884955752,
                "4": 0.017699115044247787,
                "9": 0.01327433628318584,
                "6": 0.017699115044247787,
                "11": 0.008849557522123894,
                "13": 0.008849557522123894,
                "10": 0.01327433628318584,
                "8": 0.01327433628318584,
                "5": 0.017699115044247787,
                "12": 0.008849557522123894,
                "7": 0.01327433628318584,
                "1": 0.030973451327433628,
                "2": 0.030973451327433628,
                "3": 0.022123893805309734,
            },
            "sector_prob": {
                "0": 0.02844141069397042,
                "4": 0.006825938566552901,
                "9": 0.007963594994311717,
                "6": 0.015927189988623434,
                "11": 0.007963594994311717,
                "13": 0.007963594994311717,
                "10": 0.012514220705346985,
                "8": 0.01478953356086462,
                "5": 0.019340159271899887,
                "12": 0.012514220705346985,
                "7": 0.017064846416382253,
                "1": 0.03526734926052332,
                "2": 0.03526734926052332,
                "3": 0.03299203640500569,
            },
            "difference": {
                "0": 0.011381598155587102,
                "4": 0.010873176477694885,
                "9": 0.005310741288874123,
                "6": 0.001771925055624353,
                "11": 0.0008859625278121765,
                "13": 0.0008859625278121765,
                "10": 0.0007601155778388553,
                "8": -0.0015151972776787787,
                "5": -0.0016410442276520998,
                "12": -0.0036646631832230915,
                "7": -0.0037905101331964126,
                "1": -0.004293897933089694,
                "2": -0.004293897933089694,
                "3": -0.010868142599695957,
            },
        },
        "only_in_ad": {
            "skill": {
                "8": "database",
                "1": "PostgreSQL",
                "2": "TypeScript",
                "6": "computer programming",
                "7": "cyber security",
                "12": "propose ICT solutions to business problems",
                "0": "Greek",
                "3": "build trust",
                "4": "business ICT systems",
                "5": "computer engineering",
                "9": "keep up-to-date to design industry trends",
                "10": "manage ICT virtualisation environments",
                "11": "mathematics",
                "13": "support employability of people with disabilities",
                "14": "think analytically",
                "15": "use presentation software",
            },
            "my_ad_prob": {
                "8": 0.022123893805309734,
                "1": 0.01327433628318584,
                "2": 0.01327433628318584,
                "6": 0.01327433628318584,
                "7": 0.01327433628318584,
                "12": 0.01327433628318584,
                "0": 0.008849557522123894,
                "3": 0.008849557522123894,
                "4": 0.008849557522123894,
                "5": 0.008849557522123894,
                "9": 0.008849557522123894,
                "10": 0.008849557522123894,
                "11": 0.008849557522123894,
                "13": 0.008849557522123894,
                "14": 0.008849557522123894,
                "15": 0.008849557522123894,
            },
        },
        "only_in_sector": {
            "skill": {
                "0": "Agile development",
                "12": "telecommunication industry",
                "3": "adapt to change",
                "13": "tools for ICT test automation",
                "14": "use scripting programming",
                "10": "innovation processes",
                "4": "business requirements techniques",
                "6": "consult with business clients",
                "7": "coordinate security",
                "9": "design cloud architecture",
                "11": "solve technical problems",
                "15": "web analytics",
                "1": "Apache Maven",
                "2": "Jenkins (tools for software configuration management)",
                "5": "communicate with stakeholders",
                "8": "debug software",
            },
            "sector_prob": {
                "0": 0.020477815699658702,
                "12": 0.019340159271899887,
                "3": 0.013651877133105802,
                "13": 0.011376564277588168,
                "14": 0.011376564277588168,
                "10": 0.009101251422070534,
                "4": 0.007963594994311717,
                "6": 0.007963594994311717,
                "7": 0.007963594994311717,
                "9": 0.007963594994311717,
                "11": 0.007963594994311717,
                "15": 0.007963594994311717,
                "1": 0.006825938566552901,
                "2": 0.006825938566552901,
                "5": 0.006825938566552901,
                "8": 0.006825938566552901,
            },
        },
    },
}

GAP_ANALYSIS_JOB_RESPONSE_EXAMPLE = {
    "count": 46986,
    "analysis_results": {
        "common": {
            "occupation": {
                "0": "Software Developer",
                "1": "Data Analyst",
                "2": "DevOps Engineer",
                "3": "IT Project Manager",
                "4": "Cyber Security Analyst",
            },
            "company_count": {
                "0": 0.03982300884955752,
                "1": 0.030973451327433628,
                "2": 0.022123893805309734,
                "3": 0.017699115044247787,
                "4": 0.01327433628318584,
            },
            "competition_count": {
                "0": 0.02844141069397042,
                "1": 0.03526734926052332,
                "2": 0.01478953356086462,
                "3": 0.019340159271899887,
                "4": 0.007963594994311717,
            },
            "difference": {
                "0": 0.011381598155587102,
                "1": -0.004293897933089694,
                "2": 0.007334360244445114,
                "3": -0.0016410442276520998,
                "4": 0.005310741288874123,
            },
        },
        "only_in_company": {
            "occupation": {
                "0": "Database Administrator",
                "1": "Business Intelligence Developer",
                "2": "Technical Writer",
            },
            "company_count": {
                "0": 0.022123893805309734,
                "1": 0.01327433628318584,
                "2": 0.008849557522123894,
            },
        },
        "only_in_competition": {
            "occupation": {
                "0": "Cloud Architect",
                "1": "Machine Learning Engineer",
                "2": "QA Automation Engineer",
            },
            "competition_count": {
                "0": 0.020477815699658702,
                "1": 0.019340159271899887,
                "2": 0.013651877133105802,
            },
        },
    },
}


ANALYSIS_ACCEPTED_RESPONSE_EXAMPLE = {
    "job_id": "3f9c2a7d1b6e4c0f8a5d2e9b7c1f0a42",
    "status": "running",
    "started_at": "2026-10-15T08:26:09.496000+00:00",
    "finished_at": None,
    "message": "Gap analysis started in the background. Send the same request again later to get the results.",
    "data_changed": False,
}


class GapAnalysisRequest(BaseModel):
    """Request body for the gap-analysis endpoint."""

    department_id: int | None = Field(default=None, description="Department ID for scoping the analysis")
    analysis_type: str = Field(..., description="Type of analysis: 'skill' or 'job'")
    test: bool = Field(default=False, description="Type of analysis: 'skill' or 'job'")
    page_size: int = Field(default=25000, ge=1, description="Number of job postings to retrieve")


def _normalize_comparison_payload(comparison: dict, analysis_type: str) -> dict:
    """Normalize comparison DataFrames to the legacy JSON structure.

    For skills:  common / only_in_ad / only_in_sector
    For jobs:    common / only_in_company / only_in_competition
    """
    if analysis_type == "skill":
        expected_sections = ["common", "only_in_ad", "only_in_sector"]
    else:
        expected_sections = ["common", "only_in_company", "only_in_competition"]

    normalized = {}
    for section in expected_sections:
        section_df = comparison.get(section)
        if not isinstance(section_df, pd.DataFrame) or section_df.empty:
            normalized[section] = {}
        else:
            normalized[section] = section_df.to_dict()
    return normalized


@app.post(
    "/gap-analysis",
    responses={
        200: {
            "description": "Gap analysis between the organization and the competition",
            "content": {
                "application/json": {
                    "examples": {
                        "skill": {
                            "summary": "Skills gap (analysis_type='skill')",
                            "value": GAP_ANALYSIS_SKILL_RESPONSE_EXAMPLE,
                        },
                        "job": {
                            "summary": "Jobs gap (analysis_type='job')",
                            "value": GAP_ANALYSIS_JOB_RESPONSE_EXAMPLE,
                        },
                    },
                }
            },
        },
        202: {
            "description": (
                "Analysis started in the background, or already running. "
                "Repeat the same request later to get the result."
            ),
            "content": {"application/json": {"example": ANALYSIS_ACCEPTED_RESPONSE_EXAMPLE}},
        },
        502: {
            "description": "Employee-management or the background analysis failed (next request retries)",
        },
        404: {
            "description": "Organization not found in employee-management",
        },
        422: {
            "description": "Invalid analysis_type (must be 'skill' or 'job')",
        },
    },
)
def gap_analysis(
    request: GapAnalysisRequest = Body(
        ...,
        examples={
            "skill": {
                "summary": "Skills gap analysis",
                "value": {
                    "department_id": 1,
                    "analysis_type": "skill",
                    "page_size": 100,
                },
            },
            "job": {
                "summary": "Jobs gap analysis",
                "value": {
                    "department_id": 1,
                    "analysis_type": "job",
                    "page_size": 100,
                },
            },
        },
    ),
    x_user_organization: str = Header(..., alias="X-User-Organization"),
):
    """
    Compute the skills/jobs gap between the user's organization and the competition.

    The analysis runs in the background (the Tracker query can take minutes):

    - first request: starts it and returns ``202`` with a ``message``;
    - same request while it runs: ``202`` "already in progress";
    - same request once finished: ``200`` with the stored result (plus ``analysis_job``);
    - if the organization's employee-management data changed since the stored
      result (employees, skill reports, skills), a new analysis starts (``202``).

    - Resolves the organization ID from the ``X-User-Organization`` header by
      calling GET /organizations on employee-management and matching by name.
    - Gathers the company's ESCO skills and occupations from employee-management.
    - Treats all other companies as the competition.
    - Returns the legacy response format, which depends on ``analysis_type``.

      For ``analysis_type='skill'``::

        {
          "count": <int>,
          "analysis_results": {
            "common":         { "skill": {...}, "my_ad_prob": {...}, "sector_prob": {...}, "difference": {...} },
            "only_in_ad":     { "skill": {...}, "my_ad_prob": {...} },
            "only_in_sector": { "skill": {...}, "sector_prob": {...} }
          }
        }

      For ``analysis_type='job'``::

        {
          "count": <int>,
          "analysis_results": {
            "common":              { "occupation": {...}, "company_count": {...}, "competition_count": {...}, "difference": {...} },
            "only_in_company":     { "occupation": {...}, "company_count": {...} },
            "only_in_competition": { "occupation": {...}, "competition_count": {...} }
          }
        }
    """
    # 1. Resolve organization ID from the organization name in the header.
    try:
        organization_id = resolve_organization_id_by_name(
            organization_name=x_user_organization,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    if request.test:
        if request.analysis_type == "job":
            return GAP_ANALYSIS_JOB_RESPONSE_EXAMPLE
        elif request.analysis_type == "skill":
            return GAP_ANALYSIS_SKILL_RESPONSE_EXAMPLE

    if request.analysis_type not in ("skill", "job"):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid analysis_type: '{request.analysis_type}'. Must be 'skill' or 'job'.",
        )

    # 2. Collect the Employee Management inputs (fast). They are both the
    #    analysis input and the change fingerprint of the stored result.
    try:
        inputs = collect_gap_analysis_inputs(
            organization_id=organization_id,
            user_organization=x_user_organization,
            analysis_type=request.analysis_type,
            department_id=request.department_id,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Could not read employee-management data for gap-analysis")
        return _error_response(502, f"Could not read employee-management data: {exc}")

    # 3. Return the stored result, or run the slow part (Tracker + analysis) in the background.
    outcome = get_job_manager().get_or_start(
        kind="gap-analysis",
        organization=x_user_organization,
        params={
            "organization_id": organization_id,
            "department_id": request.department_id,
            "analysis_type": request.analysis_type,
            "page_size": request.page_size,
        },
        fingerprint_source=inputs,
        runner=lambda: run_gap_analysis(
            analysis_type=request.analysis_type,
            page_size=request.page_size,
            inputs=inputs,
        ),
    )
    return _job_response(outcome, "Gap analysis", x_user_organization)


DEFAULT_GAP_KEYWORDS = [
    "Project Management",
    "Data Analysis",
    "Communication",
    "Problem Solving",
    "Teamwork",
    "Leadership",
    "Strategic Planning",
    "Time Management",
    "Customer Service",
    "Critical Thinking",
    "Software Integration",
    "Process Optimization",
    "Quality Assurance",
    "Budgeting",
    "Risk Management",
    "Vendor Management",
    "Active Listening",
    "Agile Development",
    "Conflict Resolution",
    "Public Speaking",
    "Research & Analysis",
    "Change Management",
    "Technical Writing",
    "Troubleshooting",
    "Data Visualization",
]


def _resolve_gap_keywords(
    *,
    organization_id: int,
    user_organization: str,
    analysis_type: str,
    department_id: Optional[int],
) -> List[str]:
    """Tracker search keywords: occupations for 'job', department/organization skills otherwise."""
    keywords: List[str] = []
    if analysis_type == "job":
        try:
            keywords = get_jobs_keywords(
                organization_id=organization_id,
                user_organization=user_organization,
            )
        except Exception as exc:  # noqa: BLE001 - fall back to skill keywords
            logger.warning(f"Could not load occupation keywords, falling back to skills: {exc}")
    if not keywords and department_id is not None:
        keywords = get_skill_keywords(department_id=department_id)
    if not keywords:
        keywords = get_skill_keywords(organization_id=organization_id)
    if not keywords:
        keywords = list(DEFAULT_GAP_KEYWORDS)
    return list(dict.fromkeys(keywords))


def collect_gap_analysis_inputs(
    *,
    organization_id: int,
    user_organization: str,
    analysis_type: str,
    department_id: Optional[int],
) -> Dict[str, Any]:
    """Everything gap-analysis reads from Employee Management."""
    company_context = get_employee_company_esco_context(
        organization_id=organization_id,
        user_organization=user_organization,
    )
    keywords = _resolve_gap_keywords(
        organization_id=organization_id,
        user_organization=user_organization,
        analysis_type=analysis_type,
        department_id=department_id,
    )
    logger.info(f"keywords: {keywords}")
    return {"company_context": company_context, "keywords": keywords}


def run_gap_analysis(*, analysis_type: str, page_size: int, inputs: Dict[str, Any]) -> Dict[str, Any]:
    """The slow part of gap-analysis: Tracker jobs query + analysis. Runs in the background."""
    from skills_analysis import preprocess_data as preprocess_skills_data
    from jobs_analysis import preprocess_data as preprocess_jobs_data

    company_context = inputs.get("company_context") or {}

    # Fetch the source jobs payload from the tracker API.
    result = api_get_jobs(
        page=1,
        page_size=page_size,
        keywords=inputs.get("keywords") or [],
        keywords_logic="or",
    )

    # Run the appropriate analysis, splitting company vs competition by ESCO signals.
    common_kwargs = dict(
        load_files=False,
        create_visualizations=False,
        company_skill_ids=company_context.get("esco_skill_ids", []),
        company_occupation_ids=company_context.get("esco_occupation_ids", []),
    )
    if analysis_type == "job":
        analysis_results = preprocess_jobs_data(result, **common_kwargs)
    else:
        analysis_results = preprocess_skills_data(result, **common_kwargs)

    # Normalize to the legacy response format.
    comparison = analysis_results.get("comparison", {})
    normalized_comparison = _normalize_comparison_payload(comparison, analysis_type)

    return {
        "count": result.get("count", 0),
        "analysis_results": normalized_comparison,
    }


def _iso(timestamp: Optional[float]) -> Optional[str]:
    if not timestamp:
        return None
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def _job_info(outcome: JobOutcome) -> Dict[str, Any]:
    return {
        "job_id": outcome.job_id,
        "status": outcome.status,
        "started_at": _iso(outcome.started_at),
        "finished_at": _iso(outcome.finished_at),
    }


def _error_response(status_code: int, message: str, **extra: Any) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"status": "failed", "message": message, "detail": message, **extra},
    )


def _job_response(outcome: JobOutcome, label: str, organization: str) -> JSONResponse:
    """Map a job outcome to HTTP.

    * 200 - finished: the analysis result, plus an ``analysis_job`` block.
    * 202 - started now or still running: ``status`` / ``message`` only.
    * 502 - the analysis failed (reported once; the next request retries).
    """
    if outcome.status == STATUS_COMPLETED:
        body = dict(outcome.result or {})
        body["analysis_job"] = _job_info(outcome)
        return JSONResponse(status_code=200, content=body)

    if outcome.status == STATUS_RUNNING:
        if not outcome.started_now:
            message = (
                f"{label} for organization '{organization}' is already in progress "
                f"(started at {_iso(outcome.started_at)}). Please try again later."
            )
        elif outcome.data_changed:
            message = (
                f"Employee data changed since the last {label.lower()}, so a new analysis has started "
                "in the background. Send the same request again later to get the results."
            )
        else:
            message = (
                f"{label} started in the background. "
                "Send the same request again later to get the results."
            )
        return JSONResponse(
            status_code=202,
            content={**_job_info(outcome), "message": message, "data_changed": outcome.data_changed},
        )

    return _error_response(
        502,
        f"{label} failed: {outcome.error}. Send the same request again to retry.",
        job_id=outcome.job_id,
    )

@app.post(
    "/workforce-gap-recommendation",
    responses={
        200: {
            "description": "Successful workforce gap analysis response",
            "content": {
                "application/json": {
                    "examples": {
                        "reskill": {
                            "summary": "Reskilling recommendation",
                            "value": WORKFORCE_GAP_RESKILL_RESPONSE_EXAMPLE,
                        },
                        "external_hire": {
                            "summary": "External hiring recommendation",
                            "value": WORKFORCE_GAP_EXTERNAL_HIRE_RESPONSE_EXAMPLE,
                        },
                    },
                }
            },
        },
        202: {
            "description": (
                "Analysis started in the background, or already running. "
                "Repeat the same request later to get the result."
            ),
            "content": {"application/json": {"example": ANALYSIS_ACCEPTED_RESPONSE_EXAMPLE}},
        },
        502: {
            "description": "Employee-management or the background analysis failed (next request retries)",
        },
    },
)
def workforce_gap_recommendation(
    payload: WorkforceRecommendationRequest = Body(
        ...,
        examples={
            "tested_input": {
                "summary": "Input aligned with jenkins tested payload",
                "value": WORKFORCE_GAP_REQUEST_EXAMPLE,
            }
        },
    ),
    x_user_organization: str = Header(..., alias="X-User-Organization"),
):
    """
    Computes the recomendationd for an organization to reskill or hire a new employee.
    - Resolves the organization ID from the ``X-User-Organization`` header by
      calling GET /organizations on employee-management and matching by name.
    - test parameter: default = None, options: hire or reskill
    - Runs in the background like ``/gap-analysis``: ``202`` while running, ``200``
      with the stored result when done, and a fresh run when the employee-management
      data (objectives, skills, employees, skill reports) changed.
    """
    # 1. Resolve organization ID from the organization name in the header.
    try:
        organization_id = resolve_organization_id_by_name(
            organization_name=x_user_organization,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    if payload.test is not None:
        if payload.test.lower() == "hire":
            return WORKFORCE_GAP_EXTERNAL_HIRE_RESPONSE_EXAMPLE
        else:
            return WORKFORCE_GAP_RESKILL_RESPONSE_EXAMPLE

    # 2. Collect the Employee Management inputs (fast). They are both the
    #    analysis input and the change fingerprint of the stored result.
    try:
        inputs = collect_workforce_inputs(payload, organization_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Could not read employee-management data for workforce-gap-recommendation")
        return _error_response(502, f"Could not read employee-management data: {exc}")

    # Without desired skills or objectives there is nothing to recommend for, and
    # the market search would send the tracker a keyword-less query that fails.
    objective = inputs.get("objective") or {}
    if not (
        inputs.get("objective_skills")
        or objective.get("company_objectives")
        or objective.get("department_objectives")
    ):
        scope = (
            f"Department {payload.department_id}"
            if payload.department_id is not None
            else f"Organization '{x_user_organization}'"
        )
        return _error_response(
            422,
            f"{scope} has no skills or objectives defined. "
            "Add them in employee management to get a recommendation.",
        )

    # 3. Return the stored result, or run the slow part (Tracker + LLM) in the background.
    outcome = get_job_manager().get_or_start(
        kind="workforce-gap-recommendation",
        organization=x_user_organization,
        params={"organization_id": organization_id, **payload.model_dump(exclude={"test"})},
        fingerprint_source=inputs,
        runner=lambda: recommend_workforce_strategy(payload, organization_id, inputs=inputs),
    )
    return _job_response(outcome, "Workforce gap recommendation", x_user_organization)


if __name__ == "__main__":
    #if you want to run it locally without docker
    # data = get_recommendations(1)
    pass
    #otherwise:
    #uvicorn main:app --host 0.0.0.0 --port 8012


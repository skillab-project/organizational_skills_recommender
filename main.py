from typing import Union
from pathlib import Path
import sys

INTEGRATION_DIR = Path(__file__).resolve().parent / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

import pandas as pd
from fastapi import Body, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from external_queries import (
    api_get_jobs,
    get_employee_company_esco_context,
    resolve_organization_id_by_name,
)
from analysis import recommend_jobs
from workforce_recommender import WorkforceRecommendationRequest, recommend_workforce_strategy

app = FastAPI()

WORKFORCE_GAP_REQUEST_EXAMPLE = {
    "organization_id": 7,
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


@app.get("/get_recommendations/{item_id}")
def get_recommendations(item_id: int, options: Union[str, None] = None):
    #Here runs your code


    result = api_get_jobs(
            page=1,
            page_size=100,
            keywords=["python", "java"],
            keywords_logic="and",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )

    df = recommend_jobs(result)
    # with open("result.json", "w") as f:
    #     import json

    #     json.dump(result, f, indent=4)      

    return {"count" : result['count']}


class GapAnalysisRequest(BaseModel):
    """Request body for the gap-analysis endpoint."""

    department_id: int = Field(..., description="Department ID for scoping the analysis")
    analysis_type: str = Field(..., description="Type of analysis: 'skill' or 'job'")
    page_size: int = Field(default=100, ge=1, le=500, description="Number of job postings to retrieve")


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


@app.post("/gap-analysis")
def gap_analysis(
    request: GapAnalysisRequest,
    x_user_organization: str = Header(..., alias="X-User-Organization"),
):
    """
    Compute the skills/jobs gap between the user's organization and the competition.

    - Resolves the organization ID from the ``X-User-Organization`` header by
      calling GET /organizations on employee-management and matching by name.
    - Gathers the company's ESCO skills and occupations from employee-management.
    - Treats all other companies as the competition.
    - Returns the legacy response format::

        {
          "count": <int>,
          "analysis_results": {
            "common":         { "skill": {...}, "my_ad_prob": {...}, "sector_prob": {...}, "difference": {...} },
            "only_in_ad":     { "skill": {...}, "my_ad_prob": {...} },
            "only_in_sector": { "skill": {...}, "sector_prob": {...} }
          }
        }
    """
    from skills_analysis import preprocess_data as preprocess_skills_data
    from jobs_analysis import preprocess_data as preprocess_jobs_data

    # 1. Resolve organization ID from the organization name in the header.
    try:
        organization_id = resolve_organization_id_by_name(
            organization_name=x_user_organization,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    # 2. Fetch the company's ESCO context (skills + occupations) from employee-management.
    company_context = get_employee_company_esco_context(
        organization_id=organization_id,
    )

    # 3. Fetch the source jobs payload from the tracker API.
    result = api_get_jobs(
        page=1,
        page_size=request.page_size,
        keywords_logic="and",
        skill_ids_logic="or",
        occupation_ids_logic="or",
    )

    # 4. Run the appropriate analysis, splitting company vs competition by ESCO signals.
    common_kwargs = dict(
        load_files=False,
        create_visualizations=False,
        company_skill_ids=company_context.get("esco_skill_ids", []),
        company_occupation_ids=company_context.get("esco_occupation_ids", []),
    )
    if request.analysis_type == "job":
        analysis_results = preprocess_jobs_data(result, **common_kwargs)
    elif request.analysis_type == "skill":
        analysis_results = preprocess_skills_data(result, **common_kwargs)
    else:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid analysis_type: '{request.analysis_type}'. Must be 'skill' or 'job'.",
        )

    # 5. Normalize to the legacy response format.
    comparison = analysis_results.get("comparison", {})
    normalized_comparison = _normalize_comparison_payload(
        comparison, request.analysis_type
    )

    return {
        "count": result.get("count", 0),
        "analysis_results": normalized_comparison,
    }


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
        }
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
    )
):
    """Backward-compatible alias for the workforce gap analysis endpoint."""
    return recommend_workforce_strategy(payload)


if __name__ == "__main__":
    #if you want to run it locally without docker
    data = get_recommendations(1)

    #otherwise:
    #uvicorn main:app --host 0.0.0.0 --port 8012


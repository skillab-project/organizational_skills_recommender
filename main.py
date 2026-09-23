from typing import Union
from pathlib import Path
import sys
import logging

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
    get_jobs_keywords,
    get_skill_keywords,
)
from analysis import recommend_jobs
from workforce_recommender import WorkforceRecommendationRequest, recommend_workforce_strategy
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


class GapAnalysisRequest(BaseModel):
    """Request body for the gap-analysis endpoint."""

    department_id: int | None = Field(default=None, description="Department ID for scoping the analysis")
    analysis_type: str = Field(..., description="Type of analysis: 'skill' or 'job'")
    test: bool = Field(default=False, description="Type of analysis: 'skill' or 'job'")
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
    from skills_analysis import preprocess_data as preprocess_skills_data
    from jobs_analysis import preprocess_data as preprocess_jobs_data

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

    # 2. Fetch the company's ESCO context (skills + occupations) from employee-management.
    company_context = get_employee_company_esco_context(
        organization_id=organization_id,
        user_organization=x_user_organization,
    )

    keywords = []

    if request.analysis_type == "skill":
        if "department_id" is not None:
            keywords = get_skill_keywords(
                organization_id=organization_id,
            )
        else:
            keywords = get_skill_keywords(
                department_id=request.department_id,
            )
    elif request.analysis_type == "skill":
        keywords = get_jobs_keywords(
            organization_id=organization_id,
            user_organization=x_user_organization,
        )

    if not keywords:
        keywords = [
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

    logger.info(f"keywords: {keywords}")

    # 3. Fetch the source jobs payload from the tracker API.
    result = api_get_jobs(
            page=1,
            page_size=request.page_size,
            keywords=keywords,
            keywords_logic="or",
        )
    
    # result = api_get_jobs(
    #     page=1,
    #     page_size=request.page_size,
    #     keywords=keywords,
    #     keywords_logic="and",
    #     skill_ids_logic="or",
    #     occupation_ids_logic="or",
    # )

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
    ),
    x_user_organization: str = Header(..., alias="X-User-Organization"),
):
    """
    Computes the recomendationd for an organization to reskill or hire a new employee.
    - Resolves the organization ID from the ``X-User-Organization`` header by
      calling GET /organizations on employee-management and matching by name.
    - test parameter: default = None, options: hire or reskill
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
    return recommend_workforce_strategy(payload, organization_id)


if __name__ == "__main__":
    #if you want to run it locally without docker
    # data = get_recommendations(1)
    pass
    #otherwise:
    #uvicorn main:app --host 0.0.0.0 --port 8012


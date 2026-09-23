from typing import Union
from fastapi import Body, FastAPI

from external_queries import api_get_jobs
from analysis import recommend_jobs
from integration.workforce_recommender import (
    WorkforceRecommendationRequest,
    recommend_workforce_strategy,
)

app = FastAPI(
    title="Organizational Skills Recommender",
    description="Interactive documentation generated automatically.",
    version="1.0.0"
)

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


# @app.get("/get_recommendations/{item_id}")
# def get_recommendations(item_id: int, options: Union[str, None] = None):
#     #Here runs your code


#     result = api_get_jobs(
#             page=1,
#             page_size=100,
#             keywords=["python", "java"],
#             keywords_logic="and",
#             skill_ids_logic="or",
#             occupation_ids_logic="or",
#         )

#     df = recommend_jobs(result)
#     # with open("result.json", "w") as f:
#     #     import json

#     #     json.dump(result, f, indent=4)      

#     return {"count" : result['count']}


@app.post(
    "/gap-analysis",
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
def gap_analysis(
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
    """Run workforce gap analysis and recommend reskilling or external hiring."""
    return recommend_workforce_strategy(payload)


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


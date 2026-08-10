from typing import Union
from pathlib import Path
import sys

from fastapi import Body, FastAPI

from external_queries import api_get_jobs
from analysis import recommend_jobs

INTEGRATION_DIR = Path(__file__).resolve().parent / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

from workforce_recommender import WorkforceRecommendationRequest, recommend_workforce_strategy

app = FastAPI()

WORKFORCE_GAP_REQUEST_EXAMPLE = {
    "employees": [
        {
            "employee_id": "emp-1",
            "name": "Alex P.",
            "current_role": "Backend Engineer",
            "description": "Builds Python services, APIs, data pipelines, and automation for internal analytics products.",
            "skills": ["Python", "FastAPI", "REST APIs", "SQL", "Data pipelines"],
        },
        {
            "employee_id": "emp-2",
            "name": "Maria K.",
            "current_role": "Data Analyst",
            "description": "Works on dashboards, KPI tracking, experimentation analysis, and stakeholder reporting.",
            "skills": ["SQL", "Power BI", "Data visualization", "Reporting", "Statistics"],
        },
        {
            "employee_id": "emp-3",
            "name": "Nikos T.",
            "current_role": "Machine Learning Engineer",
            "description": "Develops ML models, prompt workflows, vector search prototypes, and model evaluation tooling.",
            "skills": ["Machine learning", "Prompt engineering", "Model evaluation", "Python", "Vector search"],
        },
        {
            "employee_id": "emp-4",
            "name": "Eleni S.",
            "current_role": "Frontend Engineer",
            "description": "Builds internal product interfaces, shared component systems, and employee-facing web applications.",
            "skills": ["React", "TypeScript", "Design systems", "Frontend architecture", "User interfaces"],
        },
        {
            "employee_id": "emp-5",
            "name": "Giorgos L.",
            "current_role": "DevOps Engineer",
            "description": "Owns cloud infrastructure, CI/CD pipelines, container platforms, and observability tooling across teams.",
            "skills": ["Docker", "Kubernetes", "CI/CD", "Terraform", "Cloud infrastructure"],
        },
        {
            "employee_id": "emp-6",
            "name": "Sophia R.",
            "current_role": "Product Manager",
            "description": "Defines product direction, aligns stakeholders, writes requirements, and coordinates delivery for digital initiatives.",
            "skills": ["Product strategy", "Roadmapping", "Stakeholder management", "Discovery", "Requirements"],
        },
        {
            "employee_id": "emp-7",
            "name": "Dimitris V.",
            "current_role": "Data Engineer",
            "description": "Designs ingestion pipelines, batch processing jobs, feature stores, and data quality checks for analytics and ML teams.",
            "skills": ["Python", "ETL", "Data warehousing", "Spark", "Feature engineering"],
        },
        {
            "employee_id": "emp-8",
            "name": "Irene M.",
            "current_role": "AI Engineer",
            "description": "Builds retrieval systems, orchestrates LLM workflows, evaluates generative AI applications, and integrates vector search into products.",
            "skills": ["LLM applications", "Retrieval augmented generation", "Vector databases", "Prompt engineering", "Python"],
        },
    ],
    "objective": {
        "company_objective": "Expand service capabilities by adopting AI technologies and building internal AI expertise, transforming the Software Engineer role into an AI Engineer (focused on integration and applications) capable of delivering AI-enabled solutions to clients. Context: outsourcing IT company transitioning to AI-enabled services. Timeline: 6-9 months pilot phase. KPI: AI-enabled team of 5 developers (2 senior + 3 mid-level), 2-3 AI use cases implemented (internal or client-facing), and at least 1 AI solution delivered or tested with a client. Initial focus use cases: document processing and extraction, internal copilots for developer and operations support, and customer support assistants.",
        "department_objective": "Build a pilot AI engineering team by defining the AI Engineer role (focused on integration and applications) and developing the capabilities needed to deliver AI-based services to clients.",
    },
    "market_page_size": 30,
    "top_market_skills": 8,
    "reskill_threshold": 0.55,
}

WORKFORCE_GAP_RESKILL_RESPONSE_EXAMPLE = {
    "objective": {
        "company_objective": "Expand service capabilities by adopting AI technologies.",
        "department_objective": "Build a pilot AI engineering team.",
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
        "company_objective": "Expand service capabilities by adopting AI technologies.",
        "department_objective": "Build a pilot AI engineering team.",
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


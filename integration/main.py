import argparse
from typing import Literal, Optional, Union

from fastapi import Body, FastAPI, Header, HTTPException

from external_queries import (
    api_get_jobs,
    get_employee_company_esco_context,
    resolve_organization_id_by_name,
)
from workforce_recommender import WorkforceRecommendationRequest, recommend_workforce_strategy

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
        },
    },
}


def fetch_jobs_data() -> dict:
    """Fetch the source jobs payload used by the analysis endpoints."""
    result = api_get_jobs(
        page=1,
        page_size=97,
        keywords=["python", "java"],
        keywords_logic="and",
        skill_ids_logic="or",
        occupation_ids_logic="or",
    )
    print("result: ", result.keys())
    return result


def fetch_company_context(
    organization_id: Optional[int] = None,
    user_organization: Optional[str] = None,
    use_employee_management: bool = True,
) -> dict:
    """Fetch employee-derived ESCO context for company split logic."""
    if not use_employee_management:
        return {
            "employees_count": 0,
            "employee_ids": [],
            "esco_skill_ids": [],
            "esco_occupation_ids": [],
            "source": "disabled",
        }

    context = get_employee_company_esco_context(
        organization_id=organization_id,
        user_organization=user_organization,
    )
    context["source"] = "employee-management"
    return context


def build_analysis_response(result: dict, analysis_results: dict, company_context: Optional[dict] = None) -> dict:
    """Convert analysis dataframes into a JSON-serializable response."""
    response_data = {
        "my_company_shape": analysis_results["my_company_data"].shape,
        "competition_shape": analysis_results["competition_data"].shape,
        "my_company_sample": analysis_results["my_company_data"].head().to_dict(),
    }

    if "comparison" in analysis_results:
        response_data["comparison_summary"] = {
            key: df.head().to_dict() if not df.empty else "No data"
            for key, df in analysis_results["comparison"].items()
        }

    if company_context is not None:
        response_data["company_context"] = {
            "source": company_context.get("source", "unknown"),
            "employees_count": company_context.get("employees_count", 0),
            "employee_ids_count": len(company_context.get("employee_ids", [])),
            "company_esco_skills_count": len(company_context.get("esco_skill_ids", [])),
            "company_esco_occupations_count": len(company_context.get("esco_occupation_ids", [])),
        }

    return {"count": result["count"], "analysis_results": response_data}


@app.get("/get_recommendations/{item_id}")
def get_jobs_recommendations(
    item_id: int,
    options: Union[str, None] = None,
    analysis_type: Literal["skills", "jobs"] = "skills",
    load_files: bool = True,
    organization_id: Optional[int] = None,
    user_organization: Optional[str] = None,
    use_employee_management: bool = True,
):
    """
    Get job recommendations with analysis.
    
    Args:
        item_id: Item identifier
        options: Additional options
        analysis_type: Type of analysis to run - either "skills" or "jobs" (default: "skills")
        load_files: Whether to load existing CSV files (True) or regenerate them (False) (default: True)
    """
    result = fetch_jobs_data()
    company_context = fetch_company_context(
        organization_id=organization_id,
        user_organization=user_organization,
        use_employee_management=use_employee_management,
    )
    
    # Choose preprocessing function based on analysis_type
    if analysis_type == "jobs":
        from jobs_analysis import preprocess_data as preprocess_jobs_data

        analysis_results = preprocess_jobs_data(
            result,
            load_files=load_files,
            company_skill_ids=company_context.get("esco_skill_ids", []),
            company_occupation_ids=company_context.get("esco_occupation_ids", []),
        )
        print("Using jobs analysis")
    elif analysis_type == "skills":
        from skills_analysis import preprocess_data as preprocess_skills_data

        analysis_results = preprocess_skills_data(
            result,
            load_files=load_files,
            company_skill_ids=company_context.get("esco_skill_ids", []),
            company_occupation_ids=company_context.get("esco_occupation_ids", []),
        )
        print("Using skills analysis")
    return build_analysis_response(result, analysis_results, company_context=company_context)


@app.get("/skill-gap-analysis/{item_id}")
def get_skill_gap_analysis(
    item_id: int,
    options: Union[str, None] = None,
    load_files: bool = True,
    organization_id: Optional[int] = None,
    user_organization: Optional[str] = None,
    use_employee_management: bool = True,
):
    """
    Run the skill gap analysis pipeline and return a comparison summary.

    Args:
        item_id: Item identifier
        options: Additional options
        load_files: Whether to load existing CSV files (True) or regenerate them (False)
    """
    result = fetch_jobs_data()
    company_context = fetch_company_context(
        organization_id=organization_id,
        user_organization=user_organization,
        use_employee_management=use_employee_management,
    )
    from skills_analysis import preprocess_data as preprocess_skills_data

    analysis_results = preprocess_skills_data(
        result,
        load_files=load_files,
        company_skill_ids=company_context.get("esco_skill_ids", []),
        company_occupation_ids=company_context.get("esco_occupation_ids", []),
    )
    return build_analysis_response(result, analysis_results, company_context=company_context)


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
def get_workforce_gap_recommendation(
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
    Recommend whether to reskill an employee or hire externally for an objective.

    - Resolves the organization ID from the ``X-User-Organization`` header by
      calling GET /organizations on employee-management and matching by name.
    """
    # 1. Resolve organization ID from the organization name in the header.
    try:
        organization_id = resolve_organization_id_by_name(
            organization_name=x_user_organization,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return recommend_workforce_strategy(payload, organization_id)


if __name__ == "__main__":
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Get job recommendations with analysis")
    parser.add_argument("--item_id", type=int, default=1, help="Item identifier (default: 1)")
    parser.add_argument("--options", type=str, default=None, help="Additional options (optional)")
    parser.add_argument("--analysis_type", type=str, default="skills", 
                        choices=["skills", "jobs"],
                        help="Type of analysis to run - 'skills' or 'jobs' (default: skills)")
    parser.add_argument("--load_files", action="store_true", default=True,
                        help="Load existing CSV files instead of regenerating (default: True)")
    parser.add_argument("--no-load_files", dest="load_files", action="store_false",
                        help="Regenerate CSV files instead of loading existing ones")
    
    args = parser.parse_args()
    
    # Run locally with parsed arguments
    results_dic = get_jobs_recommendations(args.item_id, args.options, args.analysis_type, args.load_files)

    # Otherwise, to run with uvicorn:
    # uvicorn main:app --host 0.0.0.0 --port 8012



# Run FastAPI and open in browser:
# Start the FastAPI server:
# Open in browser:
# Main app: http://localhost:8012
# Interactive API docs (Swagger UI): http://localhost:8012/docs
# Alternative docs (ReDoc): http://localhost:8012/redoc
# For your specific endpoint:
# Based on your main.py, access:
# t:8012/get_recommendations/1
# http://localhost:8012/get_recommendations/1


# Using Swagger UI (/docs):
# Find your endpoint - You'll see /get_recommendations/{item_id} listed
# Click on it to expand
# Click "Try it out" button
# Fill in parameters:
# item_id: enter a number (e.g., 1)
# options: enter a string or leave empty (optional)
# Click "Execute" button
# View response below - you'll see:
# Response body (JSON)
# Response code
# Response headers
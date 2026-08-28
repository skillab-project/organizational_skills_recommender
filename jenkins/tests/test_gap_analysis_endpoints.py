import json
import sys
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = PROJECT_ROOT / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

import jobs_analysis  # noqa: E402
import main  # noqa: E402
import skills_analysis  # noqa: E402


def fake_jobs_response() -> dict:
    return {
        "count": 2,
        "results": [{"id": 101, "title": "Python Engineer"}, {"id": 102, "title": "Data Engineer"}],
    }


def fake_analysis_response() -> dict:
    return {
        "my_company_data": pd.DataFrame({"skill": ["python"]}),
        "competition_data": pd.DataFrame({"skill": ["java"]}),
        "comparison": {},
    }


def print_get_request_and_response(path: str, params: dict, response) -> None:
    print(f"\nENDPOINT: GET {response.request.url}")
    print("REQUEST QUERY PARAMETERS:")
    print(json.dumps(params, indent=2, sort_keys=True))
    print("RESPONSE BODY:")
    try:
        response_body = response.json()
    except ValueError:
        response_body = response.text
    print(json.dumps(response_body, indent=2, sort_keys=True) if isinstance(response_body, (dict, list)) else response_body)


def configure_gap_endpoint_mocks(monkeypatch) -> list[dict]:
    context_calls: list[dict] = []

    def fake_employee_company_esco_context(**kwargs) -> dict:
        context_calls.append(kwargs)
        return {
            "employees_count": 3,
            "employee_ids": [10, 11, 12],
            "esco_skill_ids": ["skill-1"],
            "esco_occupation_ids": ["occupation-1"],
        }

    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)
    monkeypatch.setattr(main, "get_employee_company_esco_context", fake_employee_company_esco_context)
    monkeypatch.setattr(skills_analysis, "preprocess_data", lambda *args, **kwargs: fake_analysis_response())
    monkeypatch.setattr(jobs_analysis, "preprocess_data", lambda *args, **kwargs: fake_analysis_response())
    return context_calls


def test_skill_gap_analysis_endpoint_uses_employee_management_context(monkeypatch):
    context_calls = configure_gap_endpoint_mocks(monkeypatch)
    client = TestClient(main.app)
    params = {"organization_id": 7, "user_organization": "tenant-7", "load_files": False}

    response = client.get("/skill-gap-analysis/1", params=params)
    print_get_request_and_response("/skill-gap-analysis/1", params, response)

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert body["analysis_results"]["company_context"] == {
        "source": "employee-management",
        "employees_count": 3,
        "employee_ids_count": 3,
        "company_esco_skills_count": 1,
        "company_esco_occupations_count": 1,
    }
    assert context_calls == [{"organization_id": 7, "user_organization": "tenant-7"}]


def test_job_recommendations_endpoint_supports_jobs_gap_analysis(monkeypatch):
    context_calls = configure_gap_endpoint_mocks(monkeypatch)
    client = TestClient(main.app)
    params = {
        "analysis_type": "jobs",
        "organization_id": 7,
        "load_files": False,
    }

    response = client.get("/get_recommendations/1", params=params)
    print_get_request_and_response("/get_recommendations/1", params, response)

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert body["analysis_results"]["company_context"]["source"] == "employee-management"
    assert context_calls == [{"organization_id": 7, "user_organization": None}]


def test_job_recommendations_endpoint_rejects_invalid_analysis_type(monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)
    monkeypatch.setattr(main, "get_employee_company_esco_context", lambda **kwargs: {})
    client = TestClient(main.app, raise_server_exceptions=False)
    params = {"analysis_type": "invalid", "organization_id": 7}

    response = client.get("/get_recommendations/1", params=params)
    print_get_request_and_response("/get_recommendations/1", params, response)

    assert response.status_code == 500
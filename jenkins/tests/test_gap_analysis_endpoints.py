import json
import sys
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient
import pytest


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


def load_complex_jobs_response() -> dict:
    fixture_path = Path(__file__).with_name("gap_analysis_complex_jobs.json")
    jobs = json.loads(fixture_path.read_text())
    return {"count": len(jobs), "items": jobs}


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
    monkeypatch.setattr(
        main,
        "fetch_jobs_data",
        lambda: pytest.fail("Invalid analysis type must be rejected before fetching jobs"),
    )
    client = TestClient(main.app)
    params = {"analysis_type": "invalid", "organization_id": 7}

    response = client.get("/get_recommendations/1", params=params)
    print_get_request_and_response("/get_recommendations/1", params, response)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "analysis_type"]


def test_skill_gap_analysis_forwards_esco_context_to_preprocessor(monkeypatch):
    preprocess_calls = []
    context = {
        "employees_count": 2,
        "employee_ids": [10, 11],
        "esco_skill_ids": ["skill-2", "skill-1"],
        "esco_occupation_ids": ["occupation-2"],
    }
    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)
    monkeypatch.setattr(main, "get_employee_company_esco_context", lambda **kwargs: context)

    def fake_preprocess(result, **kwargs):
        preprocess_calls.append((result, kwargs))
        return fake_analysis_response()

    monkeypatch.setattr(skills_analysis, "preprocess_data", fake_preprocess)
    client = TestClient(main.app)

    response = client.get(
        "/skill-gap-analysis/42",
        params={"organization_id": 7, "load_files": False},
    )

    assert response.status_code == 200
    assert preprocess_calls == [
        (
            fake_jobs_response(),
            {
                "load_files": False,
                "create_visualizations": False,
                "company_skill_ids": ["skill-2", "skill-1"],
                "company_occupation_ids": ["occupation-2"],
            },
        )
    ]


def test_skill_gap_endpoint_classifies_complex_jobs_without_data_loss(monkeypatch):
    jobs_response = load_complex_jobs_response()
    split_ids = {}
    monkeypatch.setattr(main, "fetch_jobs_data", lambda: jobs_response)
    monkeypatch.setattr(
        main,
        "get_employee_company_esco_context",
        lambda **kwargs: {
            "employees_count": 4,
            "employee_ids": [101, 102, 103, 104],
            "esco_skill_ids": ["esco:skill:python", 301, "esco:skill:cloud"],
            "esco_occupation_ids": ["esco:occupation:data-engineer"],
        },
    )

    def preprocess_complex_jobs(result, **kwargs):
        jobs = pd.DataFrame(result["items"])
        company, competition = skills_analysis._split_company_competition(
            jobs,
            my_company_rows=3,
            company_skill_ids=kwargs["company_skill_ids"],
            company_occupation_ids=kwargs["company_occupation_ids"],
        )
        split_ids["company"] = company["id"].tolist()
        split_ids["competition"] = competition["id"].tolist()
        return {
            "my_company_data": company,
            "competition_data": competition,
            "comparison": {},
        }

    monkeypatch.setattr(skills_analysis, "preprocess_data", preprocess_complex_jobs)
    client = TestClient(main.app)

    response = client.get("/skill-gap-analysis/1", params={"organization_id": 7})

    assert response.status_code == 200
    assert response.json()["count"] == 15
    assert response.json()["analysis_results"]["my_company_shape"] == [6, 4]
    assert response.json()["analysis_results"]["competition_shape"] == [9, 4]
    assert split_ids == {
        "company": [1001, 1003, 1004, 1005, 1013, 1014],
        "competition": [1002, 1006, 1007, 1008, 1009, 1010, 1011, 1012, 1015],
    }
    assert sorted(split_ids["company"] + split_ids["competition"]) == list(range(1001, 1016))


@pytest.mark.parametrize(
    ("analysis_type", "selected_module", "unselected_module"),
    [
        ("skills", skills_analysis, jobs_analysis),
        ("jobs", jobs_analysis, skills_analysis),
    ],
)
def test_recommendations_dispatches_only_selected_analysis(
    monkeypatch,
    analysis_type,
    selected_module,
    unselected_module,
):
    selected_calls = []
    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)
    monkeypatch.setattr(
        main,
        "get_employee_company_esco_context",
        lambda **kwargs: {
            "employees_count": 1,
            "employee_ids": [10],
            "esco_skill_ids": ["skill-1"],
            "esco_occupation_ids": ["occupation-1"],
        },
    )

    def selected_preprocess(result, **kwargs):
        selected_calls.append((result, kwargs))
        return fake_analysis_response()

    monkeypatch.setattr(selected_module, "preprocess_data", selected_preprocess)
    monkeypatch.setattr(
        unselected_module,
        "preprocess_data",
        lambda *args, **kwargs: pytest.fail("Unselected analysis preprocessor was called"),
    )
    client = TestClient(main.app)

    response = client.get(
        "/get_recommendations/1",
        params={"analysis_type": analysis_type, "organization_id": 7, "load_files": True},
    )

    assert response.status_code == 200
    assert selected_calls == [
        (
            fake_jobs_response(),
            {
                "load_files": True,
                "create_visualizations": False,
                "company_skill_ids": ["skill-1"],
                "company_occupation_ids": ["occupation-1"],
            },
        )
    ]


def test_gap_analysis_can_disable_employee_management(monkeypatch):
    preprocess_calls = []
    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)
    monkeypatch.setattr(
        main,
        "get_employee_company_esco_context",
        lambda **kwargs: pytest.fail("Employee Management must not be called when disabled"),
    )

    def fake_preprocess(result, **kwargs):
        preprocess_calls.append(kwargs)
        return fake_analysis_response()

    monkeypatch.setattr(skills_analysis, "preprocess_data", fake_preprocess)
    client = TestClient(main.app)

    response = client.get(
        "/skill-gap-analysis/1",
        params={"use_employee_management": False},
    )

    assert response.status_code == 200
    assert preprocess_calls == [
        {
            "load_files": True,
            "create_visualizations": False,
            "company_skill_ids": [],
            "company_occupation_ids": [],
        }
    ]
    assert response.json()["analysis_results"]["company_context"] == {
        "source": "disabled",
        "employees_count": 0,
        "employee_ids_count": 0,
        "company_esco_skills_count": 0,
        "company_esco_occupations_count": 0,
    }


def test_gap_analysis_handles_empty_employee_management_context(monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)
    monkeypatch.setattr(
        main,
        "get_employee_company_esco_context",
        lambda **kwargs: {
            "employees_count": 0,
            "employee_ids": [],
            "esco_skill_ids": [],
            "esco_occupation_ids": [],
        },
    )
    monkeypatch.setattr(skills_analysis, "preprocess_data", lambda *args, **kwargs: fake_analysis_response())
    client = TestClient(main.app)

    response = client.get("/skill-gap-analysis/1", params={"organization_id": 7})

    assert response.status_code == 200
    assert response.json()["analysis_results"]["company_context"] == {
        "source": "employee-management",
        "employees_count": 0,
        "employee_ids_count": 0,
        "company_esco_skills_count": 0,
        "company_esco_occupations_count": 0,
    }


def test_gap_analysis_reports_server_error_when_employee_management_fails(monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs_data", fake_jobs_response)

    def fail_employee_management(**kwargs):
        raise RuntimeError("Employee Management unavailable")

    monkeypatch.setattr(main, "get_employee_company_esco_context", fail_employee_management)
    monkeypatch.setattr(
        skills_analysis,
        "preprocess_data",
        lambda *args, **kwargs: pytest.fail("Analysis must not run without company context"),
    )
    client = TestClient(main.app, raise_server_exceptions=False)

    response = client.get("/skill-gap-analysis/1", params={"organization_id": 7})

    assert response.status_code == 500


@pytest.mark.parametrize(
    ("path", "params", "location"),
    [
        ("/skill-gap-analysis/not-an-id", {}, ["path", "item_id"]),
        ("/skill-gap-analysis/1", {"organization_id": "invalid"}, ["query", "organization_id"]),
        ("/skill-gap-analysis/1", {"load_files": "invalid"}, ["query", "load_files"]),
        (
            "/skill-gap-analysis/1",
            {"use_employee_management": "invalid"},
            ["query", "use_employee_management"],
        ),
    ],
)
def test_gap_analysis_rejects_invalid_path_and_query_values(path, params, location):
    response = TestClient(main.app).get(path, params=params)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == location


def test_build_analysis_response_serializes_samples_and_comparisons():
    analysis_results = {
        "my_company_data": pd.DataFrame({"skill": ["python", "sql"]}),
        "competition_data": pd.DataFrame({"skill": ["java"]}),
        "comparison": {
            "missing": pd.DataFrame({"skill": ["java"]}),
            "covered": pd.DataFrame(columns=["skill"]),
        },
    }

    response = main.build_analysis_response(
        {"count": 3},
        analysis_results,
        company_context=None,
    )

    assert response == {
        "count": 3,
        "analysis_results": {
            "my_company_shape": (2, 1),
            "competition_shape": (1, 1),
            "my_company_sample": {"skill": {0: "python", 1: "sql"}},
            "comparison_summary": {
                "missing": {"skill": {0: "java"}},
                "covered": "No data",
            },
        },
    }
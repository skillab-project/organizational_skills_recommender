from fastapi.testclient import TestClient

import main


client = TestClient(main.app)


def test_health_endpoint_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_competitors_proxies_request(monkeypatch):
    monkeypatch.setattr(
        main.tracker_client,
        "list_competitors",
        lambda filters: {"items": [{"id": 7, "filters": filters}]},
    )

    response = client.post("/api/competitors", json={"user_organization_ids": [1]})

    assert response.status_code == 200
    assert response.json()["items"][0] == {"id": 7, "filters": {"user_organization_ids": [1]}}


def test_start_skills_gap_analysis_submits_background_task(monkeypatch):
    captured = {}

    def _submit_task(analysis_type, fn, *args, meta=None, **kwargs):
        captured["analysis_type"] = analysis_type
        captured["fn_name"] = fn.__name__
        captured["meta"] = meta
        captured["kwargs"] = kwargs
        return "skills_gap_test_123"

    monkeypatch.setattr(main.task_manager, "submit_task", _submit_task)

    response = client.post(
        "/api/competitors/analysis/skills-gap/start",
        json={
            "user_organization_id": 11,
            "competitor_organization_ids": [21, 22],
            "parameters": {"n_skills": 25},
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "task_id": "skills_gap_test_123",
        "status": "PENDING",
        "message": "Skills gap analysis task started successfully",
        "user_organization_id": 11,
        "competitor_count": 2,
    }
    assert captured["analysis_type"] == "skills_gap"
    assert captured["fn_name"] == "run_skills_gap_analysis"
    assert captured["meta"] == {"analysis_type": "skills-gap"}
    assert captured["kwargs"]["user_org_id"] == 11
    assert captured["kwargs"]["competitor_org_ids"] == [21, 22]
    assert captured["kwargs"]["n_skills"] == 25


def test_get_task_results_translates_incomplete_task(monkeypatch):
    monkeypatch.setattr(
        main.task_manager,
        "get_results",
        lambda _task_id: (_ for _ in ()).throw(ValueError("Task still running")),
    )

    response = client.get("/api/competitors/analysis/tasks/task-1/results")

    assert response.status_code == 400
    assert response.json() == {"detail": "Task still running"}


def test_upload_employee_profiles_delegates_to_service(monkeypatch):
    monkeypatch.setattr(
        main.recruitment_service,
        "register_employees",
        lambda company_id, employees: {
            "dataset_id": "employees_test_1",
            "company_id": company_id,
            "employees_count": len(employees),
            "departments": ["Engineering"],
        },
    )

    response = client.post(
        "/api/recruitment/employees/upload",
        json={
            "company_id": "org-1",
            "employees": [
                {
                    "employee_id": "E-1",
                    "full_name": "Alice Example",
                    "department": "Engineering",
                    "skills": [{"skill_label": "Python", "proficiency": 4}],
                }
            ],
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "dataset_id": "employees_test_1",
        "company_id": "org-1",
        "employees_count": 1,
        "departments": ["Engineering"],
    }
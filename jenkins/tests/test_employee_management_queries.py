import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = PROJECT_ROOT / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

import external_queries  # noqa: E402
import workforce_recommender  # noqa: E402


def load_employee_management_responses() -> dict:
    fixture_path = Path(__file__).with_name("employee_management_responses.json")
    return json.loads(fixture_path.read_text())


def configure_employee_management_get(monkeypatch, responses: dict, requested_paths: list[str]) -> None:
    def fake_get(path, **kwargs):
        requested_paths.append(path)
        if path == "/organizations/7":
            return responses["organization"]
        if path == "/departments/11":
            return responses["department"]
        if path == "/organizations/7/employees":
            return responses["organizationEmployees"]
        if path == "/departments/11/employees":
            return responses["departmentEmployees"]
        if path == "/employees/101/skill-entries/latest":
            return responses["latestSkillEntries"]["101"]
        if path.startswith("/skills/"):
            return responses["skills"][path.rsplit("/", 1)[-1]]
        if path.startswith("/occupations/"):
            return responses["occupations"][path.rsplit("/", 1)[-1]]
        raise AssertionError(f"Unexpected Employee Management path: {path}")

    external_queries.api_get_employee_mgmt_skill.cache_clear()
    external_queries.api_get_employee_mgmt_occupation.cache_clear()
    monkeypatch.setattr(external_queries, "_employee_mgmt_get", fake_get)


def test_department_profile_uses_employee_management_dtos(monkeypatch):
    responses = load_employee_management_responses()
    requested_paths: list[str] = []
    configure_employee_management_get(monkeypatch, responses, requested_paths)

    profiles = external_queries.get_employee_management_profiles(
        organization_id=7,
        department_id=11,
        user_organization="7",
    )

    assert requested_paths == [
        "/departments/11/employees",
        "/employees/101/skill-entries/latest",
        "/skills/301",
        "/skills/302",
    ]
    assert profiles == [
        {
            "employee_id": "101",
            "name": "Alex P.",
            "current_role": "Machine Learning Engineer",
            "description": "",
            "skills": ["Python programming", "Machine learning"],
        }
    ]


def test_organization_context_uses_employee_management_dtos(monkeypatch):
    responses = load_employee_management_responses()
    requested_paths: list[str] = []
    configure_employee_management_get(monkeypatch, responses, requested_paths)

    context = external_queries.get_employee_company_esco_context(
        organization_id=7,
        user_organization="7",
    )

    assert requested_paths == [
        "/organizations/7/employees",
        "/occupations/501",
        "/employees/101/skill-entries/latest",
        "/skills/301",
        "/skills/302",
    ]
    assert context == {
        "employees_count": 1,
        "employee_ids": [101],
        "esco_skill_ids": [
            "http://data.europa.eu/esco/skill/machine-learning",
            "http://data.europa.eu/esco/skill/python",
        ],
        "esco_occupation_ids": [
            "http://data.europa.eu/esco/occupation/machine-learning-engineer",
        ],
    }


def test_objectives_use_organization_and_department_dtos(monkeypatch):
    responses = load_employee_management_responses()
    requested_paths: list[str] = []
    configure_employee_management_get(monkeypatch, responses, requested_paths)

    objectives = external_queries.get_employee_management_objectives(
        organization_id=7,
        department_id=11,
        user_organization="7",
    )

    assert requested_paths == ["/organizations/7", "/departments/11"]
    assert objectives == {
        "organization_id": 7,
        "department_id": 11,
        "company_objectives": [
            "Expand service capabilities by adopting AI technologies and building internal AI expertise, transforming the Software Engineer role into an AI Engineer capable of delivering AI-enabled solutions to clients. Initial focus use cases include document processing, internal copilots, and customer support assistants."
        ],
        "department_objectives": [
            "Build a pilot AI engineering team by defining the AI Engineer role and developing the capabilities needed to deliver AI-based services to clients."
        ],
    }


def test_profiles_skip_malformed_entries_and_dedupe_resolved_skill_labels(monkeypatch):
    responses = load_employee_management_responses()
    responses["departmentEmployees"] = [
        None,
        {
            "id": 101,
            "firstName": None,
            "lastName": " ",
            "occupationTitle": None,
        },
    ]
    responses["latestSkillEntries"]["101"] = [
        None,
        {"skillId": "not-an-id"},
        {"skillId": 301},
        {"skillId": 302},
    ]
    responses["skills"]["302"]["name"] = "Python programming"
    requested_paths: list[str] = []
    configure_employee_management_get(monkeypatch, responses, requested_paths)

    profiles = external_queries.get_employee_management_profiles(
        organization_id=7,
        department_id=11,
    )

    assert requested_paths == [
        "/departments/11/employees",
        "/employees/101/skill-entries/latest",
        "/skills/301",
        "/skills/302",
    ]
    assert profiles == [
        {
            "employee_id": "101",
            "name": "101",
            "current_role": "",
            "description": "",
            "skills": ["Python programming"],
        }
    ]


def test_objectives_ignore_null_and_non_string_values(monkeypatch):
    responses = load_employee_management_responses()
    responses["organization"]["objectives"] = None
    responses["department"]["objectives"] = ["  Build AI engineering capabilities.  ", 42, None]
    requested_paths: list[str] = []
    configure_employee_management_get(monkeypatch, responses, requested_paths)

    objectives = external_queries.get_employee_management_objectives(
        organization_id=7,
        department_id=11,
    )

    assert requested_paths == ["/organizations/7", "/departments/11"]
    assert objectives["company_objectives"] == []
    assert objectives["department_objectives"] == ["Build AI engineering capabilities."]


def test_resolved_objectives_preserve_multiple_api_values(monkeypatch):
    monkeypatch.setattr(
        workforce_recommender,
        "get_employee_management_objectives",
        lambda **kwargs: {
            "company_objectives": ["Company expansion", "company expansion", "New market"],
            "department_objectives": ["Build AI team", "Improve delivery"],
        },
    )
    request = workforce_recommender.WorkforceRecommendationRequest(
        organization_id=7,
        department_id=11,
    )

    objective = workforce_recommender.resolve_employee_management_objectives(request)

    assert objective.model_dump() == {
        "company_objectives": ["Company expansion", "New market"],
        "department_objectives": ["Build AI team", "Improve delivery"],
    }
    assert workforce_recommender.build_query_keywords(objective) == [
        "Company expansion",
        "New market",
        "Build AI team",
        "Improve delivery",
    ]


def test_profile_keeps_employee_when_skill_enrichment_fails(monkeypatch):
    responses = load_employee_management_responses()
    requested_paths: list[str] = []
    configure_employee_management_get(monkeypatch, responses, requested_paths)

    def fail_skill_lookup(skill_id, **kwargs):
        raise RuntimeError("skill service unavailable")

    monkeypatch.setattr(external_queries, "api_get_employee_mgmt_skill", fail_skill_lookup)

    profiles = external_queries.get_employee_management_profiles(organization_id=7)

    assert profiles == [
        {
            "employee_id": "101",
            "name": "Alex P.",
            "current_role": "Machine Learning Engineer",
            "description": "",
            "skills": [],
        }
    ]


def test_esco_context_skips_malformed_records_and_partial_lookup_failures(monkeypatch):
    employees = [
        None,
        {"id": "invalid", "occupationId": "invalid"},
        {"id": 101, "occupationId": 501},
        {"id": 102, "occupationId": 502},
    ]
    monkeypatch.setattr(
        external_queries,
        "api_get_organization_employees",
        lambda **kwargs: employees,
    )

    def fake_occupation(occupation_id, **kwargs):
        if occupation_id == 502:
            raise RuntimeError("occupation lookup failed")
        return {"escoId": "occupation-501"}

    def fake_entries(employee_id, **kwargs):
        if employee_id == 102:
            raise RuntimeError("skill entries unavailable")
        return [None, {"skillId": "invalid"}, {"skillId": 301}, {"skillId": 302}]

    def fake_skill(skill_id, **kwargs):
        if skill_id == 302:
            raise RuntimeError("skill lookup failed")
        return {"escoId": "skill-301"}

    monkeypatch.setattr(external_queries, "api_get_employee_mgmt_occupation", fake_occupation)
    monkeypatch.setattr(external_queries, "api_get_employee_latest_skill_entries", fake_entries)
    monkeypatch.setattr(external_queries, "api_get_employee_mgmt_skill", fake_skill)

    context = external_queries.get_employee_company_esco_context(organization_id=7)

    assert context == {
        "employees_count": 4,
        "employee_ids": [101, 102],
        "esco_skill_ids": ["skill-301"],
        "esco_occupation_ids": ["occupation-501"],
    }


def test_empty_employee_scope_returns_empty_profiles_and_context(monkeypatch):
    monkeypatch.setattr(
        external_queries,
        "api_get_organization_employees",
        lambda **kwargs: [],
    )

    assert external_queries.get_employee_management_profiles(organization_id=7) == []
    assert external_queries.get_employee_company_esco_context(organization_id=7) == {
        "employees_count": 0,
        "employee_ids": [],
        "esco_skill_ids": [],
        "esco_occupation_ids": [],
    }
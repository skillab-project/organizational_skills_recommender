import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = PROJECT_ROOT / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

import main  # noqa: E402


def load_payload() -> dict:
    test_dir = Path(__file__).resolve().parent
    other_inputs = json.loads((test_dir / "workforce_recommender_inputs.json").read_text())
    return {
        "organization_id": 7,
        "department_id": 11,
        **{key: value for key, value in other_inputs.items() if key != "objective"},
    }


def print_request_and_response(payload: dict, response) -> None:
    print(f"\nENDPOINT: POST {response.request.url}")
    print("REQUEST BODY:")
    print(json.dumps(payload, indent=2, sort_keys=True))
    print("RESPONSE BODY:")
    print(json.dumps(response.json(), indent=2, sort_keys=True))


def test_workforce_gap_recommendation_prefers_reskilling(monkeypatch):
    payload = load_payload()
    received_requests = []

    def fake_recommendation_strategy(request_model):
        request_data = request_model.model_dump()
        received_requests.append(request_data)
        assert "objective" not in request_data
        return {
            "objective": {
                "company_objectives": ["Company objective from Employee Management"],
                "department_objectives": ["Department objective from Employee Management"],
            },
            "target_role": {
                "id": "http://data.europa.eu/esco/occupation/test-role",
                "label": "ai solutions engineer",
            },
            "market_insights": {
                "query_keywords": ["AI Solutions Engineer", "Build an internal AI knowledge assistant"],
                "jobs_analyzed": 12,
                "total_market_matches": 12,
                "top_market_skills": [
                    "natural language processing",
                    "large language models",
                    "Python programming",
                    "cloud architecture",
                ],
                "gap_skills": [
                    "cloud architecture",
                ],
            },
            "company_snapshot": {
                "employee_count": 3,
                "covered_skills": [
                    "natural language processing",
                    "large language models",
                    "Python programming",
                ],
            },
            "recommendation": {
                "action": "reskill",
                "reason": "Nikos T. already covers 75% of the target skill set and is the fastest internal path to the objective.",
                "recommended_employee": {
                    "employee_id": "emp-3",
                    "name": "Nikos T.",
                    "current_role": "Machine Learning Engineer",
                    "overlap_ratio": 0.75,
                    "role_similarity": 0.4,
                    "readiness_score": 0.645,
                    "matched_skills": [
                        "natural language processing",
                        "large language models",
                        "Python programming",
                    ],
                    "missing_skills": [
                        "cloud architecture",
                    ],
                    "skills": [
                        "natural language processing",
                        "large language models",
                        "Python programming",
                        "deep learning",
                    ],
                },
                "external_hiring_profile": None,
            },
            "employees": [],
        }

    monkeypatch.setattr(main, "recommend_workforce_strategy", fake_recommendation_strategy)
    client = TestClient(main.app)

    response = client.post("/workforce-gap-recommendation", json=payload)
    print_request_and_response(payload, response)

    assert response.status_code == 200
    body = response.json()
    assert body["recommendation"]["action"] == "reskill"
    assert body["recommendation"]["recommended_employee"]["employee_id"] == "emp-3"
    assert body["recommendation"]["external_hiring_profile"] is None
    assert body["target_role"]["label"] == "ai solutions engineer"
    assert received_requests == [{**payload, "test": None}]


def test_workforce_gap_recommendation_prefers_external_hiring(monkeypatch):
    payload = load_payload()

    def fake_recommendation_strategy(request_model):
        request_data = request_model.model_dump()
        assert "objective" not in request_data
        return {
            "objective": {
                "company_objectives": ["Company objective from Employee Management"],
                "department_objectives": ["Department objective from Employee Management"],
            },
            "target_role": {
                "id": "http://data.europa.eu/esco/occupation/test-role",
                "label": "ai solutions engineer",
            },
            "market_insights": {
                "query_keywords": ["AI Solutions Engineer", "Build an internal AI knowledge assistant"],
                "jobs_analyzed": 25,
                "total_market_matches": 25,
                "top_market_skills": [
                    "natural language processing",
                    "large language models",
                    "cloud architecture",
                    "vector databases",
                    "retrieval augmented generation",
                ],
                "gap_skills": [
                    "cloud architecture",
                    "vector databases",
                    "retrieval augmented generation",
                ],
            },
            "company_snapshot": {
                "employee_count": 3,
                "covered_skills": [
                    "natural language processing",
                    "large language models",
                ],
            },
            "recommendation": {
                "action": "external_hire",
                "reason": "The strongest internal candidate covers only 40% of the target skill set, so hiring is lower risk.",
                "recommended_employee": None,
                "external_hiring_profile": {
                    "role": "ai solutions engineer",
                    "priority_skills": [
                        "cloud architecture",
                        "vector databases",
                        "retrieval augmented generation",
                    ],
                    "top_candidates": [
                        {
                            "profile_id": 101,
                            "name": "Alex P.",
                            "current_role": "Senior ML Engineer",
                            "source": "revelio",
                            "match_ratio": 0.81,
                            "matched_skills": ["cloud architecture", "vector databases", "retrieval augmented generation"],
                            "skills": ["cloud architecture", "vector databases", "retrieval augmented generation", "Python programming"],
                        }
                    ],
                    "recommended_candidate": {
                        "profile_id": 101,
                        "name": "Alex P.",
                        "current_role": "Senior ML Engineer",
                        "source": "revelio",
                        "match_ratio": 0.81,
                        "matched_skills": ["cloud architecture", "vector databases", "retrieval augmented generation"],
                        "skills": ["cloud architecture", "vector databases", "retrieval augmented generation", "Python programming"],
                    },
                },
            },
            "employees": [],
        }

    monkeypatch.setattr(main, "recommend_workforce_strategy", fake_recommendation_strategy)
    client = TestClient(main.app)

    response = client.post("/workforce-gap-recommendation", json=payload)
    print_request_and_response(payload, response)

    assert response.status_code == 200
    body = response.json()
    assert body["recommendation"]["action"] == "external_hire"
    assert body["recommendation"]["recommended_employee"] is None
    assert body["recommendation"]["external_hiring_profile"]["role"] == "ai solutions engineer"
    assert body["recommendation"]["external_hiring_profile"]["recommended_candidate"]["profile_id"] == 101


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        (
            {
                "organization_id": 7,
                "objective": {"company_objective": "This must be fetched from Employee Management."},
            },
            "objective",
        ),
        (
            {
                "organization_id": 7,
                "employees": [{"id": 101, "firstName": "Alex"}],
            },
            "employees",
        ),
        ({"department_id": 11}, "organization_id"),
        ({"organization_id": "not-an-id"}, "organization_id"),
        ({"organization_id": 0}, "organization_id"),
        ({"organization_id": 7, "department_id": -1}, "department_id"),
        ({"organization_id": 7, "market_page_size": 0}, "market_page_size"),
        ({"organization_id": 7, "market_page_size": 1001}, "market_page_size"),
        ({"organization_id": 7, "top_market_skills": 0}, "top_market_skills"),
        ({"organization_id": 7, "top_market_skills": 101}, "top_market_skills"),
        ({"organization_id": 7, "reskill_threshold": -0.1}, "reskill_threshold"),
        ({"organization_id": 7, "reskill_threshold": 1.1}, "reskill_threshold"),
    ],
)
def test_workforce_gap_recommendation_rejects_invalid_or_legacy_request_data(payload, field):
    client = TestClient(main.app)

    response = client.post("/workforce-gap-recommendation", json=payload)
    print_request_and_response(payload, response)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]

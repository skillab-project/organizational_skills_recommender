import sys
from pathlib import Path

import pytest
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = PROJECT_ROOT / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

import external_queries  # noqa: E402


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self.payload = payload
        self.text = text

    def json(self):
        return self.payload


def test_headers_use_explicit_credentials_over_environment_defaults(monkeypatch):
    monkeypatch.setattr(external_queries, "EMPLOYEE_MANAGEMENT_TOKEN", "default-token")
    monkeypatch.setattr(
        external_queries,
        "EMPLOYEE_MANAGEMENT_USER_ORGANIZATION",
        "default-organization",
    )

    headers = external_queries._employee_mgmt_headers(
        token="request-token",
        user_organization="request-organization",
    )

    assert headers == {
        "Authorization": "Bearer request-token",
        "X-User-Organization": "request-organization",
    }


def test_headers_omit_unconfigured_optional_credentials(monkeypatch):
    monkeypatch.setattr(external_queries, "EMPLOYEE_MANAGEMENT_TOKEN", None)
    monkeypatch.setattr(external_queries, "EMPLOYEE_MANAGEMENT_USER_ORGANIZATION", None)

    assert external_queries._employee_mgmt_headers() == {}


@pytest.mark.parametrize(
    ("configured_url", "expected"),
    [
        (
            "https://portal.example/employee-management/",
            ["https://portal.example/employee-management", "https://portal.example"],
        ),
        (
            "https://portal.example",
            ["https://portal.example", "https://portal.example/employee-management"],
        ),
    ],
)
def test_base_urls_support_prefixed_and_root_deployments(monkeypatch, configured_url, expected):
    monkeypatch.setattr(external_queries, "EMPLOYEE_MANAGEMENT_API", configured_url)

    assert external_queries._build_employee_mgmt_base_urls() == expected


def test_get_retries_alternate_base_url_and_forwards_request_options(monkeypatch):
    monkeypatch.setattr(
        external_queries,
        "EMPLOYEE_MANAGEMENT_API",
        "https://portal.example/employee-management",
    )
    calls = []
    responses = [
        FakeResponse(404, text="not found"),
        FakeResponse(200, payload={"id": 7}),
    ]

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return responses.pop(0)

    monkeypatch.setattr(external_queries.requests, "get", fake_get)

    result = external_queries._employee_mgmt_get(
        "/organizations/7",
        params={"include": "objectives"},
        token="token",
        user_organization="tenant",
    )

    assert result == {"id": 7}
    assert [call[0] for call in calls] == [
        "https://portal.example/employee-management/organizations/7",
        "https://portal.example/organizations/7",
    ]
    assert calls[0][1] == {
        "params": {"include": "objectives"},
        "headers": {
            "Authorization": "Bearer token",
            "X-User-Organization": "tenant",
        },
        "timeout": 30,
    }


@pytest.mark.parametrize("status_code", [401, 403])
def test_get_does_not_retry_authentication_failures(monkeypatch, status_code):
    monkeypatch.setattr(external_queries, "EMPLOYEE_MANAGEMENT_API", "https://portal.example")
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return FakeResponse(status_code, text="access denied")

    monkeypatch.setattr(external_queries.requests, "get", fake_get)

    with pytest.raises(requests.HTTPError, match=f"{status_code}: access denied"):
        external_queries._employee_mgmt_get("/organizations/7")

    assert calls == ["https://portal.example/organizations/7"]


def test_get_reports_all_failed_base_urls(monkeypatch):
    monkeypatch.setattr(external_queries, "EMPLOYEE_MANAGEMENT_API", "https://portal.example")
    monkeypatch.setattr(
        external_queries.requests,
        "get",
        lambda url, **kwargs: FakeResponse(503, text="unavailable"),
    )

    with pytest.raises(requests.HTTPError) as error:
        external_queries._employee_mgmt_get("/employees")

    message = str(error.value)
    assert "https://portal.example/employees -> 503" in message
    assert "https://portal.example/employee-management/employees -> 503" in message


def test_organization_employees_accepts_paginated_content(monkeypatch):
    employees = [{"id": 101}]
    monkeypatch.setattr(
        external_queries,
        "_employee_mgmt_get",
        lambda *args, **kwargs: {"content": employees, "totalElements": 1},
    )

    assert external_queries.api_get_organization_employees(organization_id=7) == employees


@pytest.mark.parametrize("payload", [{}, {"content": None}, "invalid", None])
def test_employee_collection_wrappers_reject_non_list_shapes(monkeypatch, payload):
    monkeypatch.setattr(
        external_queries,
        "_employee_mgmt_get",
        lambda *args, **kwargs: payload,
    )

    assert external_queries.api_get_organization_employees(organization_id=7) == []
    assert external_queries.api_get_department_employees(11) == []
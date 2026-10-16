import os
import time
import requests
import logging
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Set, Union
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # Console output
        logging.FileHandler('integration_external_queries.log')  # File output
    ]
)
logger = logging.getLogger(__name__)


def load_env_file() -> None:
    """Load environment variables from the project-level .env file if present."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()

API = os.getenv("SKILLAB_TRACKER_API", "https://skillab-tracker.csd.auth.gr/api")
USERNAME = os.getenv("SKILLAB_TRACKER_USERNAME")
PASSWORD = os.getenv("SKILLAB_TRACKER_PASSWORD")
TRACKER_TIMEOUT_SECONDS = int(os.getenv("SKILLAB_TRACKER_TIMEOUT_SECONDS", 300))
TRACKER_MAX_RETRIES = int(os.getenv("SKILLAB_TRACKER_MAX_RETRIES", 2))
TRACKER_RETRY_BACKOFF_SECONDS = int(os.getenv("SKILLAB_TRACKER_RETRY_BACKOFF_SECONDS", 15))
TRACKER_RETRY_STATUSES = {502, 503, 504}


def _tracker_post(path: str, *, params: dict, headers: dict, data: list) -> requests.Response:
    """POST to the Tracker API, retrying gateway errors, timeouts and connection drops."""
    attempts = max(TRACKER_MAX_RETRIES, 0) + 1
    for attempt in range(1, attempts + 1):
        try:
            resp = requests.post(
                f"{API}{path}",
                params=params,
                headers=headers,
                data=data,
                timeout=TRACKER_TIMEOUT_SECONDS,
            )
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            if attempt >= attempts:
                raise
            logger.warning(f"Tracker {path} attempt {attempt}/{attempts} failed ({exc}), retrying")
        else:
            if resp.status_code not in TRACKER_RETRY_STATUSES or attempt >= attempts:
                return resp
            logger.warning(
                f"Tracker {path} attempt {attempt}/{attempts} returned {resp.status_code}, retrying"
            )
        time.sleep(TRACKER_RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError("unreachable")  # pragma: no cover

def _first_environment_value(*names: str, default: Optional[str] = None) -> Optional[str]:
    """Return the first configured non-empty environment value."""
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return default


EMPLOYEE_MANAGEMENT_API = _first_environment_value(
    "SKILLAB_EMPLOYEE_MANAGEMENT_API",
    "SKILLAB_EMPLOYEE_MGMT_API",
    default="https://portal.skillab-project.eu/employee-management",
)
EMPLOYEE_MANAGEMENT_TOKEN = _first_environment_value(
    "SKILLAB_EMPLOYEE_MANAGEMENT_TOKEN",
    "SKILLAB_EMPLOYEE_MGMT_TOKEN",
)
EMPLOYEE_MANAGEMENT_USER_ORGANIZATION = _first_environment_value(
    "SKILLAB_EMPLOYEE_MANAGEMENT_USER_ORGANIZATION",
    "SKILLAB_EMPLOYEE_MGMT_USER_ORGANIZATION",
)
EMPLOYEE_MANAGEMENT_TIMEOUT_SECONDS = 30


def _build_employee_mgmt_base_urls() -> List[str]:
    """Build candidate base URLs to support both prefixed and root-host setups."""
    raw_base = EMPLOYEE_MANAGEMENT_API.rstrip("/")
    candidates: List[str] = [raw_base]

    if raw_base.endswith("/employee-management"):
        candidates.append(raw_base[: -len("/employee-management")])
    else:
        candidates.append(f"{raw_base}/employee-management")

    # De-duplicate while preserving order.
    unique_candidates: List[str] = []
    seen = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        unique_candidates.append(candidate)
    return unique_candidates


def ensure_tracker_credentials() -> None:
    if not USERNAME or not PASSWORD:
        raise RuntimeError(
            "Missing tracker credentials. Set SKILLAB_TRACKER_USERNAME and "
            "SKILLAB_TRACKER_PASSWORD in the environment or .env file."
        )


def _employee_mgmt_headers(
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    resolved_token = token or EMPLOYEE_MANAGEMENT_TOKEN
    if resolved_token:
        headers["Authorization"] = f"Bearer {resolved_token}"
    resolved_organization = user_organization or EMPLOYEE_MANAGEMENT_USER_ORGANIZATION
    if resolved_organization:
        headers["X-User-Organization"] = str(resolved_organization)
    return headers


def _employee_mgmt_get(
    path: str,
    *,
    params: Optional[Dict[str, Union[str, int]]] = None,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> Union[Dict, List]:
    logger.info(f"user_organization {user_organization}")
    headers = _employee_mgmt_headers(token=token, user_organization=user_organization)
    errors: List[str] = []

    for base_url in _build_employee_mgmt_base_urls():
        url = f"{base_url}{path}"
        logger.info(f"Calling employee management API: GET {url}")
        logger.info(f"Params {params}")
        logger.info(f"Headers {headers}")
        resp = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=EMPLOYEE_MANAGEMENT_TIMEOUT_SECONDS,
        )
        logger.info(f"Employee management response status: {resp.status_code}")
        if resp.status_code == 200:
            return resp.json()
        errors.append(f"{url} -> {resp.status_code}: {resp.text}")
        # Stop early for auth errors because retries on another base URL won't help.
        if resp.status_code in (401, 403):
            break

    raise requests.HTTPError(
        "Employee management GET failed for all base URLs. " + " | ".join(errors)
    )


def api_get_organization_employees(
    *,
    organization_id: Optional[int] = None,
    user_organization: Optional[str] = None,
    token: Optional[str] = None,
) -> List[dict]:
    """Get employees for an organization, or all employees when no org context is provided."""
    if organization_id is not None:
        result = _employee_mgmt_get(
            f"/organizations/{organization_id}/employees",
            token=token,
            user_organization=user_organization,
        )
    else:
        result = _employee_mgmt_get(
            "/employees",
            token=token,
            user_organization=user_organization,
        )

    if isinstance(result, list):
        return result
    if isinstance(result, dict) and isinstance(result.get("content"), list):
        return result["content"]
    return []


def api_get_organization(
    organization_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> dict:
    """Get an organization, including its pre-extracted objectives."""
    result = _employee_mgmt_get(
        f"/organizations/{organization_id}",
        token=token,
        user_organization=user_organization,
    )
    return result if isinstance(result, dict) else {}


def api_get_organizations(
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[dict]:
    """List all organizations from the employee-management API."""
    result = _employee_mgmt_get(
        "/organizations",
        token=token,
        user_organization=user_organization,
    )
    if isinstance(result, list):
        return result
    if isinstance(result, dict) and isinstance(result.get("content"), list):
        return result["content"]
    return []


def resolve_organization_id_by_name(
    organization_name: str,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> int:
    """Resolve an organization ID by its name via GET /organizations.

    Args:
        organization_name: The organization name to search for (exact match).

    Returns:
        The integer organization ID.

    Raises:
        ValueError: If no organization matches the given name.
    """
    organizations = api_get_organizations(
        token=token,
        user_organization=user_organization,
    )
    for org in organizations:
        if isinstance(org, dict) and org.get("name") == organization_name:
            org_id = org.get("id")
            if isinstance(org_id, int):
                return org_id
    raise ValueError(
        f"No organization found with name '{organization_name}' "
        f"in employee-management (searched {len(organizations)} organizations)."
    )


def api_get_organization_departments(
    organization_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[dict]:
    """Get departments belonging to an organization."""
    result = _employee_mgmt_get(
        f"/organizations/{organization_id}/departments",
        token=token,
        user_organization=user_organization,
    )
    if isinstance(result, list):
        return result
    return []


def api_get_department(
    department_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> dict:
    """Get a department, including its pre-extracted objectives."""
    result = _employee_mgmt_get(
        f"/departments/{department_id}",
        token=token,
        user_organization=user_organization,
    )
    return result if isinstance(result, dict) else {}


def api_get_department_employees(
    department_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[dict]:
    """Get employees belonging to a department."""
    result = _employee_mgmt_get(
        f"/departments/{department_id}/employees",
        token=token,
        user_organization=user_organization,
    )
    if isinstance(result, list):
        return result
    return []


def get_employee_management_objectives(
    *,
    organization_id: Optional[int] = None,
    department_id: Optional[int] = None,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> dict:
    """Fetch organization and department objectives already stored by the service."""
    company_objectives: List[str] = []
    department_objectives: List[str] = []

    def normalize_objectives(payload: dict) -> List[str]:
        objectives = payload.get("objectives")
        if not isinstance(objectives, list):
            return []
        return [
            objective.strip()
            for objective in objectives
            if isinstance(objective, str) and objective.strip()
        ]

    if organization_id is not None:
        organization = api_get_organization(
            organization_id,
            token=token,
            user_organization=user_organization,
        )
        company_objectives = normalize_objectives(organization)

    if department_id is not None:
        department = api_get_department(
            department_id,
            token=token,
            user_organization=user_organization,
        )
        department_objectives = normalize_objectives(department)

    return {
        "organization_id": organization_id,
        "department_id": department_id,
        "company_objectives": company_objectives,
        "department_objectives": department_objectives,
    }


def get_employee_management_profiles(
    *,
    organization_id: int,
    department_id: Optional[int] = None,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[dict]:
    """Build recommender employee profiles exclusively from Employee Management."""
    if department_id is not None:
        employees = api_get_department_employees(
            department_id,
            token=token,
            user_organization=user_organization,
        )
    else:
        employees = api_get_organization_employees(
            organization_id=organization_id,
            user_organization=user_organization,
            token=token,
        )

    profiles: List[dict] = []
    for employee in employees:
        if not isinstance(employee, dict):
            continue
        employee_id = employee.get("id")
        if not isinstance(employee_id, int):
            continue

        skill_labels: List[str] = []
        try:
            entries = api_get_employee_latest_skill_entries(
                employee_id,
                token=token,
                user_organization=user_organization,
            )
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                skill_id = entry.get("skillId")
                if not isinstance(skill_id, int):
                    continue
                skill = api_get_employee_mgmt_skill(
                    skill_id,
                    token=token,
                    user_organization=user_organization,
                )
                label = skill.get("name") or skill.get("escoId")
                if label:
                    skill_labels.append(str(label))
        except Exception as exc:
            logger.warning(f"Failed to enrich employee {employee_id} skills: {exc}")

        first_name = str(employee.get("firstName") or "").strip()
        last_name = str(employee.get("lastName") or "").strip()
        name = " ".join(part for part in [first_name, last_name] if part).strip()

        profiles.append({
            "employee_id": str(employee_id),
            "name": name or str(employee_id),
            "current_role": str(employee.get("occupationTitle") or ""),
            "description": "",
            "skills": list(dict.fromkeys(skill_labels)),
        })

    return profiles


def api_get_employee_latest_skill_entries(
    employee_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[dict]:
    """Return latest skill entries for an employee from employee-management API."""
    result = _employee_mgmt_get(
        f"/employees/{employee_id}/skill-entries/latest",
        token=token,
        user_organization=user_organization,
    )
    if isinstance(result, list):
        return result
    return []


@lru_cache(maxsize=4096)
def api_get_employee_mgmt_skill(
    skill_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> dict:
    """Get a skill record by ID from employee-management API."""
    result = _employee_mgmt_get(
        f"/skills/{skill_id}",
        token=token,
        user_organization=user_organization,
    )
    return result if isinstance(result, dict) else {}


@lru_cache(maxsize=4096)
def api_get_employee_mgmt_occupation(
    occupation_id: int,
    *,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> dict:
    """Get an occupation record by ID from employee-management API."""
    result = _employee_mgmt_get(
        f"/occupations/{occupation_id}",
        token=token,
        user_organization=user_organization,
    )
    return result if isinstance(result, dict) else {}


def get_skill_keywords(
    *,
    organization_id: Optional[int] = None,
    department_id: Optional[int] = None,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[str]:
    """Get skill keywords (names) for an organization or department.

    Calls:
        - GET /skills/department/{departmentId} when department_id is provided
        - GET /skills/organization/{organizationId} otherwise

    Returns:
        A list of all skill names retrieved from the response.
    """
    if department_id is not None:
        path = f"/skills/department/{department_id}"
    elif organization_id is not None:
        path = f"/skills/organization/{organization_id}"
    else:
        raise ValueError("Either organization_id or department_id must be provided.")

    result = _employee_mgmt_get(
        path,
        token=token,
        user_organization=user_organization,
    )

    if not isinstance(result, list):
        return []

    keywords: List[str] = []
    for skill in result:
        if not isinstance(skill, dict):
            continue
        name = skill.get("name")
        if name:
            keywords.append(str(name))
    return keywords


def get_jobs_keywords(
    *,
    organization_id: int,
    token: Optional[str] = None,
    user_organization: Optional[str] = None,
) -> List[str]:
    """Get job keywords (occupation titles) for an organization.

    Calls:
        - GET /occupations/organization/{organizationId}

    Returns:
        A list of all occupation titles retrieved from the response.
    """
    path = f"/occupations/organization/{organization_id}"

    result = _employee_mgmt_get(
        path,
        token=token,
        user_organization=user_organization,
    )

    if not isinstance(result, list):
        return []

    keywords: List[str] = []
    for occupation in result:
        if not isinstance(occupation, dict):
            continue
        title = occupation.get("title")
        if title:
            keywords.append(str(title))
    return keywords


def get_employee_company_esco_context(
    *,
    organization_id: Optional[int] = None,
    user_organization: Optional[str] = None,
    token: Optional[str] = None,
) -> dict:
    """Build ESCO context for company employees using employee-management data.

    Returns:
        dict with employee_ids, esco_skill_ids, esco_occupation_ids.
    """
    employees = api_get_organization_employees(
        organization_id=organization_id,
        user_organization=user_organization,
        token=token,
    )

    employee_ids: Set[int] = set()
    esco_skill_ids: Set[str] = set()
    esco_occupation_ids: Set[str] = set()

    for employee in employees:
        if not isinstance(employee, dict):
            continue
        employee_id = employee.get("id")
        if isinstance(employee_id, int):
            employee_ids.add(employee_id)

        occupation_id = employee.get("occupationId")
        if isinstance(occupation_id, int):
            try:
                occupation = api_get_employee_mgmt_occupation(
                    occupation_id,
                    token=token,
                    user_organization=user_organization,
                )
                esco_id = occupation.get("escoId")
                if esco_id:
                    esco_occupation_ids.add(str(esco_id))
            except Exception as exc:
                logger.warning(
                    f"Failed to resolve occupation {occupation_id} for employee {employee_id}: {exc}"
                )

        if not isinstance(employee_id, int):
            continue
        try:
            skill_entries = api_get_employee_latest_skill_entries(
                employee_id,
                token=token,
                user_organization=user_organization,
            )
        except Exception as exc:
            logger.warning(f"Failed to fetch latest skill entries for employee {employee_id}: {exc}")
            continue

        for entry in skill_entries:
            if not isinstance(entry, dict):
                continue
            skill_id = entry.get("skillId")
            if not isinstance(skill_id, int):
                continue
            try:
                skill = api_get_employee_mgmt_skill(
                    skill_id,
                    token=token,
                    user_organization=user_organization,
                )
                esco_id = skill.get("escoId")
                if esco_id:
                    esco_skill_ids.add(str(esco_id))
            except Exception as exc:
                logger.warning(f"Failed to resolve skill {skill_id} for employee {employee_id}: {exc}")

    return {
        "employees_count": len(employees),
        "employee_ids": sorted(employee_ids),
        "esco_skill_ids": sorted(esco_skill_ids),
        "esco_occupation_ids": sorted(esco_occupation_ids),
    }

def get_token() -> str:
    """Authenticate and return a Bearer token."""
    try:
        ensure_tracker_credentials()
        logger.info(f"Authenticating with API: {API}/login")
        res = requests.post(
            f"{API}/login",
            json={"username": USERNAME, "password": PASSWORD},
            timeout=60,
        )
        
        if res.status_code != 200:
            logger.error(f"Login failed with status {res.status_code}: {res.text}")
            raise RuntimeError(f"Login failed ({res.status_code}): {res.text}")
        
        logger.info("Authentication successful")
        token = res.text.replace('"', "")
        logger.debug(f"Token obtained (length: {len(token)})")
        return token
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during authentication: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error during authentication: {e}", exc_info=True)
        raise

def api_get_jobs(
    *,
    page: int = 1,
    page_size: Optional[int] = None,
    keywords: Optional[Iterable[str]] = None,
    keywords_logic: Optional[str] = None,              # e.g. "and" or "or"
    ids: Optional[Iterable[int]] = None,
    skill_ids: Optional[Iterable[str]] = None,         # ESCO skill URIs
    skill_ids_logic: Optional[str] = None,             # e.g. "and" or "or"
    occupation_ids: Optional[Iterable[str]] = None,    # ESCO occupation URIs
    occupation_ids_logic: Optional[str] = None,        # e.g. "and" or "or"
    organization_ids: Optional[Iterable[int]] = None,
    min_upload_date: Optional[str] = None,             # "YYYY-MM-DD"
    max_upload_date: Optional[str] = None,             # "YYYY-MM-DD"
    location_code: Optional[Iterable[str]] = None,     # e.g. ["GR","DE","FR"]
    sources: Optional[Iterable[str]] = None,           # e.g. ["linkedin"]
    token: Optional[str] = None,                       # pass in if you already have it
) -> dict:
    """
    Call POST /api/jobs with application/x-www-form-urlencoded body.

    Returns:
        dict: {'items': [...], 'count': N}
    Raises:
        requests.HTTPError on non-200 responses.
    """
    try:
        logger.info("=" * 60)
        logger.info("API GET JOBS REQUEST")
        logger.info(f"Page: {page}, Page size: {page_size}")
        logger.debug(f"Keywords: {list(keywords) if keywords else None}")
        logger.debug(f"Skill IDs: {list(skill_ids) if skill_ids else None}")
        logger.debug(f"Occupation IDs: {list(occupation_ids) if occupation_ids else None}")
        logger.debug(f"Location codes: {list(location_code) if location_code else None}")
        logger.debug(f"Sources: {list(sources) if sources else None}")
        logger.debug(f"Date range: {min_upload_date} to {max_upload_date}")
        
        if token is None:
            logger.info("No token provided, obtaining new token")
            token = get_token()
        else:
            logger.debug("Using provided token")

        # Query params
        params = {"page": page}
        if page_size is not None:
            params["page_size"] = page_size

        # Form body as list of (key, value) tuples to repeat array keys
        form: List[tuple[str, Union[str, int]]] = []

        def add_list(field: str, values: Optional[Iterable[Union[str, int]]]):
            if values is None:
                return
            for v in values:
                form.append((field, str(v)))

        add_list("keywords", keywords)
        if keywords_logic:
            form.append(("keywords_logic", keywords_logic))

        add_list("ids", ids)

        add_list("skill_ids", skill_ids)
        if skill_ids_logic:
            form.append(("skill_ids_logic", skill_ids_logic))

        add_list("occupation_ids", occupation_ids)
        if occupation_ids_logic:
            form.append(("occupation_ids_logic", occupation_ids_logic))

        add_list("organization_ids", organization_ids)

        if min_upload_date:
            form.append(("min_upload_date", min_upload_date))
        if max_upload_date:
            form.append(("max_upload_date", max_upload_date))

        add_list("location_code", location_code)
        add_list("sources", sources)

        headers = {"Authorization": f"Bearer {token}"}
        
        logger.info(f"Making POST request to {API}/jobs")
        logger.info(f"Query params: {params}")
        logger.info(f"Form data fields: {len(form)} items")
        logger.info(f"Form data fields: {form} items")

        
        resp = _tracker_post("/jobs", params=params, headers=headers, data=form)
        
        logger.info(f"Response status: {resp.status_code}")
        
        if resp.status_code != 200:
            logger.error(f"API request failed with status {resp.status_code}: {resp.text}")
            raise requests.HTTPError(f"/jobs failed ({resp.status_code}): {resp.text}")

        result = resp.json()
        jobs_count = result.get('count', 0)
        items_count = len(result.get('items', []))
        
        logger.info(f"API returned {jobs_count} total jobs, {items_count} items in this page")
        logger.info("=" * 60)
        
        return result
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during API request: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in api_get_jobs: {e}", exc_info=True)
        raise


def api_get_profiles(
    *,
    page: int = 1,
    page_size: Optional[int] = None,
    ids: Optional[Iterable[int]] = None,
    skill_ids: Optional[Iterable[str]] = None,
    skill_ids_logic: Optional[str] = None,
    keywords: Optional[Iterable[str]] = None,
    keywords_logic: Optional[str] = None,
    sources: Optional[Iterable[str]] = None,
    source: Optional[str] = None,
    min_upload_date: Optional[str] = None,
    max_upload_date: Optional[str] = None,
    token: Optional[str] = None,
) -> dict:
    """Call POST /api/profiles with application/x-www-form-urlencoded body."""
    try:
        logger.info("=" * 60)
        logger.info("API GET PROFILES REQUEST")
        logger.info(f"Page: {page}, Page size: {page_size}, Source: {source}")

        if token is None:
            logger.info("No token provided, obtaining new token")
            token = get_token()

        params = {"page": page}
        if page_size is not None:
            params["page_size"] = page_size

        form: List[tuple[str, Union[str, int]]] = []

        def add_list(field: str, values: Optional[Iterable[Union[str, int]]]):
            if values is None:
                return
            for value in values:
                form.append((field, str(value)))

        add_list("ids", ids)
        add_list("skill_ids", skill_ids)
        if skill_ids_logic:
            form.append(("skill_ids_logic", skill_ids_logic))

        add_list("keywords", keywords)
        if keywords_logic:
            form.append(("keywords_logic", keywords_logic))

        # The tracker API only accepts the `sources` form field (there is no
        # `source` field; sending it makes /profiles return 500). Fold a single
        # `source` value into `sources` for backward compatibility.
        if source:
            sources = list(sources or []) + [source]
        add_list("sources", sources)

        if min_upload_date:
            form.append(("min_upload_date", min_upload_date))
        if max_upload_date:
            form.append(("max_upload_date", max_upload_date))

        headers = {"Authorization": f"Bearer {token}"}
        resp = _tracker_post("/profiles", params=params, headers=headers, data=form)

        logger.info(f"Response status: {resp.status_code}")
        logger.debug(f"Params {params}")
        logger.debug(f"Headers {headers}")
        logger.debug(f"form {form}")
        if resp.status_code != 200:
            logger.error(f"API request failed with status {resp.status_code}: {resp.text}")
            raise requests.HTTPError(f"/profiles failed ({resp.status_code}): {resp.text}")

        result = resp.json()
        profiles_count = result.get("count", 0)
        items_count = len(result.get("items", []))
        logger.info(f"API returned {profiles_count} total profiles, {items_count} items in this page")
        logger.info("=" * 60)

        return result
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during profiles API request: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in api_get_profiles: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    """
    Test the external queries API functions.
    """
    try:
        logger.info("Starting external queries test")
        
        # Minimal example
        # data = api_get_jobs(page=1, page_size=50)

        # With filters example
        # data = api_get_jobs(
        #     page=1,
        #     page_size=25,
        #     keywords=["data scientist", "python"],
        #     keywords_logic="and",
        #     skill_ids=["http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"],
        #     skill_ids_logic="or",
        #     location_code=["GR", "DE"],
        #     sources=["linkedin"],
        #     min_upload_date="2025-08-01",
        #     max_upload_date="2025-09-16",
        # )

        # Current test
        logger.info("Testing api_get_jobs with Python and Java keywords")
        result = api_get_jobs(
            page=1,
            page_size=100,
            keywords=["python", "java"],
            keywords_logic="and",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )

        logger.info(f"Test completed successfully")
        logger.info(f"Result summary: {result.get('count', 0)} jobs found")
        logger.debug(f"Full result: {result}")
        
    except Exception as e:
        logger.error(f"Test failed: {e}", exc_info=True)
"""
HTTP client for Skillab-Tracker API.

Handles authentication, job fetching, competitor CRUD proxying,
and organization search against the Tracker service.
"""
import os
import logging
from typing import Any, Dict, Iterable, List, Optional, Union

import requests

logger = logging.getLogger(__name__)

TRACKER_API = os.getenv("TRACKER_API_URL", "https://skillab-tracker.csd.auth.gr/api")
TRACKER_USERNAME = os.getenv("TRACKER_USERNAME")
TRACKER_PASSWORD = os.getenv("TRACKER_PASSWORD")

_cached_token: Optional[str] = None


def get_token(force_refresh: bool = False) -> str:
    """Authenticate with the Tracker and return a Bearer token (cached)."""
    global _cached_token
    if _cached_token and not force_refresh:
        return _cached_token

    resp = requests.post(
        f"{TRACKER_API}/login",
        json={"username": TRACKER_USERNAME, "password": TRACKER_PASSWORD},
        timeout=15,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Tracker login failed ({resp.status_code}): {resp.text}")
    _cached_token = resp.text.strip().replace('"', "")
    return _cached_token


def _auth_headers(token: Optional[str] = None) -> Dict[str, str]:
    tok = token or get_token()
    return {"Authorization": f"Bearer {tok}"}


# ── Jobs ────────────────────────────────────────────────────────────────

def fetch_jobs(
    *,
    page: int = 1,
    page_size: Optional[int] = None,
    keywords: Optional[Iterable[str]] = None,
    keywords_logic: Optional[str] = None,
    ids: Optional[Iterable[int]] = None,
    skill_ids: Optional[Iterable[str]] = None,
    skill_ids_logic: Optional[str] = None,
    occupation_ids: Optional[Iterable[str]] = None,
    occupation_ids_logic: Optional[str] = None,
    organization_ids: Optional[Iterable[int]] = None,
    min_upload_date: Optional[str] = None,
    max_upload_date: Optional[str] = None,
    location_code: Optional[Iterable[str]] = None,
    sources: Optional[Iterable[str]] = None,
    token: Optional[str] = None,
) -> Dict[str, Any]:
    """POST /api/jobs – returns ``{'items': [...], 'count': N}``."""
    headers = _auth_headers(token)
    params: Dict[str, Any] = {"page": page}
    if page_size is not None:
        params["page_size"] = page_size

    form: List[tuple] = []

    def _add(field: str, values: Optional[Iterable]):
        if values is None:
            return
        for v in values:
            form.append((field, str(v)))

    _add("keywords", keywords)
    if keywords_logic:
        form.append(("keywords_logic", keywords_logic))
    _add("ids", ids)
    _add("skill_ids", skill_ids)
    if skill_ids_logic:
        form.append(("skill_ids_logic", skill_ids_logic))
    _add("occupation_ids", occupation_ids)
    if occupation_ids_logic:
        form.append(("occupation_ids_logic", occupation_ids_logic))
    _add("organization_ids", organization_ids)
    if min_upload_date:
        form.append(("min_upload_date", min_upload_date))
    if max_upload_date:
        form.append(("max_upload_date", max_upload_date))
    _add("location_code", location_code)
    _add("sources", sources)

    resp = requests.post(f"{TRACKER_API}/jobs", params=params, headers=headers, data=form, timeout=60)
    if resp.status_code != 200:
        raise requests.HTTPError(f"/jobs failed ({resp.status_code}): {resp.text}")
    return resp.json()


def fetch_all_jobs_for_org(organization_id: int, max_pages: int = 50, page_size: int = 100) -> List[Dict]:
    """Paginate through all jobs for a single organization."""
    all_items: List[Dict] = []
    token = get_token()
    for page in range(1, max_pages + 1):
        result = fetch_jobs(page=page, page_size=page_size, organization_ids=[organization_id], token=token)
        items = result.get("items", [])
        if not items:
            break
        all_items.extend(items)
        if len(items) < page_size:
            break
    return all_items


# ── Competitors (proxy to Tracker) ──────────────────────────────────────

def _proxy(method: str, path: str, **kwargs) -> requests.Response:
    """Generic proxy helper – forwards request to Tracker and returns raw response."""
    headers = _auth_headers()
    url = f"{TRACKER_API}/{path.lstrip('/')}"
    resp = requests.request(method, url, headers=headers, timeout=30, **kwargs)
    return resp


def list_competitors(filters: Optional[Dict] = None) -> Dict:
    resp = _proxy("POST", "/competitors", data=filters or {})
    resp.raise_for_status()
    return resp.json()


def add_competitor(payload: Dict) -> Dict:
    resp = _proxy("POST", "/competitors/add", json=payload)
    resp.raise_for_status()
    return resp.json()


def update_competitor(competitor_id: int, payload: Dict) -> Dict:
    resp = _proxy("PUT", f"/competitors/{competitor_id}", json=payload)
    resp.raise_for_status()
    return resp.json()


def delete_competitor(competitor_id: int) -> Dict:
    resp = _proxy("DELETE", f"/competitors/{competitor_id}")
    resp.raise_for_status()
    return resp.json()


def get_competitor_recommendations(payload: Dict) -> Any:
    resp = _proxy("POST", "/competitors/recommendations", json=payload)
    resp.raise_for_status()
    return resp.json()


# ── Organizations ────────────────────────────────────────────────────────

def search_organizations(search_term: str) -> Dict:
    form: List[tuple[str, str]] = []
    if search_term:
        form.append(("keywords", search_term))
        form.append(("keywords_logic", "or"))

    resp = _proxy(
        "POST",
        "/organizations",
        params={"page": 1, "page_size": 20},
        data=form,
    )
    resp.raise_for_status()
    return resp.json()


def _fetch_catalog_labels(path: str, field_name: str, values: Iterable[str]) -> Dict[str, str]:
    unique_values = [value for value in dict.fromkeys(values) if value]
    if not unique_values:
        return {}

    form = [(field_name, value) for value in unique_values]
    resp = _proxy(
        "POST",
        path,
        params={"page": 1, "page_size": max(len(unique_values), 1)},
        data=form,
    )
    resp.raise_for_status()

    payload = resp.json()
    items = payload.get("items", payload if isinstance(payload, list) else [])
    return {item.get("id"): item.get("label") for item in items if item.get("id")}


# ── Skills / Supply Analytics ───────────────────────────────────────────


def search_esco_skills(
    keyword: str,
    *,
    page: int = 1,
    page_size: int = 10,
    token: Optional[str] = None,
) -> Dict[str, Any]:
    headers = _auth_headers(token)
    resp = requests.post(
        f"{TRACKER_API}/skills",
        params={"page": page, "page_size": page_size},
        headers=headers,
        data=[("keywords", keyword)],
        timeout=30,
    )
    if resp.status_code != 200:
        raise requests.HTTPError(f"/skills failed ({resp.status_code}): {resp.text}")
    return resp.json()


def map_skill_labels_to_esco(skill_labels: Iterable[str]) -> List[Dict[str, Any]]:
    token = get_token()
    mapped: List[Dict[str, Any]] = []

    for label in skill_labels:
        if not label:
            continue
        try:
            result = search_esco_skills(label, page=1, page_size=5, token=token)
        except Exception:
            continue

        items = result.get("items", [])
        if not items:
            continue

        best = items[0]
        mapped.append(
            {
                "skill_label": label,
                "esco_skill_id": best.get("id"),
                "esco_skill_label": best.get("label"),
            }
        )

    return mapped


def fetch_profiles_supply(
    *,
    limit: int = 300,
    source: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Fetch skill supply proxy data from profile descriptive analytics.

    Tracker currently provides aggregated frequencies; this service uses them
    as external talent-pool signals for strategy recommendations.
    """
    headers = _auth_headers()
    params: Dict[str, Any] = {"limit": limit}
    if source:
        params["source"] = source
    if from_date:
        params["from_date"] = from_date
    if to_date:
        params["to_date"] = to_date

    resp = requests.get(
        f"{TRACKER_API}/descriptive-analytics/profiles",
        headers=headers,
        params=params,
        timeout=30,
    )
    if resp.status_code != 200:
        raise requests.HTTPError(
            f"/descriptive-analytics/profiles failed ({resp.status_code}): {resp.text}"
        )
    return resp.json()


def fetch_skill_labels(skill_ids: Iterable[str]) -> Dict[str, str]:
    return _fetch_catalog_labels("/skills", "ids", skill_ids)


def fetch_occupation_labels(occupation_ids: Iterable[str]) -> Dict[str, str]:
    return _fetch_catalog_labels("/occupations", "ids", occupation_ids)

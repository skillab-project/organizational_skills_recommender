import requests
from typing import Iterable, Optional, Union, List

API = "https://skillab-tracker.csd.auth.gr/api"
USERNAME = "skillab_staff"
PASSWORD = "skillroadtrip00"

def get_token() -> str:
    """Authenticate and return a Bearer token."""
    res = requests.post(f"{API}/login", json={"username": USERNAME, "password": PASSWORD})
    if res.status_code != 200:
        raise RuntimeError(f"Login failed ({res.status_code}): {res.text}")
    return res.text.replace('"', "")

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
    if token is None:
        token = get_token()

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

    resp = requests.post(f"{API}/jobs", params=params, headers=headers, data=form)
    if resp.status_code != 200:
        # Surface server message for easier debugging
        raise requests.HTTPError(f"/jobs failed ({resp.status_code}): {resp.text}")

    return resp.json()


if __name__ == "__main__":
    # Minimal
    # data = api_get_jobs(page=1, page_size=50)

    # # With filters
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

    result = api_get_jobs(
            page=1,
            page_size=100,
            keywords=["python", "java"],
            keywords_logic="and",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )

    print(result)
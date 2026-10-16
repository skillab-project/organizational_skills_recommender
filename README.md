# Organizational Skills Recommender

A FastAPI microservice that analyzes **skills and jobs gaps** in the labor market and recommends a
workforce strategy — **reskill an existing employee** or **hire externally** — for an organization
(or one of its departments).

It combines three data sources:

- **Employee-management API** — the organization's departments, employees, ESCO skills, and
  company/department objectives.
- **Skillab Tracker API** — the external labor market (job postings and candidate profiles).
- **LLM / embeddings** — semantic skill matching to score how well internal candidates cover the
  target role's skills.

The repository also ships a **legacy offline analysis component** (Jupyter notebooks and scripts for
jobs/skills gap analysis and LLM classification) under `organizational_skills_recommender/`.

## Table of Contents

1. [Features](#features)
2. [How It Works](#how-it-works)
3. [API Reference](#api-reference)
4. [Configuration](#configuration)
5. [Project Structure](#project-structure)
6. [Getting Started](#getting-started)
7. [Legacy Analysis Component](#legacy-analysis-component)
8. [Testing](#testing)
9. [License](#license)

## Features

- **Workforce gap recommendation** — decides between reskilling an internal employee and external
  hiring, with a ranked candidate list and the skills that drive the decision.
- **Skills / jobs gap analysis** — compares the organization's ESCO skills and occupations against
  the competition (the rest of the market).
- **Market insights** — analyzes job postings to surface the top market skills and the gap skills
  the organization is missing.
- **Semantic skill matching** — lexical matching with an embedding-based (cosine similarity)
  fallback for robust skill comparison.
- **Containerized** — multi-stage Docker build with `production`, `test`, and `development` targets.

## How It Works

For `POST /workforce-gap-recommendation`:

1. **Resolve the organization** from the `X-User-Organization` header (org name → ID) via the
   employee-management API. Unknown organizations return `404`.
2. **Gather the objective** — the department's (or organization's) ESCO skills and the
   company/department objectives.
3. **Analyze the market** — query the Tracker API for job postings matching the objective keywords
   and summarize the target role and top market skills.
4. **Score internal candidates** — compare each employee's skills against the target role using
   lexical + embedding matching, and compute a readiness score.
5. **Recommend** — if the best internal candidate clears `reskill_threshold`, recommend **reskill**;
   otherwise recommend **external_hire** and return ranked external candidates from the Tracker API.

## API Reference

The service is mounted under the root path `/organizational-skills-recommender` in production
(see the `Dockerfile` `CMD`). Both endpoints require the **`X-User-Organization`** header, which
carries the organization **name** (not ID).

### Asynchronous execution

Both endpoints can take minutes (the Tracker API alone can take more than the proxy timeout), so
they run **in the background** and the client sends the **same request again** to get the result:

| Situation | Status | Body |
|-----------|--------|------|
| First request | `202` | `{"status": "running", "message": "... started in the background ...", "job_id": ...}` |
| Same request while it runs | `202` | `{"status": "running", "message": "... already in progress ...", ...}` |
| Same request after it finished | `200` | The normal response below, plus an `analysis_job` block |
| The background analysis failed | `502` | `{"status": "failed", "message": ...}`. The next request retries. |

"Same request" means the same endpoint, organization (`X-User-Organization`) and body parameters.
On every request the service reads the data the analysis uses from employee-management
(employees, their latest skill reports, department/organization skills and objectives) and hashes
it. If that data changed since the stored result was computed, the stored result is outdated:
a new analysis starts (`202` with `"data_changed": true`) and its result replaces the old one.

Results are stored in SQLite at `ANALYSIS_STORE_PATH` (the `/Data` volume in docker-compose), so
they survive restarts. Analyses interrupted by a restart start again on the next request. The
store assumes a single uvicorn worker, which is what the Docker image runs.

Recommended client flow: send the request; while the status is `202`, show the `message` and
repeat the request every few seconds; render the body when the status is `200`.

### `POST /gap-analysis`

Computes the skills or jobs gap between the organization and the competition.

**Request body**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `department_id` | `int` | No | `null` | Scope the analysis to a department. |
| `analysis_type` | `string` | **Yes** | — | `"skill"` or `"job"`. |
| `page_size` | `int` | No | `25000` | Number of job postings to retrieve (`>= 1`). |
| `test` | `bool` | No | `false` | Debug flag. |

**Example**

```bash
curl -X POST "http://localhost:8012/gap-analysis" \
  -H "Content-Type: application/json" \
  -H "X-User-Organization: Acme Corp" \
  -d '{"department_id": 11, "analysis_type": "skill", "page_size": 100}'
```

**Response** — the shape depends on `analysis_type`:

- `analysis_type = "skill"`:
  ```json
  {
    "count": 46986,
    "analysis_results": {
      "common":         { "skill": {}, "my_ad_prob": {}, "sector_prob": {}, "difference": {} },
      "only_in_ad":     { "skill": {}, "my_ad_prob": {} },
      "only_in_sector": { "skill": {}, "sector_prob": {} }
    }
  }
  ```
- `analysis_type = "job"`:
  ```json
  {
    "count": 1234,
    "analysis_results": {
      "common":              { "occupation": {}, "company_count": {}, "competition_count": {}, "difference": {} },
      "only_in_company":     { "occupation": {}, "company_count": {} },
      "only_in_competition": { "occupation": {}, "competition_count": {} }
    }
  }
  ```

### `POST /workforce-gap-recommendation`

Recommends whether to reskill an internal employee or hire externally.

**Request body**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `department_id` | `int` | No | `null` | Scope to a department (`> 0`). |
| `market_page_size` | `int` | No | `2500` | Number of market job postings to analyze (`>= 1`). |
| `top_market_skills` | `int` | No | `12` | How many top market skills to return (`1`–`500`). |
| `reskill_threshold` | `float` | No | `0.6` | Readiness score (0–1) at which reskilling is preferred. |
| `test` | `string` | No | `null` | Debug: `"hire"` or `"reskill"` to force a canned response. |

> The request model uses `extra = "forbid"` — unknown fields (including a legacy
> `organization_id`) are rejected with `422`. The organization is identified **only** by the
> `X-User-Organization` header.

**Example**

```bash
curl -X POST "http://localhost:8012/workforce-gap-recommendation" \
  -H "Content-Type: application/json" \
  -H "X-User-Organization: Acme Corp" \
  -d '{"department_id": 11, "market_page_size": 30, "top_market_skills": 8, "reskill_threshold": 0.55}'
```

**Response**

```json
{
  "objective": {
    "skills": ["machine learning", "prompt engineering"],
    "company_objectives": ["Expand service capabilities by adopting AI technologies."],
    "department_objectives": ["Build a pilot AI engineering team."]
  },
  "target_role": {
    "id": "http://data.europa.eu/esco/occupation/example",
    "label": "ai engineer"
  },
  "market_insights": {
    "query_keywords": ["Expand service capabilities by adopting AI technologies."],
    "jobs_analyzed": 100,
    "total_market_matches": 842,
    "top_market_skills": [
      { "id": "http://data.europa.eu/esco/skill/a1", "label": "machine learning" }
    ],
    "gap_skills": [
      { "id": "http://data.europa.eu/esco/skill/a3", "label": "natural language processing" }
    ]
  },
  "recommendation": {
    "action": "reskill",
    "reason": "Top internal candidate reaches embedding threshold.",
    "recommended_employee": {
      "employee_id": "emp-3",
      "name": "Nikos T.",
      "embedding_score_avg": 0.713,
      "embedding_threshold_pass": true
    },
    "external_hiring_profile": null
  }
}
```

When `action` is `"external_hire"`, `external_hiring_profile` is populated with the target role,
priority skills, and a ranked `top_candidates` list (each with `name`, `current_role`, `source`,
`match_ratio`, and `matched_skills`), plus a `recommended_candidate`.

**Error responses**

| Status | Meaning |
|--------|---------|
| `404` | The organization in `X-User-Organization` was not found. |
| `422` | Missing `X-User-Organization` header, or an invalid/unknown request field. |
| `502` | Employee-management could not be read, or the background analysis failed. |

## Configuration

All secrets and endpoints are provided via environment variables (or a project-level `.env` file).
Copy `.env.example` to `.env` and fill in your values. **Never commit real credentials.**

| Variable | Description |
|----------|-------------|
| `LLM_API_URL` | Base URL of the OpenAI-compatible LLM/embeddings endpoint. |
| `LLM_API_TOKEN` | API token for the LLM endpoint. |
| `LLM_MODEL` | Model name to use (e.g. `gpt-4o-mini`). |
| `SKILLAB_TRACKER_API` | Base URL of the Skillab Tracker API. |
| `SKILLAB_TRACKER_USERNAME` | Tracker login username. |
| `SKILLAB_TRACKER_PASSWORD` | Tracker login password. |
| `SKILLAB_EMPLOYEE_MANAGEMENT_API` | Base URL of the employee-management API. |
| `SKILLAB_EMPLOYEE_MANAGEMENT_TOKEN` | Bearer token for the employee-management API. |
| `SKILLAB_EMPLOYEE_MANAGEMENT_USER_ORGANIZATION` | Default organization ID for employee-management calls. |
| `ANALYSIS_STORE_PATH` | SQLite file for background analysis results (default `/Data/analysis_jobs.sqlite3` when `/Data` is writable, else the temp dir). |
| `ANALYSIS_MAX_WORKERS` | Analyses that may run at the same time (default `2`). |
| `ANALYSIS_JOB_TIMEOUT_SECONDS` | A job still "running" after this long is considered stuck and is restarted (default `3600`). |
| `SKILLAB_TRACKER_TIMEOUT_SECONDS` | Client timeout per Tracker call (default `300`). |
| `SKILLAB_TRACKER_MAX_RETRIES` | Retries for Tracker `502/503/504`, timeouts and dropped connections (default `2`). |
| `SKILLAB_TRACKER_RETRY_BACKOFF_SECONDS` | Wait between retries, multiplied by the attempt number (default `15`). |

## Project Structure

```
organizational_skills_recommender/
├── main.py                          # FastAPI app — deployed entrypoint (uvicorn main:app)
├── analysis.py                      # Gap-analysis helpers (runtime uses integration/analysis.py)
├── external_queries.py              # Tracker API helpers (runtime uses integration/external_queries.py)
├── integration/                     # Runtime modules imported by main.py
│   ├── main.py                      # Endpoint module exercised by CI
│   ├── workforce_recommender.py     # Core recommendation logic + request model
│   ├── external_queries.py          # All external API calls (tracker + employee-management)
│   ├── analysis.py                  # Gap-analysis preprocessing
│   ├── skills_analysis.py           # Skills gap analysis
│   ├── jobs_analysis.py             # Jobs gap analysis
│   ├── visualizations.py            # Visualization helpers
│   ├── esco_mapping/                # ESCO mapping workbooks (committed)
│   └── *.xlsx                       # ESCO mapping workbooks (committed)
├── organizational_skills_recommender/  # Legacy offline analysis (notebooks, jobs/skills gap, LLM)
├── jenkins/                         # CI pipeline + tests
│   ├── Jenkinsfile
│   └── tests/
├── tracker/                         # Standalone Tracker dev utility (env-driven)
├── Data/                            # Local data (gitignored)
├── Dockerfile                       # Multi-stage build (production / test / development)
├── docker-compose.yml
├── requirements.txt                 # Aggregates runtime + test + development
├── requirements-runtime.txt
├── requirements-test.txt
├── requirements-development.txt
├── .env.example                     # Environment variable template
└── DOCKER_USAGE.md                  # Detailed Docker guide
```

> **Note:** `main.py` prepends `integration/` to `sys.path`, so at runtime the `integration/`
> copies of `external_queries.py` and `analysis.py` are the ones actually used. The root-level
> `external_queries.py` / `analysis.py` are kept for backward compatibility.

## Getting Started

### Prerequisites

- Python 3.11+
- Docker 20.0+ and Docker Compose 1.29+ (for containerized runs)

### Local setup

```bash
git clone <repository-url>
cd organizational_skills_recommender

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # then fill in your credentials
```

### Run locally

```bash
uvicorn main:app --host 0.0.0.0 --port 8012
```

Interactive API docs are available at `http://localhost:8012/docs`.

### Docker

```bash
# Production image (default target)
docker build -t organizational-skills-recommender .

# CI image with pytest
docker build --target test -t organizational-skills-recommender:test .

# Development image with Jupyter + analysis tooling
docker build --target development -t organizational-skills-recommender:development .
```

### Docker Compose

```bash
# Provide credentials via your environment or a .env file, then:
docker compose up -d organizational-skills-recommender
```

The service listens on port **8012** and is mounted under the root path
`/organizational-skills-recommender`. See [DOCKER_USAGE.md](DOCKER_USAGE.md) for the full guide,
including the Jupyter notebook service.

## Legacy Analysis Component

The nested `organizational_skills_recommender/` directory contains the original offline analysis
framework, kept for reference and interactive exploration:

- **Notebooks** — `jobs_gap_analysis_notebook.ipynb`, `skills_gap_analysis_notebook.ipynb`.
- **Analysis scripts** — `main_jobs_gap_analysis.py`, `main_skills_gap_analysis.py`,
  `jobs_gap_analysis.py`, `skills_gap_analysis.py`, and their visualization modules.
- **LLM inference** — `main_llm_inference.py`, `zero_shot_llm_classifier.py` (occupation/sector
  classification with local or API models).

These are standalone and are not required to run the FastAPI service. See
`organizational_skills_recommender/README_visualization_options.md` for visualization configuration.

## Testing

The CI pipeline (Jenkins) runs the unit/endpoint test suite inside the `test` Docker target:

```bash
.venv/bin/python -m pytest -p no:cacheprovider -q \
    jenkins/tests/test_employee_management_queries.py \
    jenkins/tests/test_employee_management_transport.py \
    jenkins/tests/test_gap_analysis_complex_data.py \
    jenkins/tests/test_gap_analysis_endpoints.py \
    jenkins/tests/test_workforce_recommender_endpoint.py \
    jenkins/tests/test_production_entrypoint.py
```

## License

See [LICENSE](LICENSE).

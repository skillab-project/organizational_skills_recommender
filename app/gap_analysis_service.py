"""
Gap analysis service – orchestrates data fetching from the Tracker
and runs the analysis using the existing SkillsGapAnalyzer / JobsGapAnalyzer.

Each public function is designed to be executed inside a background thread
managed by task_manager.submit_task().
"""
from __future__ import annotations

import logging
import os
import sys
from typing import Any, Dict, List

import pandas as pd

from app import tracker_client, task_manager

logger = logging.getLogger(__name__)

# Ensure the analysis subpackage is importable
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ORG_SKILLS_DIR = os.path.join(_BASE_DIR, "organizational_skills_recommender")
if _ORG_SKILLS_DIR not in sys.path:
    sys.path.insert(0, _ORG_SKILLS_DIR)

# Also add integration dir for shared helpers
_INTEGRATION_DIR = os.path.join(_BASE_DIR, "integration")
if _INTEGRATION_DIR not in sys.path:
    sys.path.insert(0, _INTEGRATION_DIR)

from gap_classification import classify_gap_distribution


# ── Helpers ──────────────────────────────────────────────────────────────

def _fetch_org_jobs(org_id: int, label: str) -> List[Dict]:
    """Fetch all job postings for an organization via the Tracker."""
    logger.info("Fetching jobs for %s (org_id=%d)", label, org_id)
    jobs = tracker_client.fetch_all_jobs_for_org(org_id)
    logger.info("Fetched %d jobs for %s", len(jobs), label)
    return [_normalize_job_item(job, org_id, label) for job in jobs]


def _normalize_job_item(job: Dict[str, Any], organization_id: int, organization_name: str) -> Dict[str, Any]:
    return {
        "id": job.get("id"),
        "organization_id": organization_id,
        "organization_name": organization_name,
        "title": job.get("title") or "",
        "description": job.get("description") or "",
        "location": job.get("location") or "",
        "skills": job.get("skills") if isinstance(job.get("skills"), list) else [],
        "occupations": job.get("occupations") if isinstance(job.get("occupations"), list) else [],
    }


def _apply_job_filters(
    jobs: List[Dict[str, Any]],
    sector_filter: str | None,
    region_filter: str | None,
) -> List[Dict[str, Any]]:
    filtered = jobs
    if sector_filter:
        term = sector_filter.lower()
        filtered = [
            job
            for job in filtered
            if term in job.get("title", "").lower()
            or term in job.get("description", "").lower()
        ]
    if region_filter:
        term = region_filter.lower()
        filtered = [job for job in filtered if term in job.get("location", "").lower()]
    return filtered


def _build_dimension_matrix(jobs: List[Dict], field_name: str) -> pd.DataFrame:
    """Build a binary matrix from a list-valued dimension field."""
    if not jobs:
        return pd.DataFrame(columns=["id"])

    df = pd.DataFrame(jobs)
    dim_lists = df[field_name].apply(
        lambda value: value if isinstance(value, list) else ([value] if value else [])
    )
    exploded = dim_lists.apply(
        lambda values: [str(value) for value in values if value not in (None, "")]
    ).explode()

    meta = df[["id"]].reset_index(drop=True)
    if exploded.empty:
        return meta

    dimension_binary = pd.crosstab(exploded.index, exploded).clip(upper=1)
    dimension_binary.columns = [str(column) for column in dimension_binary.columns]
    dimension_binary = dimension_binary.reset_index(drop=True)
    return pd.concat([meta, dimension_binary], axis=1)


def _aggregate_matrix(matrix_df: pd.DataFrame) -> Dict[str, float]:
    """Sum all binary columns (skip 'id') and return a dict keyed by dimension id."""
    dimension_cols = [column for column in matrix_df.columns if column != "id"]
    return {column: float(matrix_df[column].sum()) for column in dimension_cols}


def _resolve_labels(dimension: str, identifiers: List[str]) -> Dict[str, str]:
    if dimension == "skill":
        return tracker_client.fetch_skill_labels(identifiers)
    return tracker_client.fetch_occupation_labels(identifiers)


def _build_top_records(
    user_totals: Dict[str, float],
    competitor_totals: Dict[str, float],
    labels: Dict[str, str],
    limit: int,
) -> List[Dict[str, Any]]:
    ranked_ids = sorted(
        set(user_totals) | set(competitor_totals),
        key=lambda identifier: max(user_totals.get(identifier, 0.0), competitor_totals.get(identifier, 0.0)),
        reverse=True,
    )[:limit]
    return [
        {
            "id": identifier,
            "label": labels.get(identifier, identifier),
            "user_value": float(user_totals.get(identifier, 0.0)),
            "competition_value": float(competitor_totals.get(identifier, 0.0)),
            "difference": float(user_totals.get(identifier, 0.0) - competitor_totals.get(identifier, 0.0)),
        }
        for identifier in ranked_ids
    ]


def _build_chart_rows(classification: Dict[str, Any], limit: int) -> List[Dict[str, Any]]:
    return [
        {
            "label": row["label"],
            "user_share": float(row["user_share"]),
            "competitor_share": float(row["competitor_share"]),
            "classification": row["classification"],
        }
        for row in classification.get("items", [])[:limit]
    ]


# ── Public task functions ────────────────────────────────────────────────


def run_job_ads_retrieval(
    task_id: str,
    user_org_id: int,
    competitor_org_ids: List[int],
    sector_filter: str | None = None,
    region_filter: str | None = None,
    **_kwargs: Any,
) -> Dict[str, Any]:
    """
    Retrieve job advertisements for the user org and all competitor orgs.
    Returns raw job data + basic statistics.
    """
    task_manager.update_progress(task_id, 5)
    all_jobs: List[Dict] = []
    stats: Dict[str, Any] = {"jobs_by_competitor": {}, "total_jobs": 0}

    # User org jobs
    user_jobs = _apply_job_filters(
        _fetch_org_jobs(user_org_id, "user_org"), sector_filter, region_filter
    )
    for j in user_jobs:
        j["is_user_company"] = True
    all_jobs.extend(user_jobs)
    stats["user_org_jobs"] = len(user_jobs)
    task_manager.update_progress(task_id, 20)

    # Competitor jobs
    total = len(competitor_org_ids)
    for idx, cid in enumerate(competitor_org_ids):
        comp_jobs = _apply_job_filters(
            _fetch_org_jobs(cid, f"competitor_{cid}"), sector_filter, region_filter
        )
        for j in comp_jobs:
            j["is_user_company"] = False
        all_jobs.extend(comp_jobs)
        stats["jobs_by_competitor"][str(cid)] = len(comp_jobs)
        task_manager.update_progress(task_id, 20 + 70 * (idx + 1) / total)

    stats["total_jobs"] = len(all_jobs)

    # Extract unique skills across all jobs
    unique_skills = set()
    for j in all_jobs:
        unique_skills.update(j.get("skills", []))
    stats["unique_skills_count"] = len(unique_skills)

    return {
        "analysis_type": "job-ads",
        "competitor_count": len(competitor_org_ids),
        "total_jobs_analyzed": len(all_jobs),
        "total_skills_analyzed": len(unique_skills),
        "result_data": {
            "jobs": all_jobs,
            "statistics": stats,
            "filters_applied": {"sector": sector_filter, "region": region_filter},
        },
        "visualization_data": {},
    }


def run_skills_gap_analysis(
    task_id: str,
    user_org_id: int,
    competitor_org_ids: List[int],
    n_skills: int = 20,
    sector_filter: str | None = None,
    region_filter: str | None = None,
    **_kwargs: Any,
) -> Dict[str, Any]:
    """
    Perform skills gap analysis:
    1. Fetch jobs for user org and competitors from Tracker
    2. Build binary skills matrices
    3. Aggregate and compare top-n skills
    4. Return comparison + visualization-ready data
    """
    task_manager.update_progress(task_id, 5)

    # ── 1. Fetch data ────────────────────────────────────────────────
    user_jobs = _apply_job_filters(
        _fetch_org_jobs(user_org_id, "user_org"), sector_filter, region_filter
    )
    task_manager.update_progress(task_id, 15)

    comp_jobs: List[Dict] = []
    total = len(competitor_org_ids)
    for idx, cid in enumerate(competitor_org_ids):
        comp_jobs.extend(
            _apply_job_filters(
                _fetch_org_jobs(cid, f"competitor_{cid}"), sector_filter, region_filter
            )
        )
        task_manager.update_progress(task_id, 15 + 35 * (idx + 1) / total)

    if not user_jobs or not comp_jobs:
        raise ValueError("Insufficient job data for skills gap analysis")

    # ── 2. Build matrices ────────────────────────────────────────────
    user_matrix = _build_dimension_matrix(user_jobs, "skills")
    comp_matrix = _build_dimension_matrix(comp_jobs, "skills")
    task_manager.update_progress(task_id, 60)

    # ── 3. Aggregate ─────────────────────────────────────────────────
    user_totals = _aggregate_matrix(user_matrix)
    comp_totals = _aggregate_matrix(comp_matrix)
    task_manager.update_progress(task_id, 70)

    dimension_ids = list(set(user_totals) | set(comp_totals))
    labels = _resolve_labels("skill", dimension_ids)
    classification = classify_gap_distribution(
        user_totals,
        comp_totals,
        labels=labels,
        max_items_per_bucket=n_skills,
    )
    comparison = _build_top_records(user_totals, comp_totals, labels, n_skills)
    task_manager.update_progress(task_id, 85)

    chart_rows = _build_chart_rows(classification, n_skills)

    return {
        "analysis_type": "skills-gap",
        "competitor_count": len(competitor_org_ids),
        "total_skills_analyzed": len(dimension_ids),
        "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
        "result_data": {
            "dimension_type": "skill",
            "classification": classification,
            "skills_comparison": comparison,
            "job_statistics": {
                "user_company_jobs": len(user_jobs),
                "competitor_jobs": len(comp_jobs),
                "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
            },
            "filters_applied": {"sector": sector_filter, "region": region_filter},
            "parameters_used": {"n_skills": n_skills},
            "analysis_summary": classification.get("summary", {}),
        },
        "visualization_data": {
            "bar": chart_rows,
            "radar": chart_rows,
            "bubble": chart_rows,
        },
    }


def run_jobs_gap_analysis(
    task_id: str,
    user_org_id: int,
    competitor_org_ids: List[int],
    n_occupations: int = 10,
    sector_filter: str | None = None,
    region_filter: str | None = None,
    **_kwargs: Any,
) -> Dict[str, Any]:
    """
    Perform jobs/occupations gap analysis:
    1. Fetch jobs for user org and competitors
    2. Build binary occupations matrices
    3. Aggregate and compare top-n occupations
    4. Return comparison + visualization-ready data
    """
    task_manager.update_progress(task_id, 5)

    # ── 1. Fetch data ────────────────────────────────────────────────
    user_jobs = _apply_job_filters(
        _fetch_org_jobs(user_org_id, "user_org"), sector_filter, region_filter
    )
    task_manager.update_progress(task_id, 15)

    comp_jobs: List[Dict] = []
    total = len(competitor_org_ids)
    for idx, cid in enumerate(competitor_org_ids):
        comp_jobs.extend(
            _apply_job_filters(
                _fetch_org_jobs(cid, f"competitor_{cid}"), sector_filter, region_filter
            )
        )
        task_manager.update_progress(task_id, 15 + 35 * (idx + 1) / total)

    if not user_jobs or not comp_jobs:
        raise ValueError("Insufficient job data for jobs gap analysis")

    # ── 2. Build matrices ────────────────────────────────────────────
    user_matrix = _build_dimension_matrix(user_jobs, "occupations")
    comp_matrix = _build_dimension_matrix(comp_jobs, "occupations")
    task_manager.update_progress(task_id, 60)

    # ── 3. Aggregate ─────────────────────────────────────────────────
    user_totals = _aggregate_matrix(user_matrix)
    comp_totals = _aggregate_matrix(comp_matrix)
    task_manager.update_progress(task_id, 70)

    dimension_ids = list(set(user_totals) | set(comp_totals))
    labels = _resolve_labels("occupation", dimension_ids)
    classification = classify_gap_distribution(
        user_totals,
        comp_totals,
        labels=labels,
        max_items_per_bucket=n_occupations,
    )
    comparison = _build_top_records(user_totals, comp_totals, labels, n_occupations)
    task_manager.update_progress(task_id, 85)

    chart_rows = _build_chart_rows(classification, n_occupations)

    return {
        "analysis_type": "jobs-gap",
        "competitor_count": len(competitor_org_ids),
        "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
        "total_skills_analyzed": 0,
        "result_data": {
            "dimension_type": "occupation",
            "classification": classification,
            "occupation_comparison": comparison,
            "job_statistics": {
                "user_company_jobs": len(user_jobs),
                "competitor_jobs": len(comp_jobs),
                "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
            },
            "filters_applied": {"sector": sector_filter, "region": region_filter},
            "parameters_used": {"n_occupations": n_occupations},
            "analysis_summary": classification.get("summary", {}),
        },
        "visualization_data": {
            "bar": chart_rows,
            "radar": chart_rows,
            "bubble": chart_rows,
        },
    }

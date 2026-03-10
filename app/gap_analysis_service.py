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
from sklearn.preprocessing import MultiLabelBinarizer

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


# ── Helpers ──────────────────────────────────────────────────────────────

def _fetch_org_jobs(org_id: int, label: str) -> List[Dict]:
    """Fetch all job postings for an organization via the Tracker."""
    logger.info("Fetching jobs for %s (org_id=%d)", label, org_id)
    jobs = tracker_client.fetch_all_jobs_for_org(org_id)
    logger.info("Fetched %d jobs for %s", len(jobs), label)
    return jobs


def _build_skills_matrix(jobs: List[Dict]) -> pd.DataFrame:
    """Build a binary skills matrix from job items."""
    df = pd.DataFrame(jobs)
    skills_lists = df["skills"].apply(lambda x: x if isinstance(x, list) else ([x] if x else []))
    mlb = MultiLabelBinarizer()
    skills_binary = pd.DataFrame(
        mlb.fit_transform(skills_lists),
        columns=mlb.classes_,
    )
    meta = df[["id"]].reset_index(drop=True)
    return pd.concat([meta, skills_binary], axis=1)


def _build_occupations_matrix(jobs: List[Dict]) -> pd.DataFrame:
    """Build a binary occupations matrix from job items."""
    df = pd.DataFrame(jobs)
    occ_lists = df["occupations"].apply(lambda x: x if isinstance(x, list) else ([x] if x else []))
    mlb = MultiLabelBinarizer()
    occ_binary = pd.DataFrame(
        mlb.fit_transform(occ_lists),
        columns=mlb.classes_,
    )
    meta = df[["id"]].reset_index(drop=True)
    return pd.concat([meta, occ_binary], axis=1)


def _aggregate_matrix(matrix_df: pd.DataFrame) -> pd.DataFrame:
    """Sum all binary columns (skip 'id') and return a single-row DataFrame."""
    skill_cols = [c for c in matrix_df.columns if c != "id"]
    return matrix_df[skill_cols].sum().to_frame().T


def _compare_top_n(
    user_agg: pd.DataFrame, comp_agg: pd.DataFrame, n: int
) -> Dict[str, Any]:
    """Compare top-n columns between user and competition aggregates."""
    user_row = user_agg.iloc[0]
    comp_row = comp_agg.iloc[0]

    user_top = user_row.sort_values(ascending=False).head(n).index
    comp_top = comp_row.sort_values(ascending=False).head(n).index

    common = user_top.intersection(comp_top)
    only_user = user_top.difference(comp_top)
    only_comp = comp_top.difference(user_top)

    def _to_records(idx: pd.Index, user_vals, comp_vals):
        return [
            {
                "name": col,
                "user_weight": float(user_vals.get(col, 0)),
                "competition_weight": float(comp_vals.get(col, 0)),
                "difference": float(user_vals.get(col, 0) - comp_vals.get(col, 0)),
            }
            for col in idx
        ]

    return {
        "common": _to_records(common, user_row, comp_row),
        "only_in_user": _to_records(only_user, user_row, comp_row),
        "only_in_competition": _to_records(only_comp, user_row, comp_row),
        "summary": {
            "common_count": len(common),
            "only_user_count": len(only_user),
            "only_competition_count": len(only_comp),
        },
    }


# ── Public task functions ────────────────────────────────────────────────


def run_job_ads_retrieval(
    task_id: str,
    user_org_id: int,
    competitor_org_ids: List[int],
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
    user_jobs = _fetch_org_jobs(user_org_id, "user_org")
    for j in user_jobs:
        j["is_user_company"] = True
    all_jobs.extend(user_jobs)
    stats["user_org_jobs"] = len(user_jobs)
    task_manager.update_progress(task_id, 20)

    # Competitor jobs
    total = len(competitor_org_ids)
    for idx, cid in enumerate(competitor_org_ids):
        comp_jobs = _fetch_org_jobs(cid, f"competitor_{cid}")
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
        "result_data": {"jobs": all_jobs, "statistics": stats},
        "visualization_data": {},
    }


def run_skills_gap_analysis(
    task_id: str,
    user_org_id: int,
    competitor_org_ids: List[int],
    n_skills: int = 20,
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
    user_jobs = _fetch_org_jobs(user_org_id, "user_org")
    task_manager.update_progress(task_id, 15)

    comp_jobs: List[Dict] = []
    total = len(competitor_org_ids)
    for idx, cid in enumerate(competitor_org_ids):
        comp_jobs.extend(_fetch_org_jobs(cid, f"competitor_{cid}"))
        task_manager.update_progress(task_id, 15 + 35 * (idx + 1) / total)

    if not user_jobs or not comp_jobs:
        raise ValueError("Insufficient job data for skills gap analysis")

    # ── 2. Build matrices ────────────────────────────────────────────
    user_matrix = _build_skills_matrix(user_jobs)
    comp_matrix = _build_skills_matrix(comp_jobs)
    task_manager.update_progress(task_id, 60)

    # ── 3. Aggregate ─────────────────────────────────────────────────
    user_agg = _aggregate_matrix(user_matrix)
    comp_agg = _aggregate_matrix(comp_matrix)
    task_manager.update_progress(task_id, 70)

    # ── 4. Compare ───────────────────────────────────────────────────
    comparison = _compare_top_n(user_agg, comp_agg, n_skills)
    task_manager.update_progress(task_id, 85)

    # ── 5. Visualization data ────────────────────────────────────────
    user_top = user_agg.iloc[0].sort_values(ascending=False).head(n_skills)
    comp_top = comp_agg.iloc[0].sort_values(ascending=False).head(n_skills)

    all_top_labels = list(dict.fromkeys(list(user_top.index) + list(comp_top.index)))

    radar_data = [
        {
            "skill": label,
            "user": float(user_agg.iloc[0].get(label, 0)),
            "competition": float(comp_agg.iloc[0].get(label, 0)),
        }
        for label in all_top_labels[:n_skills]
    ]

    histogram_data = {
        "user_skills": {str(k): float(v) for k, v in user_top.items()},
        "competition_skills": {str(k): float(v) for k, v in comp_top.items()},
    }

    bubble_data = [
        {
            "skill": label,
            "user_weight": float(user_agg.iloc[0].get(label, 0)),
            "competition_weight": float(comp_agg.iloc[0].get(label, 0)),
            "difference": float(user_agg.iloc[0].get(label, 0) - comp_agg.iloc[0].get(label, 0)),
        }
        for label in all_top_labels[:n_skills]
    ]

    return {
        "analysis_type": "skills-gap",
        "competitor_count": len(competitor_org_ids),
        "total_skills_analyzed": len(user_agg.columns) + len(comp_agg.columns),
        "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
        "result_data": {
            "skills_comparison": comparison,
            "job_statistics": {
                "user_company_jobs": len(user_jobs),
                "competitor_jobs": len(comp_jobs),
                "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
            },
            "parameters_used": {"n_skills": n_skills},
        },
        "visualization_data": {
            "radar": radar_data,
            "histogram": histogram_data,
            "bubble": bubble_data,
        },
    }


def run_jobs_gap_analysis(
    task_id: str,
    user_org_id: int,
    competitor_org_ids: List[int],
    n_occupations: int = 10,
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
    user_jobs = _fetch_org_jobs(user_org_id, "user_org")
    task_manager.update_progress(task_id, 15)

    comp_jobs: List[Dict] = []
    total = len(competitor_org_ids)
    for idx, cid in enumerate(competitor_org_ids):
        comp_jobs.extend(_fetch_org_jobs(cid, f"competitor_{cid}"))
        task_manager.update_progress(task_id, 15 + 35 * (idx + 1) / total)

    if not user_jobs or not comp_jobs:
        raise ValueError("Insufficient job data for jobs gap analysis")

    # ── 2. Build matrices ────────────────────────────────────────────
    user_matrix = _build_occupations_matrix(user_jobs)
    comp_matrix = _build_occupations_matrix(comp_jobs)
    task_manager.update_progress(task_id, 60)

    # ── 3. Aggregate ─────────────────────────────────────────────────
    user_agg = _aggregate_matrix(user_matrix)
    comp_agg = _aggregate_matrix(comp_matrix)
    task_manager.update_progress(task_id, 70)

    # ── 4. Compare ───────────────────────────────────────────────────
    comparison = _compare_top_n(user_agg, comp_agg, n_occupations)
    task_manager.update_progress(task_id, 85)

    # ── 5. Visualization data ────────────────────────────────────────
    user_top = user_agg.iloc[0].sort_values(ascending=False).head(n_occupations)
    comp_top = comp_agg.iloc[0].sort_values(ascending=False).head(n_occupations)

    all_top_labels = list(dict.fromkeys(list(user_top.index) + list(comp_top.index)))

    radar_data = [
        {
            "occupation": label,
            "user": float(user_agg.iloc[0].get(label, 0)),
            "competition": float(comp_agg.iloc[0].get(label, 0)),
        }
        for label in all_top_labels[:n_occupations]
    ]

    bubble_data = [
        {
            "occupation": label,
            "user_weight": float(user_agg.iloc[0].get(label, 0)),
            "competition_weight": float(comp_agg.iloc[0].get(label, 0)),
            "difference": float(user_agg.iloc[0].get(label, 0) - comp_agg.iloc[0].get(label, 0)),
        }
        for label in all_top_labels[:n_occupations]
    ]

    treemap_data = [
        {
            "occupation": label,
            "user_count": int(user_agg.iloc[0].get(label, 0)),
            "competition_count": int(comp_agg.iloc[0].get(label, 0)),
            "total": int(user_agg.iloc[0].get(label, 0)) + int(comp_agg.iloc[0].get(label, 0)),
        }
        for label in all_top_labels[:n_occupations]
    ]

    return {
        "analysis_type": "jobs-gap",
        "competitor_count": len(competitor_org_ids),
        "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
        "total_skills_analyzed": 0,
        "result_data": {
            "occupation_comparison": comparison,
            "job_statistics": {
                "user_company_jobs": len(user_jobs),
                "competitor_jobs": len(comp_jobs),
                "total_jobs_analyzed": len(user_jobs) + len(comp_jobs),
            },
            "parameters_used": {"n_occupations": n_occupations},
        },
        "visualization_data": {
            "radar": radar_data,
            "bubble": bubble_data,
            "treemap": treemap_data,
        },
    }

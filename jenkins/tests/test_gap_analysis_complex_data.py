import json
import sys
from pathlib import Path

import pandas as pd
import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = PROJECT_ROOT / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

import jobs_analysis  # noqa: E402
import skills_analysis  # noqa: E402


ANALYSIS_MODULES = [skills_analysis, jobs_analysis]


def load_complex_jobs() -> pd.DataFrame:
    fixture_path = Path(__file__).with_name("gap_analysis_complex_jobs.json")
    return pd.DataFrame(json.loads(fixture_path.read_text()))


@pytest.mark.parametrize("analysis_module", ANALYSIS_MODULES)
def test_complex_employee_context_matches_skills_occupations_and_scalar_values(analysis_module):
    jobs = load_complex_jobs()

    company, competition = analysis_module._split_company_competition(
        jobs,
        my_company_rows=3,
        company_skill_ids=["esco:skill:python", 301, "esco:skill:cloud"],
        company_occupation_ids=["esco:occupation:data-engineer"],
    )

    assert company["id"].tolist() == [1001, 1003, 1004, 1005, 1013, 1014]
    assert competition["id"].tolist() == [
        1002,
        1006,
        1007,
        1008,
        1009,
        1010,
        1011,
        1012,
        1015,
    ]
    assert len(company) + len(competition) == len(jobs)
    assert set(company["id"]).isdisjoint(competition["id"])


@pytest.mark.parametrize("analysis_module", ANALYSIS_MODULES)
def test_unmatched_employee_context_falls_back_to_configured_first_rows(analysis_module):
    jobs = load_complex_jobs()

    company, competition = analysis_module._split_company_competition(
        jobs,
        my_company_rows=4,
        company_skill_ids=["esco:skill:not-present"],
        company_occupation_ids=["esco:occupation:not-present"],
    )

    assert company["id"].tolist() == [1001, 1002, 1003, 1004]
    assert competition["id"].tolist() == list(range(1005, 1016))


@pytest.mark.parametrize("analysis_module", ANALYSIS_MODULES)
def test_empty_employee_context_uses_positional_fallback_without_data_loss(analysis_module):
    jobs = load_complex_jobs()

    company, competition = analysis_module._split_company_competition(
        jobs,
        my_company_rows=5,
        company_skill_ids=[None, ""],
        company_occupation_ids=None,
    )

    assert company["id"].tolist() == [1001, 1002, 1003, 1004, 1005]
    assert competition["id"].tolist() == list(range(1006, 1016))


@pytest.mark.parametrize("analysis_module", ANALYSIS_MODULES)
def test_normalize_esco_values_accepts_scalar_and_deduplicates_lists(analysis_module):
    assert analysis_module._normalize_esco_values("esco:skill:python") == {
        "esco:skill:python"
    }
    assert analysis_module._normalize_esco_values(301) == {"301"}
    assert analysis_module._normalize_esco_values([301, "301", None, "", "  "]) == {
        "301"
    }


@pytest.mark.parametrize("analysis_module", ANALYSIS_MODULES)
def test_split_handles_empty_jobs_dataframe(analysis_module):
    jobs = pd.DataFrame(columns=["id", "skills", "occupations"])

    company, competition = analysis_module._split_company_competition(
        jobs,
        my_company_rows=10,
        company_skill_ids=["esco:skill:python"],
    )

    assert company.empty
    assert competition.empty
    assert list(company.columns) == ["id", "skills", "occupations"]
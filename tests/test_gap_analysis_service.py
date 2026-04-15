from app import gap_analysis_service


def _job(job_id, title, description, location, skills, occupations):
    return {
        "id": job_id,
        "title": title,
        "description": description,
        "location": location,
        "skills": skills,
        "occupations": occupations,
    }


def _mock_fetch_all_jobs_for_org(organization_id):
    jobs = {
        1: [
            _job(1, "Data Engineer", "Data platform work", "Athens", ["skill-python", "skill-sql"], ["occ-data-engineer"]),
            _job(2, "Sales Lead", "Commercial planning", "Athens", ["skill-crm"], ["occ-sales-manager"]),
        ],
        2: [
            _job(3, "Data Scientist", "Data modelling", "Athens", ["skill-python", "skill-ml"], ["occ-data-scientist"]),
            _job(4, "Backend Engineer", "Platform work", "Berlin", ["skill-python"], ["occ-software-engineer"]),
        ],
        3: [
            _job(5, "Support Agent", "Customer support", "Madrid", ["skill-support"], ["occ-support-agent"])
        ],
    }
    return jobs[organization_id]


def test_run_job_ads_retrieval_filters_and_summarizes(monkeypatch):
    monkeypatch.setattr(
        gap_analysis_service.tracker_client,
        "fetch_all_jobs_for_org",
        _mock_fetch_all_jobs_for_org,
    )
    monkeypatch.setattr(gap_analysis_service.task_manager, "update_progress", lambda *_args: None)

    result = gap_analysis_service.run_job_ads_retrieval(
        "task-1",
        1,
        [2, 3],
        sector_filter="data",
        region_filter="athens",
    )

    assert result["analysis_type"] == "job-ads"
    assert result["total_jobs_analyzed"] == 2
    assert result["total_skills_analyzed"] == 3
    assert result["result_data"]["statistics"]["jobs_by_competitor"] == {"2": 1, "3": 0}
    assert result["result_data"]["filters_applied"] == {"sector": "data", "region": "athens"}


def test_run_skills_gap_analysis_returns_missing_skills(monkeypatch):
    monkeypatch.setattr(
        gap_analysis_service.tracker_client,
        "fetch_all_jobs_for_org",
        _mock_fetch_all_jobs_for_org,
    )
    monkeypatch.setattr(
        gap_analysis_service.tracker_client,
        "fetch_skill_labels",
        lambda identifiers: {
            "skill-python": "Python",
            "skill-sql": "SQL",
            "skill-ml": "Machine Learning",
            "skill-crm": "CRM",
        },
    )
    monkeypatch.setattr(gap_analysis_service.task_manager, "update_progress", lambda *_args: None)

    result = gap_analysis_service.run_skills_gap_analysis("task-2", 1, [2], n_skills=10)

    classification = result["result_data"]["classification"]
    missing_ids = {row["id"] for row in classification["missing"]}

    assert result["analysis_type"] == "skills-gap"
    assert result["result_data"]["dimension_type"] == "skill"
    assert "skill-ml" in missing_ids
    assert any(row["label"] == "Machine Learning" for row in result["visualization_data"]["bar"])


def test_run_jobs_gap_analysis_returns_missing_occupations(monkeypatch):
    monkeypatch.setattr(
        gap_analysis_service.tracker_client,
        "fetch_all_jobs_for_org",
        _mock_fetch_all_jobs_for_org,
    )
    monkeypatch.setattr(
        gap_analysis_service.tracker_client,
        "fetch_occupation_labels",
        lambda identifiers: {
            "occ-data-engineer": "Data Engineer",
            "occ-sales-manager": "Sales Manager",
            "occ-data-scientist": "Data Scientist",
            "occ-software-engineer": "Software Engineer",
        },
    )
    monkeypatch.setattr(gap_analysis_service.task_manager, "update_progress", lambda *_args: None)

    result = gap_analysis_service.run_jobs_gap_analysis("task-3", 1, [2], n_occupations=10)

    classification = result["result_data"]["classification"]
    missing_ids = {row["id"] for row in classification["missing"]}

    assert result["analysis_type"] == "jobs-gap"
    assert result["result_data"]["dimension_type"] == "occupation"
    assert "occ-data-scientist" in missing_ids
    assert any(row["label"] == "Data Scientist" for row in result["visualization_data"]["bar"])
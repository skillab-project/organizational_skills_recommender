from app import recruitment_service


def test_register_employees_stores_cleaned_dataset():
    employees = [
        {
            "employee_id": "E-1",
            "full_name": "Alice Example",
            "department": "Engineering",
            "skills": [
                {"skill_id": "skill-python", "skill_label": " Python ", "proficiency": 4},
                {"skill_label": "Ignored", "proficiency": 6},
            ],
        },
        {
            "employee_id": "E-2",
            "full_name": "Bob Example",
            "skills": [
                {"skill_label": "SQL", "proficiency": 5},
                {"skill_label": "Low", "proficiency": 0},
            ],
        },
    ]

    result = recruitment_service.register_employees("org-1", employees)

    assert result["company_id"] == "org-1"
    assert result["employees_count"] == 2
    assert result["departments"] == ["Engineering", "Unknown"]

    stored_dataset = recruitment_service._employee_datasets[result["dataset_id"]]
    assert stored_dataset["employees"][0]["skills"] == [
        {
            "skill_id": "skill-python",
            "skill_label": "Python",
            "proficiency": 4.0,
        }
    ]
    assert stored_dataset["employees"][1]["skills"] == [
        {
            "skill_id": None,
            "skill_label": "SQL",
            "proficiency": 5.0,
        }
    ]


def test_compute_recruitment_strategy_uses_mocked_objectives_and_supply(monkeypatch):
    mocked_objectives = {
        "company_skills": [
            {
                "skill_label": "Python",
                "inferred_importance": 3.0,
                "esco_skill_id": "skill-python",
            },
            {
                "skill_label": "SQL",
                "inferred_importance": 1.0,
                "esco_skill_id": "skill-sql",
            },
        ],
        "department_skills": {
            "Engineering": [
                {
                    "skill_label": "Python",
                    "inferred_importance": 2.0,
                    "esco_skill_id": "skill-python",
                }
            ]
        },
    }

    monkeypatch.setattr(
        recruitment_service,
        "extract_objective_skills",
        lambda **_kwargs: mocked_objectives,
    )
    monkeypatch.setattr(
        recruitment_service,
        "_recommend_external_candidates",
        lambda **_kwargs: {
            "remaining_openings": 1,
            "priority_skills": ["skill-python", "skill-sql"],
            "supply_recommendations": [
                {
                    "supply_skill_label": "python engineer",
                    "available_profiles": 10,
                    "matched_priority_skills": ["skill-python"],
                    "relevance": 1,
                }
            ],
        },
    )

    session = recruitment_service.compute_recruitment_strategy(
        {
            "company_id": "org-1",
            "company_objective": "ignored in test",
            "department_objectives": {"Engineering": "ignored in test"},
            "target_openings": 2,
            "internal_similarity_threshold": 0.7,
            "employees": [
                {
                    "employee_id": "E-1",
                    "full_name": "Alice Example",
                    "department": "Engineering",
                    "skills": [
                        {
                            "skill_id": "skill-python",
                            "skill_label": "Python",
                            "proficiency": 5,
                        },
                        {
                            "skill_id": "skill-sql",
                            "skill_label": "SQL",
                            "proficiency": 3,
                        },
                    ],
                },
                {
                    "employee_id": "E-2",
                    "full_name": "Bob Example",
                    "department": "Sales",
                    "skills": [
                        {
                            "skill_label": "Communication",
                            "proficiency": 5,
                        }
                    ],
                },
            ],
        }
    )

    assert session["company_id"] == "org-1"
    assert len(session["internal_candidates"]) == 1
    assert session["internal_candidates"][0]["employee_id"] == "E-1"
    assert session["remaining_openings"] == 1
    assert session["external_recommendations"]["priority_skills"][0] == "skill-python"
    assert session["external_recommendations"]["supply_recommendations"][0]["supply_skill_label"] == "python engineer"
    assert "Recruitment Strategy One-Pager" in session["one_pager_report"]


def test_update_hr_review_recomputes_remaining_openings(monkeypatch):
    session_id = "recruitment_test"
    with recruitment_service._lock:
        recruitment_service._recruitment_sessions[session_id] = {
            "session_id": session_id,
            "company_id": "org-1",
            "target_openings": 2,
            "candidates": [
                {
                    "employee_id": "E-1",
                    "top_gap_skills": [{"skill_key": "skill-python", "gap": 2.0}],
                },
                {
                    "employee_id": "E-2",
                    "top_gap_skills": [{"skill_key": "skill-sql", "gap": 1.0}],
                },
            ],
            "decisions": {},
            "interviews": [],
            "remaining_openings": 2,
            "external_recommendations": {
                "remaining_openings": 2,
                "priority_skills": [],
                "supply_recommendations": [],
            },
        }

    monkeypatch.setattr(
        recruitment_service,
        "_recommend_external_candidates",
        lambda **_kwargs: {
            "remaining_openings": 1,
            "priority_skills": ["skill-python"],
            "supply_recommendations": [
                {
                    "supply_skill_label": "python engineer",
                    "available_profiles": 5,
                    "matched_priority_skills": ["skill-python"],
                    "relevance": 1,
                }
            ],
        },
    )

    result = recruitment_service.update_hr_review(
        session_id,
        {
            "decisions": [
                {"employee_id": "E-1", "decision": "approved", "comments": "Ready"},
                {"employee_id": "E-2", "decision": "rejected", "comments": "Mismatch"},
            ],
            "interviews": [
                {
                    "employee_id": "E-1",
                    "interviewer": "HR Lead",
                    "summary": "Strong fit",
                    "score": 4.5,
                }
            ],
        },
    )

    assert result == {
        "session_id": session_id,
        "approved_count": 1,
        "pending_count": 0,
        "rejected_count": 1,
        "remaining_openings": 1,
    }

    session = recruitment_service.get_recruitment_session(session_id)
    assert session["decisions"]["E-1"]["decision"] == "approved"
    assert session["interviews"][0]["interviewer"] == "HR Lead"
    assert session["external_recommendations"]["remaining_openings"] == 1
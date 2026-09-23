"""
Integration tests that call the real workforce recommender (LLM + Tracker API)
and inspect intermediate results for quality.

These tests require:
- LLM_API_URL and LLM_API_TOKEN environment variables (or .env file)
- Network access to Tracker API (https://skillab-tracker.csd.auth.gr/api)
- Employee Management credentials and network access

Run with: pytest test_workforce_recommender_intermediate.py -v -s
"""
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = PROJECT_ROOT / "integration"
if str(INTEGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(INTEGRATION_DIR))

from workforce_recommender import (
    SkillExtractor,
    ObjectiveIn,
    WorkforceRecommendationRequest,
    extract_employee_skills,
    extract_objective_skills,
    recommend_workforce_strategy,
    summarize_market_role,
    compute_skill_overlap,
    EmployeeProfileIn,
)
from external_queries import api_get_profiles


# --- Expected AI/ML-related keywords to validate extracted skills ---
AI_RELATED_TERMS = {
    "machine learning", "artificial intelligence", "deep learning",
    "natural language processing", "nlp", "neural network", "data science",
    "python", "ai", "large language model", "llm", "retrieval",
    "prompt", "vector", "embedding", "transformer", "chatbot",
    "automation", "integration", "api", "cloud", "model",
    "generative", "rag", "knowledge", "assistant", "copilot",
    "document", "extraction", "processing", "support",
}


def load_test_payload() -> dict:
    test_dir = Path(__file__).resolve().parent
    return json.loads((test_dir / "workforce_recommender_inputs.json").read_text())


def load_employee_management_responses() -> dict:
    test_dir = Path(__file__).resolve().parent
    return json.loads((test_dir / "employee_management_responses.json").read_text())


def load_test_objective() -> dict:
    responses = load_employee_management_responses()
    return {
        "company_objectives": responses["organization"]["objectives"],
        "department_objectives": responses["department"]["objectives"],
    }


def skill_labels_contain_ai_terms(skill_labels):
    """Check if at least some extracted skill labels relate to AI/tech domain."""
    matches = []
    for label in skill_labels:
        label_lower = label.lower()
        for term in AI_RELATED_TERMS:
            if term in label_lower:
                matches.append(label)
                break
    return matches


# ===========================================================================
# TEST 1: Skills extracted from objectives are relevant to AI/ML domain
# ===========================================================================
class TestObjectiveSkillExtraction:
    """Verify that skills extracted from the company/department objectives are sensible."""

    @pytest.fixture(scope="class")
    def objective_skills(self):
        objective = ObjectiveIn(**load_test_objective())
        extractor = SkillExtractor()
        labels = extract_objective_skills(objective, extractor)
        return labels

    def test_objective_skills_are_strings(self, objective_skills):
        """All extracted skills must be plain string labels."""
        for label in objective_skills:
            assert isinstance(label, str), f"Expected string label, got {type(label)}: {label}"
            assert len(label) >= 3, f"Skill label too short: '{label}'"

    def test_objective_skills_not_empty(self, objective_skills):
        """The LLM should extract at least 3 skills from the AI-focused objectives."""
        assert len(objective_skills) >= 3, (
            f"Too few skills extracted from objectives: {objective_skills}"
        )

    def test_objective_skills_relate_to_ai_domain(self, objective_skills):
        """At least some extracted skills should be relevant to AI/ML/engineering."""
        matched = skill_labels_contain_ai_terms(objective_skills)
        print(f"\n  Objective skills ({len(objective_skills)} total):")
        for label in objective_skills:
            marker = " [match]" if label in matched else ""
            print(f"    - {label}{marker}")
        assert len(matched) >= 2, (
            f"Only {len(matched)} skills seem AI-related out of {len(objective_skills)}: "
            f"{objective_skills}"
        )


# ===========================================================================
# TEST 2: Employee reskilling suggestions rank AI-relevant employees highest
# ===========================================================================
class TestEmployeeRankingQuality:
    """Verify that employees most relevant to AI are ranked highest for reskilling."""

    @pytest.fixture(scope="class")
    def full_result(self):
        payload_data = load_test_payload()
        request = WorkforceRecommendationRequest(**payload_data)
        result = recommend_workforce_strategy(request, 7)
        return result

    def test_top_candidate_is_ai_relevant(self, full_result):
        """The top-ranked employee should have an AI/ML related role."""
        employees = full_result["employees"]
        assert len(employees) > 0, "No employees in result"

        top = employees[0]
        ai_roles = {"machine learning", "ai", "data", "ml"}
        role_lower = top["current_role"].lower()
        is_ai_role = any(term in role_lower for term in ai_roles)
        print(f"\n  Top candidate: {top['name']} ({top['current_role']})")
        print(f"  Readiness score: {top['readiness_score']}")
        print(f"  Overlap ratio: {top['overlap_ratio']}")
        assert is_ai_role, (
            f"Top candidate '{top['name']}' has role '{top['current_role']}' "
            "which doesn't seem AI-related. Expected ML/AI/Data engineer on top."
        )

    def test_employees_sorted_by_readiness(self, full_result):
        """Employees must be sorted by readiness_score descending."""
        employees = full_result["employees"]
        scores = [emp["readiness_score"] for emp in employees]
        print(f"\n  Employee readiness scores (sorted):")
        for emp in employees:
            print(f"    {emp['name']:12s} | score={emp['readiness_score']:.3f} | overlap={emp['overlap_ratio']:.3f}")
        assert scores == sorted(scores, reverse=True), (
            f"Employees not sorted by readiness: {scores}"
        )

    def test_frontend_devops_rank_lower(self, full_result):
        """Frontend/DevOps/Product employees should rank lower than ML/AI employees."""
        employees = full_result["employees"]
        low_relevance_roles = {"frontend", "devops", "product"}
        high_relevance_roles = {"machine learning", "ai", "data"}

        high_rank_indices = []
        low_rank_indices = []
        for i, emp in enumerate(employees):
            role_lower = emp["current_role"].lower()
            if any(term in role_lower for term in high_relevance_roles):
                high_rank_indices.append(i)
            elif any(term in role_lower for term in low_relevance_roles):
                low_rank_indices.append(i)

        if high_rank_indices and low_rank_indices:
            best_high = min(high_rank_indices)
            best_low = min(low_rank_indices)
            assert best_high < best_low, (
                f"AI/ML employee ranked at {best_high} but non-relevant employee ranked at {best_low}"
            )


# ===========================================================================
# TEST 3: Gap skills are truly missing from all employees
# ===========================================================================
class TestGapSkillsCorrectness:
    """Verify that gap skills are genuinely not covered by any employee."""

    @pytest.fixture(scope="class")
    def full_result(self):
        payload_data = load_test_payload()
        request = WorkforceRecommendationRequest(**payload_data)
        result = recommend_workforce_strategy(request, 7)
        return result

    def test_gap_skills_not_covered_by_any_employee(self, full_result):
        """Each gap skill must NOT appear in any employee's skills."""
        gap_skills = set(s.lower() for s in full_result["market_insights"]["gap_skills"])
        covered_skills = set(s.lower() for s in full_result["company_snapshot"]["covered_skills"])

        violations = gap_skills & covered_skills
        print(f"\n  Gap skills ({len(gap_skills)}):")
        for skill in full_result["market_insights"]["gap_skills"]:
            in_company = "VIOLATION - also in covered!" if skill.lower() in covered_skills else ""
            print(f"    - {skill} {in_company}")
        assert not violations, (
            f"These skills are listed as gap BUT are covered by employees: {violations}"
        )

    def test_gap_skills_not_in_employee_matched_skills(self, full_result):
        """No employee should have a gap skill in their matched_skills list."""
        gap_skills = set(s.lower() for s in full_result["market_insights"]["gap_skills"])

        for emp in full_result["employees"]:
            emp_matched = set(s.lower() for s in emp["matched_skills"])
            overlap = gap_skills & emp_matched
            assert not overlap, (
                f"Employee {emp['name']} has gap skills in their matched_skills: {overlap}"
            )

    def test_gap_skills_are_subset_of_target_skills(self, full_result):
        """Gap skills should all be from the target skill set."""
        gap_set = set(s.lower() for s in full_result["market_insights"]["gap_skills"])
        target_set = set(s.lower() for s in full_result["market_insights"]["top_market_skills"])
        not_in_target = gap_set - target_set
        assert not not_in_target, (
            f"Gap skills not in target set: {not_in_target}"
        )


# ===========================================================================
# TEST 4: Revelio profiles contain skills that are missing in the company
# ===========================================================================
class TestRevelioProfilesQuality:
    """Verify that suggested Revelio profiles have skills the company lacks."""

    @pytest.fixture(scope="class")
    def full_result(self):
        payload_data = load_test_payload()
        request = WorkforceRecommendationRequest(**payload_data)
        result = recommend_workforce_strategy(request, 7)
        return result

    def test_revelio_candidates_returned(self, full_result):
        """When external hire is recommended, Revelio candidates should be returned."""
        action = full_result["recommendation"]["action"]
        if action == "reskill":
            pytest.skip("Algorithm chose reskill; no Revelio profiles to validate.")

        profile = full_result["recommendation"]["external_hiring_profile"]
        assert profile is not None, "external_hiring_profile should not be None for external_hire"
        candidates = profile.get("top_candidates", [])
        print(f"\n  Revelio candidates returned: {len(candidates)}")
        for c in candidates:
            print(f"    - {c.get('name', 'N/A')} | role={c.get('current_role', 'N/A')} | match={c.get('match_ratio', 0):.3f}")
        assert len(candidates) > 0, "No Revelio candidates found for external hiring"

    def test_revelio_candidates_have_gap_skills(self, full_result):
        """Top Revelio candidates should cover at least some of the company's gap skills."""
        action = full_result["recommendation"]["action"]
        if action == "reskill":
            pytest.skip("Algorithm chose reskill; no Revelio profiles to validate.")

        profile = full_result["recommendation"]["external_hiring_profile"]
        candidates = profile.get("top_candidates", [])
        if not candidates:
            pytest.skip("No Revelio candidates returned (API may be unavailable)")

        gap_skills = set(s.lower() for s in full_result["market_insights"]["gap_skills"])

        # Check if top candidate covers at least one gap skill
        top = candidates[0]
        top_skills = set(s.lower() for s in top.get("skills", []))
        gap_covered_by_top = gap_skills & top_skills

        # Also check with fuzzy token overlap
        from workforce_recommender import normalize_text_tokens
        if not gap_covered_by_top:
            for gap_skill in gap_skills:
                gap_tokens = normalize_text_tokens(gap_skill)
                for top_skill in top_skills:
                    top_tokens = normalize_text_tokens(top_skill)
                    if not gap_tokens or not top_tokens:
                        continue
                    intersection = gap_tokens & top_tokens
                    union = gap_tokens | top_tokens
                    if len(intersection) / len(union) >= 0.5:
                        gap_covered_by_top.add(gap_skill)
                        break

        print(f"\n  Company gap skills ({len(gap_skills)}):")
        for skill in full_result["market_insights"]["gap_skills"]:
            covered = " [in top candidate]" if skill.lower() in gap_covered_by_top else ""
            print(f"    - {skill}{covered}")
        print(f"\n  Top candidate '{top.get('name')}' covers {len(gap_covered_by_top)}/{len(gap_skills)} gap skills")

        assert len(gap_covered_by_top) > 0, (
            f"Top Revelio candidate '{top.get('name')}' covers NONE of the {len(gap_skills)} gap skills. "
            "The profile query may not be returning relevant results."
        )

    def test_revelio_candidates_sorted_by_match(self, full_result):
        """Revelio candidates should be sorted by match_ratio descending."""
        action = full_result["recommendation"]["action"]
        if action == "reskill":
            pytest.skip("Algorithm chose reskill; no Revelio profiles to validate.")

        profile = full_result["recommendation"]["external_hiring_profile"]
        candidates = profile.get("top_candidates", [])
        if len(candidates) < 2:
            pytest.skip("Not enough candidates to check sorting")

        ratios = [c["match_ratio"] for c in candidates]
        assert ratios == sorted(ratios, reverse=True), (
            f"Revelio candidates not sorted by match_ratio: {ratios}"
        )

    def test_recommended_candidate_is_best(self, full_result):
        """The recommended_candidate should be the one with highest match_ratio."""
        action = full_result["recommendation"]["action"]
        if action == "reskill":
            pytest.skip("Algorithm chose reskill; no Revelio profiles to validate.")

        profile = full_result["recommendation"]["external_hiring_profile"]
        candidates = profile.get("top_candidates", [])
        recommended = profile.get("recommended_candidate")
        if not candidates or not recommended:
            pytest.skip("No candidates or recommendation available")

        assert recommended["profile_id"] == candidates[0]["profile_id"], (
            f"Recommended candidate (id={recommended['profile_id']}) is not the top-ranked one "
            f"(id={candidates[0]['profile_id']})"
        )


# ===========================================================================
# TEST 5: Skill overlap computation is correct
# ===========================================================================
class TestSkillOverlapComputation:
    """Verify the fuzzy skill matching logic works correctly."""

    def test_exact_match(self):
        """Exact matches should be found."""
        result = compute_skill_overlap(
            ["machine learning", "Python programming"],
            ["machine learning", "data analysis"]
        )
        assert "machine learning" in result["matched"]
        assert "data analysis" in result["missing"]
        assert result["overlap_ratio"] == 0.5

    def test_fuzzy_token_match(self):
        """Token overlap >= 0.5 should count as a match."""
        result = compute_skill_overlap(
            ["Python data analysis"],
            ["data analysis"]
        )
        # "data analysis" tokens are subset of "Python data analysis" tokens
        assert "data analysis" in result["matched"]
        assert result["overlap_ratio"] == 1.0

    def test_no_overlap(self):
        """Completely different skills should show 0 overlap."""
        result = compute_skill_overlap(
            ["frontend development", "React"],
            ["machine learning", "deep learning"]
        )
        assert result["overlap_ratio"] == 0.0
        assert len(result["missing"]) == 2

    def test_empty_target(self):
        """Empty target should return 0 overlap."""
        result = compute_skill_overlap(["machine learning"], [])
        assert result["overlap_ratio"] == 0.0

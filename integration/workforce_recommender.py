import json
import math
import os
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import logging

from openai import OpenAI
from openpyxl import load_workbook
from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)

try:
    from .external_queries import (
        api_get_jobs,
        api_get_profiles,
        get_employee_management_objectives,
        get_employee_management_profiles,
        get_skill_keywords,
    )
except ImportError:
    from external_queries import (
        api_get_jobs,
        api_get_profiles,
        get_employee_management_objectives,
        get_employee_management_profiles,
        get_skill_keywords,
    )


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

ESCO_MAPPING_DIR = Path(__file__).resolve().parent / "esco_mapping"


def resolve_mapping_workbook(candidates: List[str]) -> Path:
    """Resolve an ESCO workbook path from the mapping directory with legacy fallback."""
    search_roots = [ESCO_MAPPING_DIR, Path(__file__).resolve().parent]
    for root in search_roots:
        for filename in candidates:
            candidate = root / filename
            if candidate.exists():
                return candidate
    raise FileNotFoundError(
        "Could not find ESCO mapping workbook. Checked: "
        + ", ".join(str(root / name) for root in search_roots for name in candidates)
    )


class EmployeeProfileIn(BaseModel):
    employee_id: str
    name: str
    current_role: str
    description: str = ""
    skills: List[str] = Field(default_factory=list)


class ObjectiveIn(BaseModel):
    company_objectives: List[str] = Field(default_factory=list)
    department_objectives: List[str] = Field(default_factory=list)


class WorkforceRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department_id: Optional[int] = Field(default=None, gt=0)
    market_page_size: int = Field(default=2500, ge=1)
    top_market_skills: int = Field(default=12, ge=1, le=500)
    reskill_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    test: str = Field( default=None, description="Type of recommendation: 'reskill' or 'hire'")


def normalize_llm_base_url(api_url: str) -> str:
    api_url = api_url.rstrip("/")
    if api_url.endswith("/v1"):
        return api_url
    return f"{api_url}/v1"


def normalize_text_tokens(value: str) -> Set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", value.lower()) if token}


def normalize_skill_label(label: str) -> str:
    """Normalize a skill label for comparison: lowercase and strip whitespace."""
    return label.strip().lower()


def _lexical_skill_match(skill_a: str, skill_b: str) -> bool:
    """Match skills using exact normalized label or strong token overlap.

    Only exact (normalized) equality or a Jaccard token overlap >= 0.5 counts.
    A bare token-subset rule was removed: it let a single common word
    (e.g. "data", "design", "development") mark a target skill as covered,
    which made `gap_skills` come back empty.
    """
    norm_a = normalize_skill_label(skill_a)
    norm_b = normalize_skill_label(skill_b)
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True

    tokens_a = normalize_text_tokens(norm_a)
    tokens_b = normalize_text_tokens(norm_b)
    if not tokens_a or not tokens_b:
        return False

    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    jaccard = len(intersection) / len(union) if union else 0.0
    return jaccard >= 0.5


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)


class SkillEmbeddingMatcher:
    """Compute semantic skill similarity with embeddings from the inference server."""

    def __init__(self, client: OpenAI, model: str, threshold: float = 0.75) -> None:
        self.client = client
        self.model = model
        self.threshold = threshold
        self.enabled = bool(model)
        self._cache: Dict[str, List[float]] = {}

    def _normalize_inputs(self, values: List[str]) -> List[str]:
        return dedupe_preserve_order([v for v in values if v and v.strip()])

    def preload(self, values: List[str]) -> None:
        if not self.enabled:
            return
        normalized_values = self._normalize_inputs(values)
        uncached_values = [value for value in normalized_values if value not in self._cache]
        if not uncached_values:
            return

        try:
            response = self.client.embeddings.create(model=self.model, input=uncached_values)
        except Exception:
            self.enabled = False
            return

        for value, item in zip(uncached_values, response.data):
            self._cache[value] = list(item.embedding)

    def is_semantic_match(self, skill_a: str, skill_b: str) -> bool:
        if not self.enabled:
            return False

        self.preload([skill_a, skill_b])
        if not self.enabled:
            return False

        embedding_a = self._cache.get(skill_a)
        embedding_b = self._cache.get(skill_b)
        if not embedding_a or not embedding_b:
            return False

        return _cosine_similarity(embedding_a, embedding_b) >= self.threshold


def skills_match(
    skill_a: str,
    skill_b: str,
    embedding_matcher: Optional[SkillEmbeddingMatcher] = None,
) -> bool:
    if _lexical_skill_match(skill_a, skill_b):
        return True
    if embedding_matcher:
        return embedding_matcher.is_semantic_match(skill_a, skill_b)
    return False


def dedupe_preserve_order(values: List[str]) -> List[str]:
    seen = set()
    result = []
    for value in values:
        normalized = value.strip().lower()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(value.strip())
    return result


def strip_json_fence(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_+-]*\n", "", text)
        text = re.sub(r"\n```$", "", text)
    return text.strip()


def find_header_index(header: tuple, candidate_names: List[str]) -> int:
    """Find a column index by matching normalized header names."""
    normalized_candidates = {name.strip().lower() for name in candidate_names}
    for idx, value in enumerate(header):
        normalized_value = str(value).strip().lower() if value is not None else ""
        if normalized_value in normalized_candidates:
            return idx
    raise ValueError(f"Could not find any of columns {candidate_names} in workbook header: {header}")


@lru_cache(maxsize=1)
def load_skill_label_map() -> Dict[str, str]:
    workbook_path = resolve_mapping_workbook([
        "mapping_of_ESCO_skills.xlsx",
        "new_ESCO_mapping.xlsx",
    ])
    workbook = load_workbook(workbook_path, read_only=True)
    worksheet = workbook.active
    rows = worksheet.iter_rows(values_only=True)
    header = next(rows)
    concept_index = find_header_index(header, ["conceptUri", "concept_uri", "uri"])
    label_index = find_header_index(header, ["preferredLabel", "preferred_label", "label"])
    mapping = {}
    for row in rows:
        concept_uri = row[concept_index]
        label = row[label_index]
        if concept_uri and label:
            mapping[str(concept_uri)] = str(label)
    return mapping


@lru_cache(maxsize=1)
def load_occupation_label_map() -> Dict[str, str]:
    workbook_path = resolve_mapping_workbook([
        "mapping_of_ESCO_occupations.xlsx",
        "ESCO_mapping_occupations.xlsx",
    ])
    workbook = load_workbook(workbook_path, read_only=True)
    worksheet = workbook.active
    rows = worksheet.iter_rows(values_only=True)
    header = next(rows)
    concept_index = find_header_index(header, ["conceptUri", "concept_uri", "uri"])
    label_index = find_header_index(header, ["preferredLabel", "preferred_label", "label"])
    mapping = {}
    for row in rows:
        concept_uri = row[concept_index]
        label = row[label_index]
        if concept_uri and label:
            mapping[str(concept_uri)] = str(label)
    return mapping


def _parse_llm_skills_json(content: str) -> List[str]:
    """Parse LLM output into a list of skill label strings, handling broken JSON."""
    try:
        payload = json.loads(strip_json_fence(content))
    except json.JSONDecodeError:
        # LLM returned broken JSON; salvage quoted strings as skill labels
        extracted_strings = re.findall(r'"([^"]{3,})"', content)
        payload = {"skills": [s for s in extracted_strings if s != "skills" and not s.startswith("{")]}
    skills = payload.get("skills", [])
    if not isinstance(skills, list):
        return []
    labels = []
    for skill in skills:
        if isinstance(skill, str):
            labels.append(skill)
        elif isinstance(skill, dict) and skill.get("label"):
            labels.append(str(skill["label"]))
    return labels


# --- 5-shot examples for diverse skill extraction ---
SKILL_EXTRACTION_EXAMPLES = [
    {
        "objective": "Implement an AI-powered customer service chatbot that handles support tickets and escalates complex issues to human agents.",
        "skills": ["natural language processing", "large language models", "conversational AI", "prompt engineering", "API integration", "Python programming", "vector databases", "retrieval augmented generation", "software architecture", "user experience design"],
    },
    {
        "objective": "Launch a new clinical trials program for a cardiovascular drug, ensuring regulatory compliance and patient recruitment across multiple hospital sites.",
        "skills": ["clinical trial management", "regulatory affairs", "Good Clinical Practice", "patient recruitment strategies", "biostatistics", "pharmacovigilance", "electronic data capture", "medical writing", "stakeholder communication", "risk assessment"],
    },
    {
        "objective": "Automate our manufacturing assembly line with robotic systems and implement predictive maintenance to reduce downtime by 40%.",
        "skills": ["industrial robotics", "PLC programming", "predictive maintenance", "SCADA systems", "lean manufacturing", "sensor integration", "mechanical engineering", "process optimization", "industrial IoT", "quality control"],
    },
    {
        "objective": "Develop an integrated omnichannel marketing strategy to increase brand awareness in Southeast Asian markets and improve customer retention by 25%.",
        "skills": ["digital marketing strategy", "market research", "content marketing", "social media management", "SEO optimization", "customer relationship management", "marketing analytics", "brand positioning", "cross-cultural communication", "campaign management"],
    },
    {
        "objective": "Design and deliver a blended learning curriculum for corporate leadership development, integrating virtual classrooms with experiential workshops across 12 country offices.",
        "skills": ["instructional design", "learning management systems", "curriculum development", "adult learning theory", "virtual facilitation", "assessment design", "stakeholder management", "cross-cultural training", "program evaluation", "change management"],
    },
]


class SkillExtractor:
    def __init__(self) -> None:
        api_url = os.getenv("LLM_API_URL")
        api_token = os.getenv("LLM_API_TOKEN")
        if not api_url or not api_token:
            raise RuntimeError(
                "Missing LLM credentials. Set LLM_API_URL and LLM_API_TOKEN in the environment or .env file."
            )
        self.model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.client = OpenAI(api_key=api_token, base_url=normalize_llm_base_url(api_url))

    def _build_few_shot_messages(self, objective_text: str) -> List[Dict[str, str]]:
        """Build a message list with 5-shot examples for skill extraction."""
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a skills extraction expert. Given a business objective, "
                    "extract the specific technical and professional skills a team would need. "
                    "Return valid JSON with a single key \"skills\" containing an array of strings. "
                    "Each skill should be specific and actionable (2-4 words preferred). "
                    "Include both technical skills and methodology/process skills. "
                    "Return 8-15 skills. Do NOT return job titles, generic terms, or single words."
                ),
            },
        ]
        # Add few-shot examples
        for example in SKILL_EXTRACTION_EXAMPLES:
            messages.append({"role": "user", "content": f"Objective:\n{example['objective']}"})
            messages.append({"role": "assistant", "content": json.dumps({"skills": example["skills"]})})
        # Add the actual query
        messages.append({"role": "user", "content": f"Objective:\n{objective_text}"})
        return messages

    def extract_skills_for_objective(self, objective_text: str) -> List[str]:
        """Extract skills needed to achieve a business objective. Returns skill labels."""
        logger.info(f"LLM client {self.client}")
        messages = self._build_few_shot_messages(objective_text)
        completion = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=messages,
        )
        content = completion.choices[0].message.content or '{"skills": []}'
        labels = _parse_llm_skills_json(content)
        return dedupe_preserve_order(labels)

    def extract_skills_from_profile(self, role: str, description: str, skill_hints: str) -> List[str]:
        """Extract skills from an employee profile. Returns skill labels."""
        prompt = (
            "Extract all professional and technical skills from this employee profile. "
            "Return valid JSON with a key \"skills\" containing an array of strings. "
            "Each skill should be specific (2-4 words preferred). "
            "Include the explicitly listed skills and any implied by the role/description.\n\n"
            f"Role: {role}\n"
            f"Description: {description}\n"
            f"Listed skills: {skill_hints or 'None'}\n"
        )
        completion = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": "Return only JSON. Do not add markdown fences or explanations.",
                },
                {"role": "user", "content": prompt},
            ],
        )
        content = completion.choices[0].message.content or '{"skills": []}'
        labels = _parse_llm_skills_json(content)
        return dedupe_preserve_order(labels)


# Keep backward-compatible alias
EscoSkillExtractor = SkillExtractor


def resolve_skill_labels(skill_ids: List[str]) -> List[Dict[str, str]]:
    """Resolve ESCO skill IDs to labels. Used for market job skills which are still ESCO URIs."""
    label_map = load_skill_label_map()
    return [{"id": skill_id, "label": label_map.get(skill_id, skill_id)} for skill_id in skill_ids]


def resolve_occupation_label(occupation_id: Optional[str], fallback: str) -> str:
    if not occupation_id:
        return fallback
    return load_occupation_label_map().get(occupation_id, fallback)


def build_query_keywords(objective: ObjectiveIn) -> List[str]:
    return dedupe_preserve_order(
        objective.company_objectives + objective.department_objectives
    )


def build_objective_context(objective: ObjectiveIn) -> str:
    """Create a rich objective context for LLM skill extraction."""
    parts = [
        *[f"Company objective: {item}" for item in objective.company_objectives],
        *[f"Department objective: {item}" for item in objective.department_objectives],
    ]
    return "\n".join([part for part in parts if part])


def resolve_employee_management_objectives(
    payload: WorkforceRecommendationRequest,
    organization_id: int,
) -> ObjectiveIn:
    """Resolve objectives from Employee Management for the requested scope."""
    stored = get_employee_management_objectives(
        organization_id=organization_id,
        department_id=payload.department_id,
    )
    company_objectives = dedupe_preserve_order(stored["company_objectives"])
    department_objectives = dedupe_preserve_order(stored["department_objectives"])

    return ObjectiveIn(
        company_objectives=company_objectives,
        department_objectives=department_objectives,
    )


def extract_employee_skills(employee: EmployeeProfileIn, extractor: SkillExtractor) -> List[str]:
    """Extract employee skills as normalized labels.

    Uses the employee's listed skills directly, enriched by LLM extraction.
    Returns a list of skill label strings (no ESCO mapping).
    """
    # Start with the employee's own listed skills
    direct_labels = list(employee.skills)

    # LLM enrichment from role + description
    try:
        llm_labels = extractor.extract_skills_from_profile(
            employee.current_role, employee.description, ", ".join(employee.skills)
        )
    except Exception:
        llm_labels = []

    return dedupe_preserve_order(direct_labels + llm_labels)


def extract_objective_skills(objective: ObjectiveIn, extractor: SkillExtractor) -> List[str]:
    """Extract skills needed for the objective. Returns skill labels (not ESCO IDs)."""
    objective_context = build_objective_context(objective)
    return extractor.extract_skills_for_objective(objective_context)


def compute_skill_overlap(
    employee_skills: List[str],
    target_skills: List[str],
    embedding_matcher: Optional[SkillEmbeddingMatcher] = None,
) -> Dict[str, Any]:
    """Compute overlap between employee skills and target skills using lexical + embedding matching."""
    matched = []
    missing = []

    for target_skill in target_skills:
        is_matched = any(
            skills_match(target_skill, employee_skill, embedding_matcher)
            for employee_skill in employee_skills
        )
        if is_matched:
            matched.append(target_skill)
        else:
            missing.append(target_skill)

    overlap_ratio = round(len(matched) / len(target_skills), 3) if target_skills else 0.0

    return {
        "matched": matched,
        "missing": missing,
        "overlap_ratio": overlap_ratio,
    }


def summarize_market_role(keywords: List[str], request: WorkforceRecommendationRequest) -> Dict[str, Any]:
    # The tracker API caps the number of items returned per page (observed max:
    # 100), so fetch in pages until we have collected `market_page_size` items
    # (or the API runs out of results). This ensures `jobs_analyzed` reflects
    # the requested `market_page_size` rather than a single page's worth.
    keywords = [keyword for keyword in (keywords or []) if keyword and keyword.strip()]
    if not keywords:
        # A keyword-less /jobs query asks the tracker for every job posting and
        # it fails (500/504) after minutes, so never send one.
        logger.warning("No market keywords (no skills or objectives); skipping the tracker /jobs query")
        return {
            "query_keywords": [],
            "jobs_count": 0,
            "items": [],
            "target_role_id": None,
            "target_role_label": "Target role",
            "market_skills": [],
        }

    target_count = request.market_page_size
    page_size = 25000
    matching_items: List[dict] = []
    total_count = 0
    page = 1
    while len(matching_items) < target_count:
        result = api_get_jobs(
            page=page,
            page_size=page_size,
            keywords=keywords,
            keywords_logic="or",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )
        items = result.get("items", [])
        if not items:
            break
        matching_items.extend(items)
        total_count = result.get("count", 0)
        page += 1
    matching_items = matching_items[:target_count]

    occupation_counter: Counter[str] = Counter()
    title_counter: Counter[str] = Counter()
    skill_counter: Counter[str] = Counter()

    label_map = load_skill_label_map()

    for item in matching_items:
        occupations = item.get("occupations") or []
        titles = item.get("title")
        if titles:
            title_counter[str(titles)] += 1
        for occupation_id in occupations:
            occupation_counter[str(occupation_id)] += 1
        for skill_id in item.get("skills") or []:
            # Convert ESCO IDs from jobs to labels for consistent comparison
            skill_label = label_map.get(str(skill_id), str(skill_id))
            skill_counter[skill_label] += 1

    target_role_id = occupation_counter.most_common(1)[0][0] if occupation_counter else None
    fallback_label = title_counter.most_common(1)[0][0] if title_counter else "Target role"
    target_role_label = resolve_occupation_label(target_role_id, fallback_label)

    top_market_skills = [skill_label for skill_label, _ in skill_counter.most_common(request.top_market_skills)]
    return {
        "query_keywords": keywords,
        "jobs_count": total_count,
        "items": matching_items,
        "target_role_id": target_role_id,
        "target_role_label": target_role_label,
        "market_skills": top_market_skills,
    }


def calculate_role_similarity(current_role: str, target_role: str) -> float:
    current_tokens = normalize_text_tokens(current_role)
    target_tokens = normalize_text_tokens(target_role)
    if not current_tokens or not target_tokens:
        return 0.0
    overlap = len(current_tokens & target_tokens)
    union = len(current_tokens | target_tokens)
    return round(overlap / union, 3) if union else 0.0


def collect_workforce_inputs(
    payload: WorkforceRecommendationRequest,
    organization_id: int,
) -> Dict[str, Any]:
    """Fetch everything the recommendation needs from Employee Management.

    This is fast (Employee Management only) and is also used as the change
    fingerprint: when any of it changes, a stored recommendation is outdated.
    """
    # Desired-state skills for the organization/department, fetched directly from
    # employee-management (GET /skills/department/{id} or /skills/organization/{id}).
    objective_skills = get_skill_keywords(
        organization_id=organization_id,
        department_id=payload.department_id,
    )
    # Natural-language objectives for the organization/department; used as
    # additional market-search keywords and returned in the response.
    objective = resolve_employee_management_objectives(payload, organization_id)
    employees = get_employee_management_profiles(
        organization_id=organization_id,
        department_id=payload.department_id,
    )
    return {
        "objective_skills": objective_skills,
        "objective": objective.model_dump(),
        "employees": employees,
    }


def recommend_workforce_strategy(
    payload: WorkforceRecommendationRequest,
    organization_id: int,
    inputs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if inputs is None:
        inputs = collect_workforce_inputs(payload, organization_id)
    objective_skills = list(inputs.get("objective_skills") or [])
    objective = ObjectiveIn(**(inputs.get("objective") or {}))
    employees = list(inputs.get("employees") or [])
    extractor = SkillExtractor()
    embedding_model = os.getenv("LLM_EMBEDDING_MODEL", os.getenv("LLM_MODEL", ""))
    embedding_threshold = float(os.getenv("EMBEDDING_SIMILARITY_THRESHOLD", "0.75"))
    embedding_matcher = SkillEmbeddingMatcher(
        client=extractor.client,
        model=embedding_model,
        threshold=embedding_threshold,
    )

    # Market search is kept only to determine the target role; its skills are not
    # merged into the target set (the desired skills come from the API above).
    # The natural-language objectives are included as search keywords so they
    # influence the target role selection.
    market_keywords = dedupe_preserve_order(
        objective_skills + build_query_keywords(objective)
    )
    market_summary = summarize_market_role(market_keywords, payload)

    # Target skills are the desired-state skills from employee-management.
    target_skills = dedupe_preserve_order(objective_skills)

    employee_profiles = []
    all_company_skills = []  # type: List[str]

    for employee_data in employees:
        employee = EmployeeProfileIn(**employee_data)
        employee_skills = extract_employee_skills(employee, extractor)
        all_company_skills.extend(employee_skills)
        employee_profiles.append(
            {
                "employee_id": employee.employee_id,
                "name": employee.name,
                "current_role": employee.current_role,
                "skills": employee_skills,
            }
        )

    # Preload embeddings once so skill matching uses inference-server vectors consistently.
    embedding_matcher.preload(dedupe_preserve_order(target_skills + all_company_skills))

    # Determine gap: target skills not covered by any employee
    gap_skills = []
    for skill in target_skills:
        covered = any(skills_match(skill, company_skill, embedding_matcher) for company_skill in all_company_skills)
        if not covered:
            gap_skills.append(skill)

    # Rank employees by readiness
    ranked_candidates = []
    for employee in employee_profiles:
        overlap_result = compute_skill_overlap(
            employee["skills"],
            target_skills,
            embedding_matcher=embedding_matcher,
        )
        role_similarity = calculate_role_similarity(employee["current_role"], market_summary["target_role_label"])
        readiness_score = round((0.7 * overlap_result["overlap_ratio"]) + (0.3 * role_similarity), 3)
        ranked_candidates.append(
            {
                "employee_id": employee["employee_id"],
                "name": employee["name"],
                "current_role": employee["current_role"],
                "overlap_ratio": overlap_result["overlap_ratio"],
                "role_similarity": role_similarity,
                "readiness_score": readiness_score,
                "matched_skills": overlap_result["matched"],
                "missing_skills": overlap_result["missing"],
                "skills": employee["skills"],
            }
        )

    ranked_candidates.sort(key=lambda item: (item["readiness_score"], item["overlap_ratio"]), reverse=True)
    best_candidate = ranked_candidates[0] if ranked_candidates else None
    recommendation_action = "external_hire"
    recommendation_reason = "No current employee covers enough of the target role skill set."

    if best_candidate and target_skills:
        if best_candidate["overlap_ratio"] >= payload.reskill_threshold or len(best_candidate["missing_skills"]) <= 2:
            recommendation_action = "reskill"
            recommendation_reason = (
                f"{best_candidate['name']} already covers {best_candidate['overlap_ratio']:.0%} "
                "of the target skill set and is the fastest internal path to the objective."
            )
        else:
            recommendation_reason = (
                f"The strongest internal candidate, {best_candidate['name']}, covers only "
                f"{best_candidate['overlap_ratio']:.0%} of the target skill set, so hiring is lower risk."
            )

    response = {
        "objective": {
            "skills": objective_skills,
            "company_objectives": objective.company_objectives,
            "department_objectives": objective.department_objectives,
        },
        "target_role": {
            "id": market_summary["target_role_id"],
            "label": market_summary["target_role_label"],
        },
        "market_insights": {
            "query_keywords": market_summary["query_keywords"],
            "jobs_analyzed": len(market_summary["items"]),
            "total_market_matches": market_summary["jobs_count"],
            "top_market_skills": target_skills,
            "gap_skills": gap_skills,
        },
        "company_snapshot": {
            "employee_count": len(employees),
            "covered_skills": dedupe_preserve_order(all_company_skills),
        },
        "recommendation": {
            "action": recommendation_action,
            "reason": recommendation_reason,
            "recommended_employee": best_candidate,
            "external_hiring_profile": None,
        },
        "employees": ranked_candidates,
    }

    if recommendation_action == "external_hire":
        # Query Revelio profiles using gap skills as keywords. Keywords must
        # never be empty: a keyword-less /profiles query scans every profile and
        # the tracker times out (500). Fall back to the target role label when
        # the gap/target skill sets are empty.
        search_keywords = gap_skills[:10] if gap_skills else target_skills[:10]
        if not search_keywords:
            search_keywords = [market_summary["target_role_label"]]
        try:
            profiles_result = api_get_profiles(
                source="revelio",
                keywords=search_keywords,
                keywords_logic="or",
                page=1,
                page_size=2000,
            )
            revelio_candidates = []
            label_map = load_skill_label_map()
            for profile in profiles_result.get("items", []):
                # Profile skills come as ESCO IDs from the tracker - resolve to labels
                profile_skill_ids = [str(s) for s in (profile.get("skills") or [])]
                profile_skill_labels = [label_map.get(sid, sid) for sid in profile_skill_ids]
                overlap_result = compute_skill_overlap(
                    profile_skill_labels,
                    target_skills,
                    embedding_matcher=embedding_matcher,
                )
                revelio_candidates.append({
                    "profile_id": profile.get("id"),
                    # Tracker /api/profiles returns `full_name` and `occupation`
                    # (not `name`/`title`); keep legacy keys as fallbacks.
                    "name": profile.get("full_name") or profile.get("name") or "Unknown",
                    "current_role": (
                        profile.get("occupation")
                        or profile.get("title")
                        or profile.get("current_role")
                        or ""
                    ),
                    "source": profile.get("source", "revelio"),
                    "match_ratio": overlap_result["overlap_ratio"],
                    "matched_skills": overlap_result["matched"],
                    "skills": profile_skill_labels,
                })
            revelio_candidates.sort(key=lambda c: c["match_ratio"], reverse=True)
        except Exception:
            revelio_candidates = []

        response["recommendation"]["external_hiring_profile"] = {
            "role": market_summary["target_role_label"],
            "priority_skills": gap_skills[:5],
            "top_candidates": revelio_candidates,
            "recommended_candidate": revelio_candidates[0] if revelio_candidates else None,
        }

    return response

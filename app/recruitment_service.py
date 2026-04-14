from __future__ import annotations

import math
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Dict, Iterable, List, Tuple

from app import tracker_client

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z\-\+\.]{2,}")
_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "that",
    "this",
    "will",
    "our",
    "per",
    "are",
    "not",
    "but",
    "you",
    "your",
    "their",
    "its",
    "about",
    "across",
    "through",
    "them",
    "have",
    "has",
    "had",
    "been",
    "being",
    "can",
    "could",
    "should",
    "would",
    "need",
    "needs",
    "new",
    "all",
    "any",
    "more",
}

_lock = Lock()
_employee_datasets: Dict[str, Dict[str, Any]] = {}
_recruitment_sessions: Dict[str, Dict[str, Any]] = {}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_skill_key(skill_id: str | None, skill_label: str) -> str:
    return (skill_id or skill_label).strip().lower()


def _clean_label(label: str) -> str:
    return label.strip()


def _tokenize(text: str) -> List[str]:
    tokens = [tok.lower() for tok in _TOKEN_RE.findall(text or "")]
    return [tok for tok in tokens if tok not in _STOPWORDS]


def _extract_skill_candidates(text: str, max_skills: int) -> List[Tuple[str, float]]:
    tokens = _tokenize(text)
    if not tokens:
        return []

    uni_counts = Counter(tokens)
    bi_counts = Counter(" ".join(bg) for bg in zip(tokens, tokens[1:]))

    scored: Dict[str, float] = {}
    for key, count in uni_counts.items():
        scored[key] = float(count)
    for key, count in bi_counts.items():
        scored[key] = scored.get(key, 0.0) + float(count) * 1.5

    return sorted(scored.items(), key=lambda kv: kv[1], reverse=True)[:max_skills]


def _match_catalog_skills(
    text: str,
    candidate_skill_labels: List[str] | None,
    max_skills: int,
) -> List[Tuple[str, float]]:
    if not candidate_skill_labels:
        return _extract_skill_candidates(text, max_skills)

    lowered = f" {text.lower()} "
    matches: List[Tuple[str, float]] = []
    for label in candidate_skill_labels:
        normalized = label.strip().lower()
        if not normalized:
            continue
        hits = lowered.count(f" {normalized} ")
        if hits > 0:
            matches.append((_clean_label(label), float(hits)))

    if matches:
        return sorted(matches, key=lambda kv: kv[1], reverse=True)[:max_skills]

    return _extract_skill_candidates(text, max_skills)


def _try_map_esco(skills: Iterable[Tuple[str, float]]) -> List[Dict[str, Any]]:
    labels = [label for label, _ in skills]
    mapped = tracker_client.map_skill_labels_to_esco(labels)
    mapped_by_label = {row["skill_label"].lower(): row for row in mapped}

    output = []
    for label, score in skills:
        mapped_row = mapped_by_label.get(label.lower())
        output.append(
            {
                "skill_label": label,
                "inferred_importance": float(score),
                "esco_skill_id": mapped_row.get("esco_skill_id") if mapped_row else None,
            }
        )
    return output


def extract_objective_skills(
    company_objective: str,
    department_objectives: Dict[str, str],
    candidate_skill_labels: List[str] | None,
    max_skills: int,
) -> Dict[str, Any]:
    company = _match_catalog_skills(company_objective, candidate_skill_labels, max_skills)
    dept_out: Dict[str, List[Dict[str, Any]]] = {}
    for dept, objective in (department_objectives or {}).items():
        dept_skills = _match_catalog_skills(objective, candidate_skill_labels, max_skills)
        dept_out[dept] = _try_map_esco(dept_skills)

    return {
        "company_skills": _try_map_esco(company),
        "department_skills": dept_out,
    }


def register_employees(company_id: str, employees: List[Dict[str, Any]]) -> Dict[str, Any]:
    normalized: List[Dict[str, Any]] = []
    departments = set()

    for employee in employees:
        department = employee.get("department", "Unknown")
        departments.add(department)

        normalized_skills: List[Dict[str, Any]] = []
        for skill in employee.get("skills", []):
            proficiency = float(skill.get("proficiency", 0))
            if proficiency < 1 or proficiency > 5:
                continue
            normalized_skills.append(
                {
                    "skill_id": skill.get("skill_id"),
                    "skill_label": _clean_label(skill.get("skill_label", "")),
                    "proficiency": proficiency,
                }
            )

        normalized.append(
            {
                "employee_id": employee.get("employee_id"),
                "full_name": employee.get("full_name"),
                "department": department,
                "skills": normalized_skills,
            }
        )

    dataset_id = f"employees_{uuid.uuid4().hex[:16]}"
    payload = {
        "dataset_id": dataset_id,
        "company_id": company_id,
        "employees": normalized,
        "created_at": _utc_now(),
    }

    with _lock:
        _employee_datasets[dataset_id] = payload

    return {
        "dataset_id": dataset_id,
        "company_id": company_id,
        "employees_count": len(normalized),
        "departments": sorted(departments),
    }


def _vectorize_employee(
    employee: Dict[str, Any],
    objective_weights: Dict[str, float],
    employee_skill_weights: Dict[str, float],
) -> Dict[str, float]:
    vec: Dict[str, float] = defaultdict(float)
    for skill in employee.get("skills", []):
        key = _normalize_skill_key(skill.get("skill_id"), skill.get("skill_label", ""))
        weight = float(employee_skill_weights.get(key, employee_skill_weights.get(skill.get("skill_label", "").lower(), 1.0)))
        vec[key] += float(skill.get("proficiency", 0.0)) * weight

    # Keep only dimensions present in objectives so similarity focuses on target goals.
    return {k: vec.get(k, 0.0) for k in objective_weights}


def _cosine_similarity(lhs: Dict[str, float], rhs: Dict[str, float]) -> float:
    keys = set(lhs) | set(rhs)
    if not keys:
        return 0.0

    dot = sum(lhs.get(k, 0.0) * rhs.get(k, 0.0) for k in keys)
    lhs_norm = math.sqrt(sum((lhs.get(k, 0.0) ** 2) for k in keys))
    rhs_norm = math.sqrt(sum((rhs.get(k, 0.0) ** 2) for k in keys))
    if lhs_norm == 0 or rhs_norm == 0:
        return 0.0
    return float(dot / (lhs_norm * rhs_norm))


def _build_objective_weights(
    extracted: Dict[str, Any],
    objective_skill_weights: Dict[str, float],
) -> Dict[str, float]:
    weights: Dict[str, float] = defaultdict(float)

    for row in extracted.get("company_skills", []):
        key = _normalize_skill_key(row.get("esco_skill_id"), row.get("skill_label", ""))
        custom_weight = float(
            objective_skill_weights.get(key, objective_skill_weights.get(row.get("skill_label", "").lower(), 1.0))
        )
        weights[key] += float(row.get("inferred_importance", 0.0)) * custom_weight

    for dept_rows in extracted.get("department_skills", {}).values():
        for row in dept_rows:
            key = _normalize_skill_key(row.get("esco_skill_id"), row.get("skill_label", ""))
            custom_weight = float(
                objective_skill_weights.get(key, objective_skill_weights.get(row.get("skill_label", "").lower(), 1.0))
            )
            weights[key] += float(row.get("inferred_importance", 0.0)) * custom_weight

    if not weights:
        return {}

    max_w = max(weights.values())
    if max_w <= 0:
        return dict(weights)

    # Normalize to 1..5 scale so it can be compared with proficiency scores.
    normalized = {k: 1.0 + 4.0 * (v / max_w) for k, v in weights.items()}
    return normalized


def _employee_skill_lookup(employee: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = defaultdict(float)
    for skill in employee.get("skills", []):
        key = _normalize_skill_key(skill.get("skill_id"), skill.get("skill_label", ""))
        out[key] = max(out.get(key, 0.0), float(skill.get("proficiency", 0.0)))
    return out


def _build_gap_rows(
    employee: Dict[str, Any],
    objective_vector: Dict[str, float],
) -> List[Dict[str, Any]]:
    skill_map = _employee_skill_lookup(employee)
    gaps: List[Dict[str, Any]] = []
    for key, target_importance in objective_vector.items():
        proficiency = float(skill_map.get(key, 0.0))
        gap = max(0.0, float(target_importance) - proficiency)
        if gap > 0:
            gaps.append(
                {
                    "skill_key": key,
                    "target_importance": float(target_importance),
                    "employee_proficiency": proficiency,
                    "gap": float(gap),
                }
            )

    gaps.sort(key=lambda r: r["gap"], reverse=True)
    return gaps


def _recommend_external_candidates(
    remaining_openings: int,
    aggregate_skill_gaps: Dict[str, float],
    from_date: str | None,
    to_date: str | None,
    supply_source: str | None,
) -> Dict[str, Any]:
    if remaining_openings <= 0:
        return {
            "remaining_openings": 0,
            "priority_skills": [],
            "supply_recommendations": [],
        }

    sorted_gaps = sorted(aggregate_skill_gaps.items(), key=lambda kv: kv[1], reverse=True)
    priority_skills = [skill for skill, _ in sorted_gaps[:15]]

    supply = tracker_client.fetch_profiles_supply(
        limit=300,
        source=supply_source,
        from_date=from_date,
        to_date=to_date,
    )

    supply_rows = []
    for row in supply:
        label = str(row.get("label") or row.get("Var1") or "").lower()
        freq = int(row.get("Freq", 0))
        if not label or freq <= 0:
            continue

        relevance = 0
        matched = []
        for skill in priority_skills:
            if skill in label or label in skill:
                relevance += 1
                matched.append(skill)

        if relevance > 0:
            supply_rows.append(
                {
                    "supply_skill_label": row.get("label") or row.get("Var1"),
                    "available_profiles": freq,
                    "matched_priority_skills": matched,
                    "relevance": relevance,
                }
            )

    supply_rows.sort(key=lambda r: (r["relevance"], r["available_profiles"]), reverse=True)

    return {
        "remaining_openings": remaining_openings,
        "priority_skills": priority_skills,
        "supply_recommendations": supply_rows[:remaining_openings * 3],
    }


def _build_one_pager(
    company_id: str,
    threshold: float,
    internal_candidates: List[Dict[str, Any]],
    remaining_openings: int,
    external_reco: Dict[str, Any],
) -> str:
    lines = [
        "Recruitment Strategy One-Pager",
        f"Company: {company_id}",
        f"Internal similarity threshold: {threshold:.2f}",
        f"Internal recommended candidates: {len(internal_candidates)}",
        f"Remaining openings after internal pass: {remaining_openings}",
        "",
        "Top internal candidates:",
    ]

    for cand in internal_candidates[:10]:
        lines.append(
            f"- {cand['employee_id']} ({cand['full_name']}) | dept={cand['department']} | similarity={cand['similarity']:.3f}"
        )

    lines.append("")
    lines.append("External strategy focus skills:")
    for skill in external_reco.get("priority_skills", [])[:10]:
        lines.append(f"- {skill}")

    lines.append("")
    lines.append("External supply pools:")
    for pool in external_reco.get("supply_recommendations", [])[:10]:
        lines.append(
            f"- {pool['supply_skill_label']} | available_profiles={pool['available_profiles']} | matched={', '.join(pool['matched_priority_skills'][:3])}"
        )

    return "\n".join(lines)


def compute_recruitment_strategy(payload: Dict[str, Any]) -> Dict[str, Any]:
    dataset_id = payload.get("dataset_id")
    employees = payload.get("employees") or []
    if dataset_id:
        with _lock:
            dataset = _employee_datasets.get(dataset_id)
        if not dataset:
            raise ValueError(f"Unknown dataset_id: {dataset_id}")
        employees = dataset.get("employees", [])

    if not employees:
        raise ValueError("No employees provided for recruitment strategy analysis")

    extracted = extract_objective_skills(
        company_objective=payload.get("company_objective", ""),
        department_objectives=payload.get("department_objectives", {}),
        candidate_skill_labels=None,
        max_skills=25,
    )
    objective_vector = _build_objective_weights(
        extracted,
        payload.get("objective_skill_weights", {}),
    )
    if not objective_vector:
        raise ValueError("No objective skills could be inferred from the provided objectives")

    threshold = float(payload.get("internal_similarity_threshold", 0.65))
    employee_weight_cfg = payload.get("employee_skill_weights", {})

    candidate_rows: List[Dict[str, Any]] = []
    aggregate_skill_gaps: Dict[str, float] = defaultdict(float)

    for employee in employees:
        emp_vec = _vectorize_employee(employee, objective_vector, employee_weight_cfg)
        similarity = _cosine_similarity(emp_vec, objective_vector)
        gaps = _build_gap_rows(employee, objective_vector)

        for gap in gaps:
            aggregate_skill_gaps[gap["skill_key"]] += gap["gap"]

        candidate_rows.append(
            {
                "employee_id": employee.get("employee_id"),
                "full_name": employee.get("full_name"),
                "department": employee.get("department"),
                "similarity": similarity,
                "recommended_internal": similarity >= threshold,
                "top_gap_skills": gaps[:8],
            }
        )

    candidate_rows.sort(key=lambda r: r["similarity"], reverse=True)
    internal_candidates = [row for row in candidate_rows if row["recommended_internal"]]

    target_openings = int(payload.get("target_openings", 0))
    remaining_openings = max(0, target_openings - len(internal_candidates))

    time_window = payload.get("time_window") or {}
    external_recommendations = _recommend_external_candidates(
        remaining_openings=remaining_openings,
        aggregate_skill_gaps=aggregate_skill_gaps,
        from_date=time_window.get("from_date"),
        to_date=time_window.get("to_date"),
        supply_source=payload.get("supply_source"),
    )

    session_id = f"recruitment_{uuid.uuid4().hex[:16]}"
    session_payload = {
        "session_id": session_id,
        "company_id": payload.get("company_id"),
        "created_at": _utc_now(),
        "threshold": threshold,
        "target_openings": target_openings,
        "objective_skills": extracted,
        "objective_vector": objective_vector,
        "candidates": candidate_rows,
        "internal_candidates": internal_candidates,
        "decisions": {},
        "interviews": [],
        "remaining_openings": remaining_openings,
        "external_recommendations": external_recommendations,
    }
    session_payload["one_pager_report"] = _build_one_pager(
        company_id=str(payload.get("company_id")),
        threshold=threshold,
        internal_candidates=internal_candidates,
        remaining_openings=remaining_openings,
        external_reco=external_recommendations,
    )

    with _lock:
        _recruitment_sessions[session_id] = session_payload

    return session_payload


def get_recruitment_session(session_id: str) -> Dict[str, Any]:
    with _lock:
        session = _recruitment_sessions.get(session_id)
    if not session:
        raise KeyError(f"Session {session_id} not found")
    return session


def update_hr_review(session_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    with _lock:
        session = _recruitment_sessions.get(session_id)
    if not session:
        raise KeyError(f"Session {session_id} not found")

    decisions_in = payload.get("decisions", [])
    interviews_in = payload.get("interviews", [])

    decisions = session.setdefault("decisions", {})
    for item in decisions_in:
        employee_id = item.get("employee_id")
        if not employee_id:
            continue
        decisions[employee_id] = {
            "decision": item.get("decision"),
            "comments": item.get("comments"),
            "updated_at": _utc_now(),
        }

    interviews = session.setdefault("interviews", [])
    for item in interviews_in:
        interviews.append(
            {
                "employee_id": item.get("employee_id"),
                "interviewer": item.get("interviewer"),
                "summary": item.get("summary"),
                "score": item.get("score"),
                "logged_at": _utc_now(),
            }
        )

    approved_count = sum(1 for v in decisions.values() if v.get("decision") == "approved")
    rejected_count = sum(1 for v in decisions.values() if v.get("decision") == "rejected")
    pending_count = len(decisions) - approved_count - rejected_count

    target_openings = int(session.get("target_openings", 0))
    remaining_openings = max(0, target_openings - approved_count)
    session["remaining_openings"] = remaining_openings

    if remaining_openings != session.get("external_recommendations", {}).get("remaining_openings", 0):
        time_window = {}
        external_reco = _recommend_external_candidates(
            remaining_openings=remaining_openings,
            aggregate_skill_gaps={
                gap["skill_key"]: gap["gap"]
                for cand in session.get("candidates", [])
                for gap in cand.get("top_gap_skills", [])
            },
            from_date=time_window.get("from_date"),
            to_date=time_window.get("to_date"),
            supply_source=None,
        )
        session["external_recommendations"] = external_reco

    with _lock:
        _recruitment_sessions[session_id] = session

    return {
        "session_id": session_id,
        "approved_count": approved_count,
        "pending_count": pending_count,
        "rejected_count": rejected_count,
        "remaining_openings": remaining_openings,
    }

"""AI 3 deterministic scoring explanation and AI 5 advisory related skills."""
from functools import lru_cache

import yaml

from pathlib import Path

from ..core import load_config
from . import matching

PART_ORDER = ("skills", "semantic", "experience", "location", "salary")
MAX_RELATED_PER_BUCKET = 6


@lru_cache
def skill_groups() -> dict[str, list[str]]:
    """Read-only advisory skill groups loaded from config/skill_groups.yaml."""
    path = Path(__file__).resolve().parents[2] / "config" / "skill_groups.yaml"
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    groups: dict[str, list[str]] = {}
    for name, members in raw.items():
        if isinstance(members, list):
            groups[str(name)] = [str(item) for item in members if isinstance(item, str) and item.strip()]
    return groups


def related_skills_for_gap(
    mine_raw: list[str] | None,
    required: list[str],
    missing: list[str],
    limit_per_bucket: int = MAX_RELATED_PER_BUCKET,
) -> dict[str, list[dict]]:
    """Return read-only advisory skills grouped around missing requirements.

    Never mutates profile data, never satisfies missing requirements, and never duplicates job.skills.
    """
    if not missing:
        return {"already_have": [], "learn_next": []}

    groups = skill_groups()
    if not groups:
        return {"already_have": [], "learn_next": []}

    dictionary = matching.skill_dictionary()
    mine_canon = {matching.canonical(s) for s in (mine_raw or []) if isinstance(s, str) and s.strip()}
    required_canon = {matching.canonical(s) for s in required if isinstance(s, str) and s.strip()}

    already_map: dict[str, dict] = {}
    learn_map: dict[str, dict] = {}

    for req_skill in missing:
        req_canon = matching.canonical(req_skill)
        for group_name, members in groups.items():
            member_canons = {matching.canonical(m) for m in members}
            if req_canon not in member_canons:
                continue
            for member in members:
                mem_canon = matching.canonical(member)
                if mem_canon == req_canon or mem_canon in required_canon:
                    continue
                display = dictionary.get(member.strip().lower(), dictionary.get(mem_canon, member))
                target = already_map if mem_canon in mine_canon else learn_map
                entry = target.get(mem_canon)
                if entry is None:
                    target[mem_canon] = {
                        "skill": display,
                        "group": group_name,
                        "for_missing": [req_skill],
                    }
                elif req_skill not in entry["for_missing"]:
                    entry["for_missing"].append(req_skill)

    already = sorted(already_map.values(), key=lambda e: (-len(e["for_missing"]), e["skill"].lower()))[:limit_per_bucket]
    learn = sorted(learn_map.values(), key=lambda e: (-len(e["for_missing"]), e["skill"].lower()))[:limit_per_bucket]
    return {"already_have": already, "learn_next": learn}


def _round_num(value: float | int) -> float | int:
    rounded = round(float(value), 1)
    return int(rounded) if rounded.is_integer() else rounded


def _biggest_drag(parts: list[dict]) -> dict | None:
    order_index = {key: idx for idx, key in enumerate(PART_ORDER)}
    candidates = [p for p in parts if p["counted"] and p["lost_points"] > 0]
    if not candidates:
        return None
    worst = max(candidates, key=lambda p: (p["lost_points"], p["max"], -order_index.get(p["key"], 99)))
    return {
        "key": worst["key"],
        "lost_points": worst["lost_points"],
        "points": worst["points"],
        "max": worst["max"],
        "status": worst["status"],
    }


def explain_score(
    profile: dict,
    job,
    cosine: float | None,
    keys: tuple[str, ...] | None = None,
    blank_experience_is_zero: bool = False,
    base_score: dict | None = None,
) -> dict:
    """Build deterministic structured diagnostics, skill what-if impacts, and advisory related skills."""
    config = load_config()
    weights = config["weights"]
    meta = matching.embedding_metadata()
    low, high = meta["calibration"]

    base = base_score if base_score is not None else matching.score(
        profile, job, cosine, keys=keys, blank_experience_is_zero=blank_experience_is_zero
    )
    direct, alias, missing = matching.classify_skill_matches(profile.get("skills"), job.skills)

    years = profile.get("years")
    raw_location = (profile.get("location") or "").strip()
    raw_job_location = (job.location or "").strip()
    salary = profile.get("salary_million_vnd")

    sem_part = next((p for p in base["parts"] if p["key"] == "semantic"), None)
    sem_status = sem_part["status"] if sem_part else "missing_profile"
    raw_cosine = round(float(cosine), 4) if cosine is not None and sem_status == "ok" else None
    if raw_cosine is None:
        position = None
    elif raw_cosine < low:
        position = "below_range"
    elif raw_cosine > high:
        position = "above_range"
    else:
        position = "in_range"

    semantic_info = {
        "status": sem_status,
        "cosine": raw_cosine,
        "calibration": [low, high],
        "calibration_status": meta["calibration_status"],
        "position": position,
        "embedding_model": meta["model"],
        "embedding_dimensions": meta["dimensions"],
    }

    part_diagnostics: list[dict] = []
    for part in base["parts"]:
        key = part["key"]
        status = part["status"]
        max_pts = part["max"]
        pts = part["points"]
        lost = max_pts - pts
        counted = max_pts > 0
        detail: dict = {}

        if key == "skills":
            if not job.skills:
                detail = {"reason": "no_required_skills"}
            elif status == "missing_profile":
                detail = {"reason": "missing_profile_zero"}
            else:
                detail = {
                    "reason": "skills_ratio",
                    "matched_count": len(direct) + len(alias),
                    "direct_count": len(direct),
                    "alias_count": len(alias),
                    "required_count": len(job.skills),
                }
        elif key == "semantic":
            detail = {
                "reason": "semantic_ok" if status == "ok" else status,
                "cosine": raw_cosine,
                "position": position,
            }
        elif key == "experience":
            if status == "no_requirement":
                detail = {"reason": "no_requirement"}
            elif status == "not_provided":
                detail = {"reason": "not_provided_excluded"}
            elif status == "missing_profile":
                detail = {"reason": "missing_profile_zero", "required_years": _round_num(job.min_years)}
            elif years is not None and years < job.min_years:
                detail = {
                    "reason": "below_requirement",
                    "candidate_years": _round_num(years),
                    "required_years": _round_num(job.min_years),
                    "gap_years": _round_num(job.min_years - years),
                }
            else:
                detail = {
                    "reason": "meets_requirement",
                    "candidate_years": _round_num(years or 0),
                    "required_years": _round_num(job.min_years),
                    "gap_years": 0,
                }
        elif key == "salary":
            if status == "no_requirement":
                detail = {"reason": "no_requirement"}
            elif status == "not_provided":
                detail = {"reason": "not_provided_excluded"}
            elif salary == 0:
                detail = {"reason": "negotiable_expectation", "offered": _round_num(job.salary_million_vnd)}
            elif salary is not None and job.salary_million_vnd < salary:
                detail = {
                    "reason": "below_expectation",
                    "offered": _round_num(job.salary_million_vnd),
                    "expected": _round_num(salary),
                    "gap_million": _round_num(salary - job.salary_million_vnd),
                }
            else:
                detail = {
                    "reason": "meets_expectation",
                    "offered": _round_num(job.salary_million_vnd),
                    "expected": _round_num(salary or 0),
                    "gap_million": 0,
                }
        elif key == "location":
            if status == "no_requirement":
                detail = {"reason": "no_requirement"}
            elif status == "not_provided":
                detail = {"reason": "not_provided_excluded"}
            elif matching.place(raw_location) == matching.place(raw_job_location):
                detail = {
                    "reason": "location_match",
                    "candidate_location": raw_location,
                    "job_location": raw_job_location,
                    "normalized_match": raw_location.lower() != raw_job_location.lower(),
                }
            else:
                detail = {
                    "reason": "location_mismatch",
                    "candidate_location": raw_location,
                    "job_location": raw_job_location,
                }

        part_diagnostics.append({
            "key": key,
            "status": status,
            "points": pts,
            "max": max_pts,
            "lost_points": lost,
            "configured_weight": weights[key],
            "counted": counted,
            "detail": detail,
        })

    what_if_items: list[tuple[int, dict]] = []
    for idx, req_skill in enumerate(missing):
        sim = matching.score_what_if(
            profile, job, cosine, [req_skill],
            keys=keys, blank_experience_is_zero=blank_experience_is_zero, base=base,
        )
        what_if_items.append((idx, {"skill": req_skill, **sim}))
    what_if_items.sort(key=lambda pair: (-pair[1]["delta"], pair[0]))

    what_if_all = (
        matching.score_what_if(
            profile, job, cosine, missing,
            keys=keys, blank_experience_is_zero=blank_experience_is_zero, base=base,
        )
        if missing else None
    )

    return {
        "total": base["total"],
        "direct_matches": direct,
        "alias_matches": alias,
        "missing": missing,
        "has_required_skills": bool(job.skills),
        "biggest_drag": _biggest_drag(part_diagnostics),
        "semantic": semantic_info,
        "parts": part_diagnostics,
        "excluded_parts": [p["key"] for p in part_diagnostics if p["status"] == "not_provided"],
        "what_if": [item for _, item in what_if_items],
        "what_if_all": what_if_all,
        "related_skills": related_skills_for_gap(profile.get("skills"), job.skills, missing),
    }

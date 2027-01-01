"""AI 2 embeddings and AI 3 scoring. Score and explanation come from the same computation."""
import math
import re
from functools import lru_cache

from ..core import load_config, settings
from .cv_parsing import skill_dictionary

CORE = ("skills", "semantic")
KNOWN_EMBEDDING_DIMS = {
    "intfloat/multilingual-e5-base": 768,
    "intfloat/multilingual-e5-small": 384,
    "intfloat/multilingual-e5-large": 1024,
    "baai/bge-m3": 1024,
}
CONTACT = re.compile(r"\S+@\S+|https?://\S+|(?:\+84|\b0)(?:[ .\-]?\d){9}\b")
LABELLED = re.compile(r"^\s*(họ (và )?tên|full name|name|ngày sinh|date of birth|giới tính|gender|hôn nhân|marital|địa chỉ|address|điện thoại|phone|e-?mail)\b\s*:", re.I)


def profile_text(data: dict) -> str:
    """Only confirmed education, skills and experience are ever embedded."""
    lines = [*data.get("education", []), *data.get("skills", []), *data.get("experience", [])]
    return "\n".join(CONTACT.sub("", line) for line in lines if not LABELLED.match(line)).strip()


def _known_dimensions(model_name: str) -> int | None:
    low = model_name.strip().lower()
    if low in KNOWN_EMBEDDING_DIMS:
        return KNOWN_EMBEDDING_DIMS[low]
    for key, dim in KNOWN_EMBEDDING_DIMS.items():
        short = key.split("/", 1)[-1]
        if short in low:
            return dim
    return None


def embedding_metadata(model_name: str | None = None) -> dict:
    """Return configured embedding model and calibration metadata without loading weights."""
    config = load_config()
    name = (model_name if model_name is not None else settings.embedding_model).strip()
    low, high = config["semantic_calibration"]
    status = str(config.get("semantic_calibration_status", "provisional"))
    return {
        "model": name,
        "dimensions": _known_dimensions(name),
        "prefix_mode": "e5" if "e5" in name.lower() else "none",
        "calibration": [float(low), float(high)],
        "calibration_status": status,
    }


def validate_embedding(vector, expected_dim: int | None = None) -> tuple[bool, str | None]:
    """Check that an embedding vector is non-empty, finite, and matches expected_dim when given."""
    if vector is None or len(vector) == 0:
        return False, "empty_embedding"
    for value in vector:
        if isinstance(value, bool):
            return False, "non_finite_embedding"
        try:
            if not math.isfinite(float(value)):
                return False, "non_finite_embedding"
        except (TypeError, ValueError):
            return False, "non_finite_embedding"
    if expected_dim is not None and len(vector) != expected_dim:
        return False, f"dim_mismatch:{len(vector)}!={expected_dim}"
    return True, None


@lru_cache
def model():
    from sentence_transformers import SentenceTransformer  # heavy, worker only
    return SentenceTransformer(settings.embedding_model)


def encode(text: str, kind: str) -> list[float]:
    prefix = f"{kind}: " if "e5" in settings.embedding_model.lower() else ""
    return model().encode(prefix + text, normalize_embeddings=True).tolist()


def _clean_skills(raw: list[str] | None) -> list[str]:
    return [s for s in (raw or []) if isinstance(s, str) and s.strip()]


def canonical(skill: str) -> str:
    key = skill.strip().lower()
    return skill_dictionary().get(key, key).lower()


def place(name: str) -> str:
    key = re.sub(r"^(tp\.?|thành phố)\s*", "", name.strip().lower())
    return {"hcm": "hồ chí minh", "tphcm": "hồ chí minh", "sài gòn": "hồ chí minh", "ho chi minh": "hồ chí minh",
            "hn": "hà nội", "ha noi": "hà nội", "da nang": "đà nẵng", "can tho": "cần thơ"}.get(key, key)


def skill_gap(mine_raw: list[str], required: list[str]) -> tuple[list[str], list[str]]:
    """Required skills split into (matched, missing) after normalisation (AI 3 and AI 5)."""
    mine = {canonical(s) for s in _clean_skills(mine_raw)}
    return [s for s in required if canonical(s) in mine], [s for s in required if canonical(s) not in mine]


def classify_skill_matches(mine_raw: list[str] | None, required: list[str]) -> tuple[list[dict], list[dict], list[str]]:
    """Split required skills into (direct_matches, alias_matches, missing)."""
    dictionary = skill_dictionary()
    mine_exact: dict[str, str] = {}
    mine_by_canon: dict[str, list[str]] = {}
    for raw in _clean_skills(mine_raw):
        cleaned = raw.strip()
        mine_exact.setdefault(cleaned.lower(), cleaned)
        canon_key = canonical(cleaned)
        bucket = mine_by_canon.setdefault(canon_key, [])
        if cleaned not in bucket:
            bucket.append(cleaned)

    direct: list[dict] = []
    alias: list[dict] = []
    missing: list[str] = []
    for req in required:
        req_clean = req.strip()
        req_low = req_clean.lower()
        req_canon = canonical(req_clean)
        canon_display = dictionary.get(req_low, dictionary.get(req_canon, req_clean))
        if req_low in mine_exact:
            direct.append({
                "skill": req,
                "canonical": canon_display,
                "profile_skill": mine_exact[req_low],
                "match_type": "direct",
            })
        elif req_canon in mine_by_canon:
            alias.append({
                "skill": req,
                "canonical": canon_display,
                "profile_skill": mine_by_canon[req_canon][0],
                "match_type": "alias",
            })
        else:
            missing.append(req)
    return direct, alias, missing


def score(profile: dict, job, cosine: float | None, keys: tuple[str, ...] | None = None,
          blank_experience_is_zero: bool = False) -> dict:
    config = load_config()
    low, high = config["semantic_calibration"]
    if high <= low:
        raise ValueError("invalid_semantic_calibration")
    clean_mine = _clean_skills(profile.get("skills"))
    mine = {canonical(s) for s in clean_mine}
    matched, missing = skill_gap(clean_mine, job.skills)
    parts: dict[str, tuple[float | None, str]] = {}

    parts["skills"] = (len(matched) / len(job.skills) if job.skills else 0, "ok" if mine else "missing_profile")
    if not profile_text(profile):
        parts["semantic"] = (0, "missing_profile")
    elif cosine is None:
        parts["semantic"] = (0, "pending")
    else:
        parts["semantic"] = (min(1, max(0, (cosine - low) / (high - low))), "ok")

    # Conditions: no requirement in the job gives 1; a blank candidate preference excludes the part.
    years = profile.get("years")
    location = (profile.get("location") or "").strip()
    salary = profile.get("salary_million_vnd")
    if not job.min_years:
        parts["experience"] = (1, "no_requirement")
    else:
        blank = (0, "missing_profile") if blank_experience_is_zero else (None, "not_provided")
        parts["experience"] = blank if years is None else (min(1, years / job.min_years), "ok")
    if not job.location:
        parts["location"] = (1, "no_requirement")
    else:
        parts["location"] = (None, "not_provided") if not location else (float(place(location) == place(job.location)), "ok")
    if not job.salary_million_vnd:
        parts["salary"] = (1, "no_requirement")
    else:
        parts["salary"] = (None, "not_provided") if salary is None else (min(1, job.salary_million_vnd / salary) if salary else 1, "ok")

    if keys:
        parts = {k: parts[k] for k in keys}

    # Integer maxima summing to 100 over the counted parts (largest remainder).
    active = {k: config["weights"][k] for k, (s, _) in parts.items() if s is not None}
    if active:
        total_weight = sum(active.values())
        exact = {k: w * 100 / total_weight for k, w in active.items()}
        maxima = {k: int(v) for k, v in exact.items()}
        for key in sorted(exact, key=lambda k: maxima[k] - exact[k])[: 100 - sum(maxima.values())]:
            maxima[key] += 1
    else:
        maxima = {}
    result = [{"key": k, "status": status, "max": maxima.get(k, 0),
               "points": int(maxima[k] * s + 0.5) if s is not None else 0} for k, (s, status) in parts.items()]
    return {"total": sum(p["points"] for p in result), "parts": result, "matched": matched, "missing": missing}


def score_what_if(
    profile: dict,
    job,
    cosine: float | None,
    added_skills: list[str],
    keys: tuple[str, ...] | None = None,
    blank_experience_is_zero: bool = False,
    base: dict | None = None,
) -> dict:
    """Estimate score after adding skills via the exact scoring engine (cosine held constant)."""
    current = base if base is not None else score(
        profile, job, cosine, keys=keys, blank_experience_is_zero=blank_experience_is_zero
    )
    existing = _clean_skills(profile.get("skills"))
    existing_canon = {canonical(s) for s in existing}
    merged = list(existing)
    for skill in _clean_skills(added_skills):
        canon_key = canonical(skill)
        if canon_key not in existing_canon:
            existing_canon.add(canon_key)
            merged.append(skill)
    simulated = dict(profile)
    simulated["skills"] = merged
    updated = score(simulated, job, cosine, keys=keys, blank_experience_is_zero=blank_experience_is_zero)
    return {
        "base_total": current["total"],
        "new_total": updated["total"],
        "delta": updated["total"] - current["total"],
        "cosine_held_constant": cosine is not None and bool(profile_text(profile)),
    }

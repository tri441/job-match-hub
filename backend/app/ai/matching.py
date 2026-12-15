"""AI 2 embeddings and AI 3 scoring. Score and explanation come from the same computation."""
import re
from functools import lru_cache

from ..core import load_config, settings
from .cv_parsing import skill_dictionary

CORE = ("skills", "semantic")
CONTACT = re.compile(r"\S+@\S+|https?://\S+|(?:\+84|\b0)(?:[ .\-]?\d){9}\b")
LABELLED = re.compile(r"^\s*(họ (và )?tên|full name|name|ngày sinh|date of birth|giới tính|gender|hôn nhân|marital|địa chỉ|address|điện thoại|phone|e-?mail)\b\s*:", re.I)


def profile_text(data: dict) -> str:
    """Only confirmed education, skills and experience are ever embedded."""
    lines = [*data.get("education", []), *data.get("skills", []), *data.get("experience", [])]
    return "\n".join(CONTACT.sub("", line) for line in lines if not LABELLED.match(line)).strip()


@lru_cache
def model():
    from sentence_transformers import SentenceTransformer  # heavy, worker only
    return SentenceTransformer(settings.embedding_model)


def encode(text: str, kind: str) -> list[float]:
    prefix = f"{kind}: " if "e5" in settings.embedding_model.lower() else ""
    return model().encode(prefix + text, normalize_embeddings=True).tolist()


def canonical(skill: str) -> str:
    key = skill.strip().lower()
    return skill_dictionary().get(key, key).lower()


def place(name: str) -> str:
    key = re.sub(r"^(tp\.?|thành phố)\s*", "", name.strip().lower())
    return {"hcm": "hồ chí minh", "tphcm": "hồ chí minh", "sài gòn": "hồ chí minh", "ho chi minh": "hồ chí minh",
            "hn": "hà nội", "ha noi": "hà nội", "da nang": "đà nẵng", "can tho": "cần thơ"}.get(key, key)


def skill_gap(mine_raw: list[str], required: list[str]) -> tuple[list[str], list[str]]:
    """Required skills split into (matched, missing) after normalisation (AI 3 and AI 5)."""
    mine = {canonical(s) for s in mine_raw}
    return [s for s in required if canonical(s) in mine], [s for s in required if canonical(s) not in mine]


def score(profile: dict, job, cosine: float | None, keys: tuple[str, ...] | None = None,
          blank_experience_is_zero: bool = False) -> dict:
    config = load_config()
    low, high = config["semantic_calibration"]
    mine = {canonical(s) for s in profile.get("skills", [])}
    matched, missing = skill_gap(profile.get("skills", []), job.skills)
    parts: dict[str, tuple[float | None, str]] = {}

    parts["skills"] = (len(matched) / len(job.skills) if job.skills else 0, "ok" if mine else "missing_profile")
    if not profile_text(profile):
        parts["semantic"] = (0, "missing_profile")
    elif cosine is None:
        parts["semantic"] = (0, "pending")
    else:
        parts["semantic"] = (min(1, max(0, (cosine - low) / (high - low))), "ok")

    # Conditions: no requirement in the job gives 1; a blank candidate preference excludes the part.
    years, location, salary = profile.get("years"), profile.get("location", "").strip(), profile.get("salary_million_vnd")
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
    exact = {k: w * 100 / sum(active.values()) for k, w in active.items()}
    maxima = {k: int(v) for k, v in exact.items()}
    for key in sorted(exact, key=lambda k: maxima[k] - exact[k])[: 100 - sum(maxima.values())]:
        maxima[key] += 1
    result = [{"key": k, "status": status, "max": maxima.get(k, 0),
               "points": int(maxima[k] * s + 0.5) if s is not None else 0} for k, (s, status) in parts.items()]
    return {"total": sum(p["points"] for p in result), "parts": result, "matched": matched, "missing": missing}

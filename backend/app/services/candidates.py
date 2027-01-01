"""AI 6: anonymous candidate suggestions with k-anonymity and rare-skill suppression.

Only consenting candidates are ever read. Free-form skills outside skills.yaml are stripped
before matching, scoring and display; rare dictionary skills are suppressed at the cohort level
so neither complement inference (required - missing) nor score differences leak them.
Residual note: precomputed embedding cosines still reflect the underlying profile text."""
from collections import Counter
from types import SimpleNamespace

from sqlalchemy import bindparam, select, text

from ..ai import matching
from ..core import settings
from ..models import Job, Profile, User

LIMIT = 10
PARTS = ("skills", "semantic", "experience")  # location and salary would leak expectations
COSINE = text("""SELECT p.user_id, 1 - (p.embedding <=> j.embedding) FROM job_embeddings j
    JOIN profile_embeddings p ON p.model = j.model
    WHERE j.job_id = :job AND j.model = :model AND p.user_id IN :ids""").bindparams(
    bindparam("ids", expanding=True)
)


def _canonical_unique(raw_skills: list[str], standard: dict[str, str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for skill in raw_skills:
        canon = matching.canonical(skill)
        if canon in standard and canon not in seen:
            seen.add(canon)
            result.append(standard[canon])
    return result


def _suppressed(title: str, min_pool: int) -> dict:
    # Return no exact count and no pending flag so small pools stay indistinguishable.
    return {
        "title": title,
        "candidates": [],
        "suppressed": True,
        "min_pool_size": min_pool,
        "pending": False,
    }


def suggest(db, job: Job) -> dict:
    min_pool = settings.min_pool_size
    min_freq = settings.min_skill_freq
    profiles = db.scalars(select(Profile).join(User, User.id == Profile.user_id).where(
        User.role == "candidate", User.verified, User.locked.is_(False),
        Profile.visibility_consented_at.is_not(None)).order_by(Profile.user_id)).all()
    eligible_profiles = [p for p in profiles if p.data.get("visible_to_employers")]
    if len(eligible_profiles) < min_pool:
        return _suppressed(job.title, min_pool)

    standard = {name.lower(): name for name in matching.skill_dictionary().values()}
    allowed_required = _canonical_unique(job.skills, standard)
    if not allowed_required:
        return _suppressed(job.title, min_pool)

    ids = [p.user_id for p in eligible_profiles]
    cosine = dict(db.execute(COSINE, {"job": job.id, "model": settings.embedding_model, "ids": ids}).all())

    candidates_data = []
    for profile in eligible_profiles:
        std_skills = _canonical_unique(profile.data.get("skills") or [], standard)
        data = {k: profile.data.get(k) for k in ("education", "experience", "years") if profile.data.get(k) is not None}
        data["skills"] = std_skills
        candidates_data.append((profile, std_skills, data))

    cohort = []
    while allowed_required:
        job_view = SimpleNamespace(
            skills=allowed_required,
            min_years=job.min_years,
            location=job.location,
            salary_million_vnd=job.salary_million_vnd,
        )
        req_canon = {matching.canonical(s) for s in allowed_required}
        found = []
        for profile, std_skills, data in candidates_data:
            cos = cosine.get(profile.user_id)
            result = matching.score(data, job_view, cos, keys=PARTS, blank_experience_is_zero=True)
            if not result["matched"]:
                continue
            other_all = sorted({s for s in std_skills if matching.canonical(s) not in req_canon})
            found.append((result["total"], cos or 0.0, result, other_all))
        if len(found) < min_pool:
            return _suppressed(job.title, min_pool)
        found.sort(key=lambda item: (
            -item[0],
            -item[1],
            tuple(item[2]["matched"]),
            tuple(item[2]["missing"]),
            tuple(item[3]),
        ))
        top = found[:LIMIT]
        matched_counts = Counter(
            matching.canonical(s) for _, _, result, _ in top for s in result["matched"]
        )
        pruned = [s for s in allowed_required if matched_counts[matching.canonical(s)] >= min_freq]
        if len(pruned) == len(allowed_required):
            cohort = top
            break
        allowed_required = pruned

    if len(cohort) < min_pool:
        return _suppressed(job.title, min_pool)

    other_counts = Counter(s for _, _, _, other_all in cohort for s in other_all)
    items = [
        result | {"other": [s for s in other_all if other_counts[s] >= min_freq], "rank": n}
        for n, (_, _, result, other_all) in enumerate(cohort, 1)
    ]
    return {
        "title": job.title,
        "candidates": items,
        "suppressed": False,
        "min_pool_size": min_pool,
        "pending": any(p["status"] == "pending" for i in items for p in i["parts"]),
    }

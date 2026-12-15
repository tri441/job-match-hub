"""AI 6: anonymous candidate suggestions. Only consenting candidates are ever read."""
from sqlalchemy import select, text

from ..ai import matching
from ..core import settings
from ..models import Job, Profile, User

LIMIT = 10
PARTS = ("skills", "semantic", "experience")  # location and salary would leak expectations
COSINE = text("""SELECT p.user_id, 1 - (p.embedding <=> j.embedding) FROM job_embeddings j
    JOIN profile_embeddings p ON p.model = j.model WHERE j.job_id = :job AND j.model = :model""")


def suggest(db, job: Job) -> dict:
    profiles = db.scalars(select(Profile).join(User, User.id == Profile.user_id).where(
        User.role == "candidate", User.verified, User.locked.is_(False),
        Profile.visibility_consented_at.is_not(None)).order_by(Profile.user_id)).all()
    cosine = dict(db.execute(COSINE, {"job": job.id, "model": settings.embedding_model}).all())
    standard = {name.lower(): name for name in matching.skill_dictionary().values()}
    found = []
    for profile in profiles:
        if not profile.data.get("visible_to_employers"):
            continue
        data = {k: profile.data.get(k) for k in ("education", "skills", "experience", "years") if profile.data.get(k) is not None}
        result = matching.score(data, job, cosine.get(profile.user_id), keys=PARTS, blank_experience_is_zero=True)
        if not result["matched"]:
            continue
        required = {matching.canonical(s) for s in job.skills}
        # Free-form skill strings could carry personal data: only dictionary names leave the server.
        other = sorted({standard[c] for c in map(matching.canonical, data.get("skills", [])) if c in standard and c not in required})
        found.append((result["total"], cosine.get(profile.user_id) or 0, result | {"other": other}))
    found.sort(key=lambda item: item[:2], reverse=True)
    items = [result | {"rank": n} for n, (_, _, result) in enumerate(found[:LIMIT], 1)]
    return {"title": job.title, "candidates": items,
            "pending": any(p["status"] == "pending" for i in items for p in i["parts"])}

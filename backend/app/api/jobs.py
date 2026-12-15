from datetime import date
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, text

from .. import worker
from ..ai import matching
from ..core import Session, settings
from ..services.auth import limit
from ..services.similar import has_embedding, similar_jobs
from ..models import CvUpload, Job, JobView, Profile, SavedJob, User
from .auth import current_user
from .profile import candidate

router = APIRouter(prefix="/jobs")
NEAREST = text("""SELECT j.job_id, 1 - (j.embedding <=> p.embedding) FROM job_embeddings j
    JOIN profile_embeddings p ON p.model = j.model WHERE p.user_id = :id AND j.model = :model
    ORDER BY j.embedding <=> p.embedding LIMIT :limit""")


def optional_user(session: str | None = Cookie(None)) -> User | None:
    try:
        return current_user(session)
    except HTTPException:
        return None


OPEN = (Job.status == "open") & (Job.deadline.is_(None) | (Job.deadline >= func.current_date()))


def present(db, user: User | None, jobs: list[Job]):
    """Scores, saved state and employer contacts exist only in responses to a signed-in candidate."""
    mine = user.id if user and user.role == "candidate" else None
    profile = db.get(Profile, mine) if mine else None
    cosine = dict(db.execute(NEAREST, {"id": mine, "model": settings.embedding_model, "limit": 10_000}).all()) if profile else {}
    saved = set(db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == mine))) if mine else set()
    today = date.today()
    items = []
    for j in jobs:
        item = {"id": j.id, "title": j.title, "company": j.company, "location": j.location, "salary": j.salary_million_vnd,
                "min_years": j.min_years, "skills": j.skills, "description": j.description, "deadline": j.deadline,
                "saved": j.id in saved, "closed": j.status != "open" or bool(j.deadline and j.deadline < today),
                "score": matching.score(profile.data, j, cosine.get(j.id)) if profile else None}
        if mine:
            item |= {"contact_email": j.contact_email, "contact_phone": j.contact_phone}
        items.append(item)
    pending = any(p["status"] == "pending" for i in items if i["score"] for p in i["score"]["parts"])
    return {"role": user.role if user else None, "has_profile": bool(profile), "pending": pending, "jobs": items}


# Candidates and guests only ever see postings of verified employers.
VERIFIED = Job.hidden.is_(False) & Job.employer_id.in_(select(User.id).where(User.employer_verified, User.locked.is_(False)))


def find(db, job_id: int, user_id: int | None = None) -> Job:
    """An open posting, or a closed one that user_id has saved."""
    job = db.scalar(select(Job).where(Job.id == job_id, VERIFIED))
    saved_by_user = user_id is not None and db.get(SavedJob, (user_id, job_id))
    open_now = job and db.scalar(select(Job.id).where(Job.id == job_id, OPEN))
    if not job or (not open_now and not saved_by_user):
        raise HTTPException(404, "job_not_found")
    return job


@router.get("")
def listing(user: User | None = Depends(optional_user)):
    with Session() as db:
        wanted = OPEN
        if user and user.role == "candidate":
            wanted = OPEN | Job.id.in_(select(SavedJob.job_id).where(SavedJob.user_id == user.id))
        return present(db, user, list(db.scalars(select(Job).where(VERIFIED, wanted).order_by(Job.id.desc()))))


@router.get("/{job_id}")
def detail(job_id: int, record: bool = True, user: User | None = Depends(optional_user)):
    with Session.begin() as db:
        mine = user.id if user and user.role == "candidate" else None
        job = find(db, job_id, mine)
        if record and mine:  # polling for a fresh score is not a new view
            db.add(JobView(user_id=mine, job_id=job_id))
        return present(db, user, [job])


class Report(BaseModel):
    reason: Literal["fraud", "misleading", "discrimination", "inappropriate", "other"]
    detail: str = Field("", max_length=1000)


@router.post("/{job_id}/report", status_code=201)
def report(job_id: int, data: Report, user: User = Depends(candidate)):
    limit(f"report:{user.id}")
    with Session.begin() as db:
        find(db, job_id, user.id)
        added = db.execute(text("""INSERT INTO job_reports (job_id, reporter_id, reason, detail)
            VALUES (:job, :user, :reason, :detail) ON CONFLICT DO NOTHING RETURNING id"""),
            {"job": job_id, "user": user.id, "reason": data.reason, "detail": data.detail.strip()}).first()
    if not added:
        raise HTTPException(409, "already_reported")
    return {}


@router.get("/{job_id}/similar")
def similar(job_id: int, user: User = Depends(candidate)):
    with Session() as db:
        find(db, job_id, user.id)
        return {"pending": not has_embedding(db, job_id), "jobs": similar_jobs(db, job_id)}


class SkillIn(BaseModel):
    skill: str = Field(min_length=1, max_length=100)


@router.post("/{job_id}/skills")
def add_skill(job_id: int, data: SkillIn, user: User = Depends(candidate)):
    """AI 5: the candidate declares a missing skill. Only skills this posting requires are accepted."""
    with Session.begin() as db:
        job = find(db, job_id, user.id)
        wanted = matching.canonical(data.skill)
        required = next((s for s in job.skills if matching.canonical(s) == wanted), None)
        if not required:
            raise HTTPException(400, "skill_not_required")
        profile = db.get(Profile, user.id, with_for_update=True)
        if not profile:
            raise HTTPException(409, "no_profile")

        def add(data: dict) -> dict:
            have = any(matching.canonical(s) == wanted for s in data.get("skills", []))
            return data if have else data | {"skills": [*data.get("skills", []), required]}

        profile.data = add(profile.data)
        cv = db.get(CvUpload, user.id, with_for_update=True)
        if cv and cv.draft:  # otherwise saving the draft would drop the new skill
            cv.draft = add(cv.draft)
        db.execute(text("DELETE FROM profile_embeddings WHERE user_id = :id"), {"id": user.id})
    try:
        worker.enqueue_embed(user.id)
    except Exception:
        pass  # app.embed_missing fills the gap
    return {}


@router.put("/{job_id}/save")
def save(job_id: int, user: User = Depends(candidate)):
    with Session.begin() as db:
        find(db, job_id)
        db.merge(SavedJob(user_id=user.id, job_id=job_id))
    return {}


@router.delete("/{job_id}/save")
def unsave(job_id: int, user: User = Depends(candidate)):
    with Session.begin() as db:
        db.execute(delete(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id))
    return {}

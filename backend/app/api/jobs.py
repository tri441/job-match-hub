from datetime import date
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, text

from .. import worker
from ..ai import explain, matching
from ..core import Session
from ..models import CvUpload, Job, JobView, Profile, SavedJob, User
from ..services.auth import limit
from ..services.retrieval import CANDIDATE_POOL, hybrid_profile_job_ids, search_jobs, vector_scores_for_jobs
from ..services.similar import has_embedding, similar_jobs
from .auth import current_user
from .profile import candidate

router = APIRouter(prefix="/jobs")


def optional_user(session: str | None = Cookie(None)) -> User | None:
    try:
        return current_user(session)
    except HTTPException:
        return None


OPEN = (Job.status == "open") & (Job.deadline.is_(None) | (Job.deadline >= func.current_date()))


def present(db, user: User | None, jobs: list[Job], include_explanation: bool = False):
    """Scores, saved state and employer contacts exist only in responses to a signed-in candidate."""
    mine = user.id if user and user.role == "candidate" else None
    profile = db.get(Profile, mine) if mine else None
    cosine = vector_scores_for_jobs(db, mine, [j.id for j in jobs]) if profile and jobs else {}
    saved = set(db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == mine))) if mine else set()
    today = date.today()
    items = []
    for j in jobs:
        cos = cosine.get(j.id)
        score_data = matching.score(profile.data, j, cos) if profile else None
        item = {"id": j.id, "title": j.title, "company": j.company, "location": j.location, "salary": j.salary_million_vnd,
                "min_years": j.min_years, "skills": j.skills, "description": j.description, "deadline": j.deadline,
                "saved": j.id in saved, "closed": j.status != "open" or bool(j.deadline and j.deadline < today),
                "score": score_data}
        if profile and include_explanation:
            item["explanation"] = explain.explain_score(profile.data, j, cos, base_score=score_data)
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


def _matches_filters(job: Job, city: str, skill: str, exp: str, pay: str) -> bool:
    if city and matching.place(job.location) != matching.place(city):
        return False
    if skill:
        wanted = matching.canonical(skill)
        if not any(matching.canonical(s) == wanted for s in job.skills):
            return False
    if exp == "0" and job.min_years != 0:
        return False
    if exp == "2" and not (1 <= job.min_years <= 2):
        return False
    if exp == "3" and job.min_years < 3:
        return False
    if pay == "low" and not (0 < job.salary_million_vnd < 15):
        return False
    if pay == "mid" and not (15 <= job.salary_million_vnd <= 20):
        return False
    if pay == "high" and job.salary_million_vnd <= 20:
        return False
    return True


@router.get("")
def listing(
    q: str = Query("", max_length=200),
    city: str = Query("", max_length=100),
    skill: str = Query("", max_length=100),
    exp: Literal["", "0", "2", "3"] = "",
    pay: Literal["", "low", "mid", "high"] = "",
    sort: Literal["recent", "hybrid"] = "recent",
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User | None = Depends(optional_user),
):
    with Session() as db:
        mine = user.id if user and user.role == "candidate" else None
        wanted = OPEN
        if mine:
            wanted = OPEN | Job.id.in_(select(SavedJob.job_id).where(SavedJob.user_id == mine))

        cleaned_q = q.strip()
        ordered_ids: list[int] | None = None
        if cleaned_q:
            ordered_ids, _ = search_jobs(
                db,
                cleaned_q,
                user_id=mine,
                limit=max(CANDIDATE_POOL, limit + offset),
                include_saved=bool(mine),
            )
        elif sort == "hybrid" and mine:
            profile = db.get(Profile, mine)
            if profile:
                ordered_ids, _ = hybrid_profile_job_ids(
                    db,
                    mine,
                    profile.data,
                    limit=max(CANDIDATE_POOL, limit + offset),
                    include_saved=True,
                )

        if ordered_ids is not None:
            if not ordered_ids:
                jobs: list[Job] = []
            else:
                rows = list(db.scalars(select(Job).where(VERIFIED, wanted, Job.id.in_(ordered_ids))))
                by_id = {j.id: j for j in rows}
                jobs = [by_id[jid] for jid in ordered_ids if jid in by_id]
        else:
            jobs = list(db.scalars(select(Job).where(VERIFIED, wanted).order_by(Job.id.desc())))

        if any((city.strip(), skill.strip(), exp, pay)):
            jobs = [j for j in jobs if _matches_filters(j, city.strip(), skill.strip(), exp, pay)]

        page_jobs = jobs[offset:offset + limit]
        return present(db, user, page_jobs)


@router.get("/{job_id}")
def detail(job_id: int, record: bool = True, user: User | None = Depends(optional_user)):
    with Session.begin() as db:
        mine = user.id if user and user.role == "candidate" else None
        job = find(db, job_id, mine)
        if record and mine:  # polling for a fresh score is not a new view
            db.add(JobView(user_id=mine, job_id=job_id))
        return present(db, user, [job], include_explanation=True)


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

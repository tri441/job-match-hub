from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import select, text

from .. import worker
from ..core import Session, settings
from ..models import Job, User
from ..services.candidates import suggest
from .auth import current_user

router = APIRouter(prefix="/employer/jobs")


def Text(limit: int, minimum: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=limit)]


class JobIn(BaseModel):
    title: Text(150)
    company: Text(150)
    location: Text(100, 0) = ""  # blank: no location requirement
    salary_million_vnd: int = Field(0, ge=0, le=10000)  # 0: negotiable
    min_years: int = Field(0, ge=0, le=60)
    skills: list[Text(100)] = Field(min_length=1, max_length=30)
    description: Text(5000)
    deadline: date | None = None
    contact_email: EmailStr | None = None
    contact_phone: Text(20, 0) = ""


class StatusIn(BaseModel):
    status: Literal["open", "closed"]


def employer(user: User = Depends(current_user)) -> User:
    if user.role != "employer":
        raise HTTPException(403, "forbidden")
    return user


def own(db, job_id: int, user: User) -> Job:
    job = db.get(Job, job_id, with_for_update=True)
    if not job or job.employer_id != user.id:
        raise HTTPException(404, "job_not_found")  # do not reveal other employers' postings
    return job


def queue_embedding(job_id: int) -> None:
    try:
        worker.enqueue_job(job_id)
    except Exception:
        pass  # app.embed_missing fills the gap


@router.get("")
def listing(user: User = Depends(employer)):
    with Session() as db:
        indexed = set(db.scalars(text("SELECT job_id FROM job_embeddings WHERE model = :m"), {"m": settings.embedding_model}))
        jobs = db.scalars(select(Job).where(Job.employer_id == user.id).order_by(Job.id.desc()))
        items = [JobIn.model_validate(j, from_attributes=True).model_dump() | {"id": j.id, "status": j.status, "hidden": j.hidden, "indexed": j.id in indexed} for j in jobs]
    return {"verified": user.employer_verified, "jobs": items}


@router.post("", status_code=201)
def create(data: JobIn, user: User = Depends(employer)):
    with Session.begin() as db:
        job = Job(employer_id=user.id, **data.model_dump())
        db.add(job)
    queue_embedding(job.id)
    return {"id": job.id}


@router.put("/{job_id}")
def update(job_id: int, data: JobIn, user: User = Depends(employer)):
    with Session.begin() as db:
        job = own(db, job_id, user)
        for key, value in data.model_dump().items():
            setattr(job, key, value)
        db.execute(text("DELETE FROM job_embeddings WHERE job_id = :id"), {"id": job_id})  # now stale
    queue_embedding(job_id)
    return {}


@router.put("/{job_id}/status")
def set_status(job_id: int, data: StatusIn, user: User = Depends(employer)):
    with Session.begin() as db:
        own(db, job_id, user).status = data.status
    return {}


@router.get("/{job_id}/candidates")
def candidates(job_id: int, user: User = Depends(employer)):
    with Session() as db:
        job = db.get(Job, job_id)
        if not job or job.employer_id != user.id:
            raise HTTPException(404, "job_not_found")
        if not user.employer_verified:
            raise HTTPException(403, "employer_unverified")
        if job.status != "open" or job.hidden or (job.deadline and job.deadline < date.today()):
            raise HTTPException(409, "job_not_open")
        return suggest(db, job)

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select, text

from ..core import Session, load_config
from ..models import Job, Profile, Token, User
from ..services.erasure import erase_profile
from .auth import current_user


def admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "forbidden")
    return user


router = APIRouter(prefix="/admin", dependencies=[Depends(admin)])


class Lock(BaseModel):
    locked: bool


class Verify(BaseModel):
    verified: bool


class Confirm(BaseModel):
    confirm_email: str


class Action(BaseModel):
    action: Literal["dismiss", "hide", "restore"]


def target(db, user_id: int, role: str | None = None) -> User:
    user = db.get(User, user_id, with_for_update=True)
    if not user:
        raise HTTPException(404, "user_not_found")
    if user.role == "admin" or (role and user.role != role):
        raise HTTPException(403, "forbidden")
    return user


@router.get("/users")
def users():
    with Session() as db:
        profiles = set(db.scalars(select(Profile.user_id))) | set(db.scalars(text("SELECT user_id FROM cv_uploads")))
        return [{"id": u.id, "email": u.email, "role": u.role, "locked": u.locked, "employer_verified": u.employer_verified,
                 "has_profile": u.id in profiles} for u in db.scalars(select(User).order_by(User.id))]


@router.put("/users/{user_id}/lock")
def lock(user_id: int, data: Lock):
    with Session.begin() as db:
        target(db, user_id).locked = data.locked
        if data.locked:
            db.execute(delete(Token).where(Token.user_id == user_id))  # ends sessions and email links
    return {}


@router.put("/users/{user_id}/verify")
def verify_employer(user_id: int, data: Verify):
    with Session.begin() as db:
        target(db, user_id, "employer").employer_verified = data.verified
    return {}


@router.delete("/users/{user_id}/profile")
def delete_profile(user_id: int):
    with Session.begin() as db:
        target(db, user_id, "candidate")
        erase_profile(db, user_id)
    return {}


@router.post("/users/{user_id}/delete")
def delete_employer(user_id: int, data: Confirm):
    with Session.begin() as db:
        user = target(db, user_id, "employer")
        if data.confirm_email.strip().lower() != user.email:
            raise HTTPException(400, "confirm_mismatch")
        db.delete(user)  # postings, reports and tokens cascade
    return {}


@router.get("/reports")
def reports():
    query = text("""SELECT r.id, r.job_id, j.title, j.company, j.description, j.hidden, r.reason, r.detail, r.status
        FROM job_reports r JOIN jobs j ON j.id = r.job_id ORDER BY (r.status <> 'open'), r.id DESC""")
    with Session() as db:
        return [dict(row) for row in db.execute(query).mappings()]


@router.put("/reports/{report_id}")
def review(report_id: int, data: Action):
    with Session.begin() as db:
        job_id = db.scalar(text("SELECT job_id FROM job_reports WHERE id = :id"), {"id": report_id})
        if job_id is None:
            raise HTTPException(404, "job_not_found")
        if data.action == "dismiss":
            db.execute(text("UPDATE job_reports SET status = 'dismissed' WHERE id = :id AND status = 'open'"), {"id": report_id})
        else:
            hide = data.action == "hide"
            db.get(Job, job_id).hidden = hide
            db.execute(text("UPDATE job_reports SET status = :s WHERE job_id = :id"), {"s": "hidden" if hide else "dismissed", "id": job_id})
    return {}


@router.get("/config")
def config():
    return load_config()


@router.get("/feedback")
def feedback():
    # Role only, no identity: enough to evaluate service quality.
    query = text("""SELECT f.id, u.role, f.rating, f.topic, f.comment, f.created_at
        FROM feedback f JOIN users u ON u.id = f.user_id ORDER BY f.id DESC""")
    with Session() as db:
        items = [dict(row) for row in db.execute(query).mappings()]
    average = round(sum(i["rating"] for i in items) / len(items), 1) if items else None
    return {"average": average, "count": len(items), "items": items}

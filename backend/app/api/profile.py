import io
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text

from .. import worker
from ..core import Session, settings
from ..models import CvUpload, Profile, User
from ..services.erasure import erase_profile, remove_file
from ..ai.ocr import IMAGE_SUFFIXES, validate_image_bytes
from ..services.scan import scan
from .auth import current_user

router = APIRouter(prefix="/profile")
Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ProfileIn(BaseModel):
    education: list[Item] = Field(max_length=50)
    skills: list[Item] = Field(max_length=100)
    experience: list[Item] = Field(max_length=100)
    location: str = Field("", max_length=100)
    salary_million_vnd: int | None = Field(None, ge=0, le=10000)
    years: int | None = Field(None, ge=0, le=60)
    visible_to_employers: bool = False


def candidate(user: User = Depends(current_user)) -> User:
    if user.role != "candidate":
        raise HTTPException(403, "forbidden")
    return user


@router.get("")
def read(user: User = Depends(candidate)):
    with Session() as db:
        profile, cv = db.get(Profile, user.id), db.get(CvUpload, user.id)
    draft = None
    confidence = None
    if cv and isinstance(cv.draft, dict):
        draft = {k: v for k, v in cv.draft.items() if k != "confidence"}
        raw_conf = cv.draft.get("confidence")
        if isinstance(raw_conf, dict):
            confidence = {
                k: raw_conf[k]
                for k in ("education", "skills", "experience")
                if raw_conf.get(k) in ("high", "medium", "low")
            }
    return {
        "profile": profile.data if profile else None,
        "cv": {"status": cv.status, "draft": draft, "confidence": confidence, "error": cv.error,
               "worker_online": cv.status == "done" or worker.worker_online()} if cv else None,
    }


@router.put("")
def save(data: ProfileIn, user: User = Depends(candidate)):
    with Session.begin() as db:
        profile = db.get(Profile, user.id, with_for_update=True) or Profile(user_id=user.id)
        profile.data = data.model_dump()
        if not data.visible_to_employers:
            profile.visibility_consented_at = None
        elif not profile.visibility_consented_at:
            profile.visibility_consented_at = datetime.now(timezone.utc)
        db.add(profile)
        cv = db.get(CvUpload, user.id)
        if cv:
            cv.draft = None
        # A stored embedding would now be stale.
        db.execute(text("DELETE FROM profile_embeddings WHERE user_id = :id"), {"id": user.id})
    try:
        worker.enqueue_embed(user.id)
    except Exception:
        pass  # app.embed_missing fills the gap
    return {}


@router.delete("")
def erase(user: User = Depends(candidate)):
    with Session.begin() as db:
        erase_profile(db, user.id)
    return {}


@router.post("/cv", status_code=202)
def upload(file: UploadFile, user: User = Depends(candidate)):
    content = file.file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "file_too_large")
    filename = (file.filename or "").lower()
    suffix = filename.rsplit(".", 1)[-1] if "." in filename else ""
    valid = suffix == "pdf" and content.startswith(b"%PDF-")
    if suffix == "docx" and zipfile.is_zipfile(io.BytesIO(content)):
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            valid = "word/document.xml" in zf.namelist()
    elif suffix in IMAGE_SUFFIXES:
        valid = validate_image_bytes(content, suffix)
    if not valid:
        raise HTTPException(415, "bad_file_type")
    scan(content)  # before anything touches the disk
    name = f"{uuid.uuid4().hex}.{suffix}"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (settings.upload_dir / name).write_bytes(content)
    with Session.begin() as db:
        old = db.get(CvUpload, user.id)
        old_path = old.path if old else None
        db.merge(CvUpload(user_id=user.id, path=name, status="pending", draft=None, error=None))
    if old_path:
        remove_file(old_path)
    try:
        worker.enqueue(user.id, name)
    except Exception:
        with Session.begin() as db:
            row = db.get(CvUpload, user.id)
            row.status, row.error = "failed", "queue_unavailable"
    return {}

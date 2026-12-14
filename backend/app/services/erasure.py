from sqlalchemy import text

from ..core import settings
from ..models import CvUpload


def remove_file(name: str) -> None:
    (settings.upload_dir / name).unlink(missing_ok=True)


def erase_profile(db, user_id: int) -> None:
    """CV file, profile, embedding and interaction data (UC13)."""
    cv = db.get(CvUpload, user_id, with_for_update=True)
    if cv:
        remove_file(cv.path)
    for table in ("feedback", "saved_jobs", "job_views", "profile_embeddings", "cv_uploads", "profiles"):
        db.execute(text(f"DELETE FROM {table} WHERE user_id = :id"), {"id": user_id})

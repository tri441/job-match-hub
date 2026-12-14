from redis import Redis
from rq import Queue, Worker

from .ai.cv_parsing import extract_text, parse
from .core import Session, settings
from .models import CvUpload


def connection() -> Redis:
    return Redis.from_url(settings.redis_url, socket_connect_timeout=2)


def enqueue(user_id: int, path: str) -> None:
    Queue("cv", connection=connection()).enqueue(parse_cv, user_id, path, job_timeout=120)


def worker_online() -> bool:
    try:
        return Worker.count(queue=Queue("cv", connection=connection())) > 0
    except Exception:
        return False


def _update(user_id: int, path: str, **values) -> None:
    with Session.begin() as db:
        row = db.get(CvUpload, user_id)
        if row and row.path == path:  # skip if deleted or replaced meanwhile
            for key, value in values.items():
                setattr(row, key, value)


def parse_cv(user_id: int, path: str) -> None:
    _update(user_id, path, status="processing")
    try:
        text = extract_text(settings.upload_dir / path)
        if len(text.strip()) < 30:
            _update(user_id, path, status="failed", error="no_text")
            return
        _update(user_id, path, status="done", draft=parse(text))
    except Exception:
        _update(user_id, path, status="failed", error="unreadable")

from redis import Redis
from rq import Queue, Worker

from sqlalchemy import select, text

from .ai import matching
from .ai.cv_parsing import extract_text_with_meta, parse_with_confidence
from .ai.ocr import OcrError, config, log, useful_chars
from .core import CV_JOB_TIMEOUT, Session, settings
from .models import CvUpload, Job, Profile


def connection() -> Redis:
    return Redis.from_url(settings.redis_url, socket_connect_timeout=2)


def enqueue(user_id: int, path: str) -> None:
    Queue("cv", connection=connection()).enqueue(parse_cv, user_id, path, job_timeout=CV_JOB_TIMEOUT)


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
        text, ocr_conf = extract_text_with_meta(settings.upload_dir / path)
        if useful_chars(text) < config()["min_page_chars"]:
            log.warning("cv failed code=no_text")
            _update(user_id, path, status="failed", error="no_text")
            return
        parsed, field_conf = parse_with_confidence(text, ocr_confidence=ocr_conf)
        _update(user_id, path, status="done", draft={**parsed, "confidence": field_conf})
    except OcrError as error:  # only the error class is logged, never its message or any CV text
        log.warning("cv failed code=%s", error.code)
        _update(user_id, path, status="failed", error=error.code)
    except Exception as error:
        log.warning("cv failed code=unreadable type=%s", type(error).__name__)
        _update(user_id, path, status="failed", error="unreadable")


UPSERT = ("INSERT INTO {table} ({key}, model, embedding) VALUES (:id, :model, CAST(:vector AS vector)) "
          "ON CONFLICT ({key}) DO UPDATE SET model = EXCLUDED.model, embedding = EXCLUDED.embedding")


def enqueue_embed(user_id: int) -> None:
    Queue("cv", connection=connection()).enqueue(embed_profile, user_id, job_timeout=1800)


def _encode_checked(content: str, kind: str) -> str:
    raw = matching.encode(content, kind)
    meta = matching.embedding_metadata()
    ok, reason = matching.validate_embedding(raw)
    if not ok:
        raise ValueError(reason or "invalid_embedding")
    dim_ok, dim_reason = matching.validate_embedding(raw, expected_dim=meta["dimensions"])
    if not dim_ok:
        log.warning("embedding warning model=%s reason=%s", meta["model"], dim_reason)
    return str(raw)


def embed_profile(user_id: int) -> None:
    with Session() as db:
        profile = db.get(Profile, user_id)
    if not profile or not matching.profile_text(profile.data):
        return
    vector = _encode_checked(matching.profile_text(profile.data), "query")
    with Session.begin() as db:
        current = db.get(Profile, user_id, with_for_update=True)
        if current and current.data == profile.data:  # not edited or deleted meanwhile
            db.execute(text(UPSERT.format(table="profile_embeddings", key="user_id")),
                       {"id": user_id, "model": settings.embedding_model, "vector": vector})


def enqueue_job(job_id: int) -> None:
    Queue("cv", connection=connection()).enqueue(embed_job, job_id, job_timeout=1800)


def _job_text(job: Job) -> str:
    return "\n".join([job.title, job.description, ", ".join(job.skills)])


def embed_job(job_id: int) -> None:
    with Session() as db:
        job = db.get(Job, job_id)
    if not job:
        return
    content = _job_text(job)
    vector = _encode_checked(content, "passage")
    with Session.begin() as db:
        current = db.get(Job, job_id, with_for_update=True)
        if current and _job_text(current) == content:  # not edited meanwhile
            db.execute(text(UPSERT.format(table="job_embeddings", key="job_id")),
                       {"id": job_id, "model": settings.embedding_model, "vector": vector})


def embed_missing() -> None:
    with Session() as db:
        have = "SELECT {key} FROM {table} WHERE model = :model"
        params = {"model": settings.embedding_model}
        done_jobs = set(db.scalars(text(have.format(key="job_id", table="job_embeddings")), params))
        done_users = set(db.scalars(text(have.format(key="user_id", table="profile_embeddings")), params))
        jobs = [j for j in db.scalars(select(Job)) if j.id not in done_jobs]
        users = [p.user_id for p in db.scalars(select(Profile)) if p.user_id not in done_users]
    for job in jobs:
        embed_job(job.id)
    for user_id in users:
        embed_profile(user_id)
    print(f"Embedded {len(jobs)} jobs, checked {len(users)} profiles")

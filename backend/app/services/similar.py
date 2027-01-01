"""AI 4: nearest open postings by cosine similarity of job embeddings (uses HNSW index for E5 768-dim)."""
from sqlalchemy import text

from ..core import settings
from .retrieval import INDEXED_E5_DIMS, INDEXED_E5_MODEL

LIMIT = 5
_BASE_EMBED = text("""
    SELECT embedding::text, vector_dims(embedding)
    FROM job_embeddings
    WHERE job_id = :id AND model = :model
""")

_QUERY_HNSW = text("""
    SELECT j.id, j.title, j.company, j.location, j.salary_million_vnd AS salary,
           1 - ((o.embedding::vector(768)) <=> CAST(:qvec AS vector(768))) AS cosine
    FROM job_embeddings o
    JOIN jobs j ON j.id = o.job_id
    JOIN users u ON u.id = j.employer_id
    WHERE o.model = 'intfloat/multilingual-e5-base'
      AND vector_dims(o.embedding) = 768
      AND o.job_id <> :id
      AND j.status = 'open' AND NOT j.hidden AND u.employer_verified AND NOT u.locked
      AND (j.deadline IS NULL OR j.deadline >= current_date)
    ORDER BY (o.embedding::vector(768)) <=> CAST(:qvec AS vector(768)), j.id
    LIMIT :limit
""")

_QUERY_GENERIC = text("""
    SELECT j.id, j.title, j.company, j.location, j.salary_million_vnd AS salary,
           1 - (o.embedding <=> CAST(:qvec AS vector)) AS cosine
    FROM job_embeddings o
    JOIN jobs j ON j.id = o.job_id
    JOIN users u ON u.id = j.employer_id
    WHERE o.model = :model
      AND vector_dims(o.embedding) = :dims
      AND o.job_id <> :id
      AND j.status = 'open' AND NOT j.hidden AND u.employer_verified AND NOT u.locked
      AND (j.deadline IS NULL OR j.deadline >= current_date)
    ORDER BY o.embedding <=> CAST(:qvec AS vector), j.id
    LIMIT :limit
""")


def has_embedding(db, job_id: int) -> bool:
    query = text("SELECT 1 FROM job_embeddings WHERE job_id = :id AND model = :model")
    return db.execute(query, {"id": job_id, "model": settings.embedding_model}).first() is not None


def similar_jobs(db, job_id: int) -> list[dict]:
    base = db.execute(_BASE_EMBED, {"id": job_id, "model": settings.embedding_model}).first()
    if not base:
        return []
    qvec, dims = base[0], int(base[1])
    if settings.embedding_model == INDEXED_E5_MODEL and dims == INDEXED_E5_DIMS:
        rows = db.execute(_QUERY_HNSW, {"id": job_id, "qvec": qvec, "limit": LIMIT})
    else:
        rows = db.execute(
            _QUERY_GENERIC,
            {"id": job_id, "model": settings.embedding_model, "dims": dims, "qvec": qvec, "limit": LIMIT},
        )
    return [dict(row) for row in rows.mappings()]
